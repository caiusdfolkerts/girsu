"""Anchor the layer to Girsu's public, hash-checked partitions without modifying them."""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

from ..common import PID, ROOT, atf_profile, compact, read, sha, write


class Snapshot:
    def __init__(self, repo):
        self.repo = Path(repo)
        self.files = {f['path']: f for f in json.loads(
            (self.repo/'MANIFEST.json').read_bytes())['files']}
        self.checked = {}

    def check(self, path, digest=None):
        info = self.files[path]
        local = self.repo / path
        if local.stat().st_size != info['bytes'] or sha(local) != info['sha256']:
            raise ValueError(f'Girsu manifest mismatch at {path}')
        if digest and digest != info['sha256']:
            raise ValueError(f'Girsu partition index mismatch at {path}')
        self.checked[path] = info['sha256']
        return local

    def rows(self, table):
        folder = 'data/' + table + '/'
        graph = table.startswith('graph/')
        path = self.check(folder + ('manifest.json' if graph else 'index.json'))
        spec = json.loads(path.read_bytes())
        n = 0
        for part in spec['parts' if graph else 'files']:
            part_path = folder + part['path'] if graph else part['path']
            count = 0
            for row in read(self.check(part_path, part['sha256'])):
                count += 1
                yield row
            if count != part['rows']:
                raise ValueError(f'Partition length mismatch {part_path}')
            n += count
        if n != spec['rows']:
            raise ValueError(f'Wrong number of rows for {table}')


def anchors(snapshot):
    rows = {}
    versions = {}
    for table in ('catalogue', 'sources'):
        for data in snapshot.rows(table):
            pid = data['source_id']
            if not PID.fullmatch(pid) or pid in rows:
                raise ValueError(f'Missing or duplicate catalogue identifier {pid}')
            detail = {'partition': table}
            if table == 'sources':
                info = data['ledger']['registered_original']
                detail.update({k: data[k] for k in ('coverage_status', 'canonical_state',
                                                     'current_version_hash', 'ledger_original_sha256')})
                detail['registered_sha256'] = info['sha256']
                version = data.get('current_version_hash')
                if version:
                    if version in versions:
                        raise ValueError('Ambiguous current version hash')
                    versions[version] = pid
            else:
                meta = data['metadata']
                if meta['p_number'] != pid:
                    raise ValueError(f'Catalogue metadata ID disagrees for {pid}')
                detail['catalogue'] = compact({k: meta[k] for k in
                    ('designation','museum_number','publication_number','provenience_raw',
                     'atf_present','catalogue_genre')})
            rows[pid] = dict(source='girsu', source_id=pid, status='confirmed', details=detail)
    return rows, versions


def atf_references(pid, text):
    """Report only literal mentions. 'cf.' does not establish a join or duplicate."""
    for no, line in enumerate(text.splitlines(), 1):
        content = line.strip()
        if not content.startswith(('#', '$')):
            continue
        for key in sorted(set(re.findall(r'\bP\d{6,}\b', content)) - {pid}):
            join = re.search(r'\bfragments join to\s+' + key + r'\b', content, re.I)
            yield dict(kind='fragment_join' if join else 'atf_cross_reference',
                       status='asserted', target=key, line=no, evidence=content)


def originals(snapshot, rows):
    groups = defaultdict(list)
    by_digest = {}
    registered = set()
    for data in snapshot.rows('availability'):
        if data['current']:
            detail = rows[data['source_id']]['details']
            detail['availability_class'] = data['availability']['availability_class']
    for data in snapshot.rows('originals'):
        if data['kind'] != 'registered':
            continue
        pid = data['source_id']
        record = rows[pid]
        detail = record['details']
        body = base64.b64decode(data['original_bytes_b64'], validate=True)
        digest = sha256(body).hexdigest()
        if digest != data['sha256'] or detail['registered_sha256'] != digest or pid in registered:
            raise ValueError(f'Unverifiable original for {pid}')
        registered.add(pid)
        by_digest[pid] = digest
        text = body.decode('utf-8')
        profile = atf_profile(text)
        profile['tokens_sha256'] = sha256(' '.join(text.split()).encode()).hexdigest()
        detail['atf'] = profile
        if profile.get('headers') != [pid]:
            record.setdefault('issues', []).append(dict(kind='registered_header_disagrees',
                                                       value=profile.get('headers', [])))
        if profile['numbered_lines']:
            groups[profile['numbered_sha256']].append(pid)
        else:
            detail['absence_note'] = next((line.strip() for line in text.splitlines()
                                          if line.strip().startswith('$')), '')
        for edge in atf_references(pid, text):
            record.setdefault('relations', []).append(edge)
        for composite, n in profile.get('aligned_composites', {}).items():
            record.setdefault('relations', []).append(dict(
                kind='atf_alignment', target=composite, markers=n, status='asserted'))
    if registered != {k for k, v in rows.items() if v['details']['partition'] == 'sources'}:
        raise ValueError('Registered original coverage mismatch')
    for signature, pids in groups.items():
        if len(pids) > 1:
            for pid in pids:
                rows[pid].setdefault('issues', []).append(dict(
                    kind='identical_numbered_lines', signature=signature, count=len(pids),
                    peers=sorted(set(pids)-{pid}), numbered_lines=rows[pid]['details']['atf']['numbered_lines'],
                    assessment='review_text_only'))
    return by_digest


