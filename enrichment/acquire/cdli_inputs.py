"""Pin public CDLI search metadata without redistributing the inscriptions.

Keep an archival base and sparse replacements from later queries. Import
either an existing, checksummed export or a new content-negotiated search.
An omitted ID is never itself evidence of retirement.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re

from .cdli_api import CDLI, SEARCH
from ..common import ROOT, atf_profile, compact, encode, line_translations, p_number, read, sha, write


def project(row):
    """The public artifact fields and a structural description of the text."""
    result = {k: v for k, v in row.items() if k != 'created_by'}
    inscription = result.get('inscription')
    if inscription and 'profile' not in inscription:
        info = {k: inscription[k] for k in ('id', 'artifact_id', 'is_latest',
                'is_atf2conll_diff_resolved') if k in inscription}
        text = inscription.get('atf') or ''
        profile = atf_profile(text)
        if text:
            profile['sha256'] = hashlib.sha256(text.encode()).hexdigest()
            profile['tokens_sha256'] = hashlib.sha256(' '.join(text.split()).encode()).hexdigest()
        profile['formats'] = [k for k in ('atf','translation','annotation','jtf','structure',
                                          'transliteration','transliteration_clean',
                                          'transliteration_sign_names') if str(inscription.get(k) or '').strip()]
        profile.update(line_translations(text))
        if inscription.get('translation'):
            profile['translation_languages'] = sorted(set(re.findall(
                r'(en|de|fr|it|es):', inscription['translation'])))
        if annotation := inscription.get('annotation'):
            profile['annotation_headers'] = re.findall(r'^#new_text=(\S+)', annotation, re.M)
        if '#lem:' in text:
            profile['lemma_markers'] = text.count('#lem:')
        info['profile'] = compact(profile)
        result['inscription'] = info
    return result


def selection(pages, ids):
    """Consume only rows in the corpus, detecting overlapping page windows."""
    seen = set()
    for path in pages:
        for record in read(path):
            pid = p_number(record['id'])
            if pid in ids:
                if pid in seen:
                    raise ValueError(f'Overlapping CDLI export for {pid}')
                seen.add(pid)
                yield project(record)


def archived(directory, manifest):
    if not manifest['pagination_complete']:
        raise ValueError('Incomplete archival search')
    for num, info in enumerate(manifest['pages'], 1):
        path = directory/f'page-{num:03d}.ndjson'
        if num != info['page'] or path.stat().st_size != info['bytes'] or sha(path) != info['sha256']:
            raise ValueError(f'Archival checksum mismatch at {path}')
        yield path


def archived_base(directory, ids, output):
    spec = json.loads((directory/'manifest.json').read_bytes())
    # Extract the scope from the original pages, not an edited text release.
    n = write(output/'cdli.jsonl.gz', selection(archived(directory, spec), ids))
    if n != len(ids):
        raise ValueError(f'Base covers {n} of {len(ids)}. Use a fresh snapshot for new IDs.')
    (output/'cdli-base.json').write_text(json.dumps(spec, ensure_ascii=False, indent=2)+'\n')
    print(n, 'archival metadata rows')


def fresh(cache, ids, output, as_base=False, url=SEARCH):
    """A later search's entire changed rows, plus separately rechecked absences."""
    client = CDLI(cache)
    pages = list(client.pages('girsu', url))
    checked = []
    observed = {}
    extras = []
    for path, _ in pages:
        for row in read(path):
            pid = p_number(row['id'])
            if pid not in ids:
                extras.append(compact({k: row.get(k) for k in ('id','museum_no','designation')}))
                continue
            if pid in observed:
                raise ValueError(f'Overlapping CDLI page at {pid}')
            observed[pid] = encode(project(row))
    missing = ids - observed.keys()
    for pid in sorted(missing):
        name = 'current-' + pid
        if (cache/(name+'.json')).exists():
            source = json.loads((cache/(name+'.json')).read_bytes())
            if not source['url'].endswith('/artifacts/'+str(int(pid[1:]))):
                raise ValueError(f'Unexpected current header at {pid}')
            path, info = client.get(name, source['url'])
            row, = read(path)
            if p_number(row['id']) != pid:
                raise ValueError(f'Wrong direct ID for {pid}')
            observed[pid] = encode(project(row))
            checked.append(info)
    meta = dict(pages=[info for _, info in pages], direct=checked, outside=extras,
                missing_from_search=sorted(missing), unmatched=sorted(ids - observed.keys()))
    if as_base:
        n = write(output/'cdli.jsonl.gz', (json.loads(observed[k]) for k in sorted(observed)))
        (output/'cdli-base.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False)+'\n')
        print(n, 'base metadata rows')
        return
    for previous in read(output/'cdli.jsonl.gz'):
        pid = p_number(previous['id'])
        if pid in observed and observed[pid] == encode(previous):
            del observed[pid]
    n = write(output/'cdli-delta.jsonl.gz', (json.loads(observed[k]) for k in sorted(observed)))
    meta['replacements'] = n
    (output/'cdli-update.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False)+'\n')
    print(n, 'changed or added,', len(meta['unmatched']), 'without a current response')


def snapshots(inputs):
    """Yield (P ID, base value, observed value). None means not obtained."""
    delta = inputs/'cdli-delta.jsonl.gz'
    changed = {p_number(row['id']): row for row in read(delta)} if delta.exists() else {}
    spec = inputs/'cdli-update.json' if delta.exists() else inputs/'cdli-base.json'
    missing = set(json.loads(spec.read_bytes()).get('unmatched', []))
    for row in read(inputs/'cdli.jsonl.gz'):
        pid = p_number(row['id'])
        yield pid, row, (None if pid in missing else changed.pop(pid, row))
    for pid, row in changed.items():
        yield pid, None, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ids', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'inputs')
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--archive', type=Path, help='optional checksummed original NDJSON page directory')
    parser.add_argument('--as-base', action='store_true', help='start a new series in an empty input directory')
    parser.add_argument('--url', default=SEARCH)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    ids = set(args.ids.read_text().split())
    if args.as_base and (args.output/'cdli-delta.jsonl.gz').exists():
        parser.error('Choose an output path without old replacements')
    if args.archive:
        archived_base(args.archive, ids, args.output)
    if args.cache:
        fresh(args.cache, ids, args.output, args.as_base, args.url)
    if not (args.archive or args.cache):
        parser.error('Provide --archive or --cache')


if __name__ == '__main__':
    main()