def linked_sources(snapshot, rows, versions, digests):
    for alias in snapshot.rows('aliases'):
        pid = alias['source_id']
        rows[pid].setdefault('relations', []).append(dict(
            kind=alias['relation_kind'], target=alias['target_source_id'],
            identity_merge=alias['identity_merge'], status='asserted',
            original_sha256=alias['original_hash'], target_version=alias['target_version_at_disposition']))
    unresolved = {(x['record_version'], x['pointer']): x['reason']
                  for x in snapshot.rows('graph/unresolved_documentary_citations')}
    bridges = defaultdict(list)
    for edge in snapshot.rows('graph/documentary_bridges'):
        src, dst = edge['from'], edge['to']
        k = (src['version_hash'], dst['version_hash'])
        bridges[k].append(dict(source_pointer=src['json_pointer'], target_pointer=dst['json_pointer'],
                                rule=edge['rule'], kind=edge['kind']))
    for edge in snapshot.rows('graph/cross_record_citations'):
        version, pointer = edge['from']
        pid = versions[version]
        target = edge['citation']['source_id']
        target_version = edge.get('to_record_version')
        digest = edge['citation']['source_version']['sha256']
        reason = unresolved.pop((version, pointer), None)
        if target_version and (versions.get(target_version) != target or reason):
            raise ValueError(f'Citation target does not resolve at {pid} {pointer}')
        if not target_version and not reason:
            raise ValueError(f'Unexplained missing citation target at {pid} {pointer}')
        relation = compact(dict(
            kind='supporting_source', target=target, pointer=pointer, target_version=target_version,
            status='unresolved' if reason else 'confirmed', reason=reason,
            cited_sha256=digest, matches_registered_bytes=digests.get(target) == digest,
            documentary_bridges=[b for b in bridges[version, target_version]
                                 if b['source_pointer'].startswith(pointer+'/')]))
        rows[pid].setdefault('relations', []).append(relation)
        if reason:
            rows[pid].setdefault('issues', []).append(dict(
                kind='unresolved_supporting_source', target=target, pointer=pointer, detail=reason))
    if unresolved:
        raise ValueError('Unindexed unresolved documentary citations')


def build(repo, output, ids):
    source = Snapshot(repo)
    rows, versions = anchors(source)
    digests = originals(source, rows)
    linked_sources(source, rows, versions, digests)
    ids.parent.mkdir(parents=True, exist_ok=True)
    ids.write_text(''.join(f'{pid}\n' for pid in sorted(rows)), encoding='utf-8')
    n = write(output/'girsu.jsonl.gz', (rows[k] for k in sorted(rows)))
    info = dict(catalogue_size=n, registered=len(digests), ids_sha256=sha(ids),
                manifest_sha256=sha(repo/'MANIFEST.json'), inputs=source.checked)
    (output/'girsu.json').write_text(json.dumps(info, indent=2, sort_keys=True)+'\n')
    print(n, 'catalogue entries,', len(digests), 'registered,',
          sum(bool(r['details'].get('atf', {}).get('numbered_lines')) for r in rows.values()),
          'with numbered lines')
    print(Counter(edge['kind'] for row in rows.values() for edge in row.get('relations', [])))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT.parent)
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    parser.add_argument('--ids', type=Path, required=True)
    args = parser.parse_args()
    build(args.repo, args.output, args.ids)
