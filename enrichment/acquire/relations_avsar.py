"""Pair-level locators in Erman Utku Avşar's Ur III Tablet Comparisons.

The two editions offer different line numbering and independent counts.
Only structured metadata, counts and example line labels are indexed.
The comparator proposes line parallels. It gives no identity test.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

from .relations_legal import table, witness
from ..common import ROOT, compact

SOURCE = 'relations_avsar'
BASE = 'https://ermanreads.com/ur3/'
AUTHOR = 'Erman Utku Avşar'
TITLE = 'Ur III Tablet Comparisons'
DATE = '2026-09-07'
CREDIT = dict(authority=AUTHOR, date='2026-07', by='M. Molina',
              url='https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=000157',
              reference='BDTNS 000157, remark on 000956', key='bdtns:000157')
HASHES = {
    'bdtns': '610c402961b929d240b4ce7f8309e9f8b20e75d92ed1180a7381bff269790942',
    'cdli': '6b3ad5f898f3748feab20d054237c200b53c19fd49ed67ced267b7d35ef4dc46',
}
EDITIONS = {'bdtns': (4, BASE, TITLE), 'cdli': (3, BASE+'cdli/index.html', TITLE+' - CDLI')}


def extract(cache, edition):
    schema, _, name = EDITIONS[edition]
    raw = (cache/('avsar_home.html' if edition == 'bdtns' else 'avsar_cdli.html')).read_bytes()
    if sha256(raw).hexdigest() != HASHES[edition]:
        raise ValueError(f'Updated comparison file for {edition}. Review required.')
    doc = raw.decode()
    _, tag, content = doc.partition('<script type="application/json" id="data">')
    if not tag or f'<title>{name}</title>' not in doc or 'location.hash.slice(1)' not in doc:
        raise ValueError(f'Check comparison links for {edition}')
    data = json.loads(content.split('</script>', 1)[0])
    if (data['schema_version'] != schema or data['text_source'].lower() != edition or
            data['corpus_entries'] != 135254 or len(data['pairs']) != 35 or
            data.get('built', DATE) != DATE):
        raise ValueError(f'Check comparison edition {edition}')
    return data['pairs']


def summarize(pair, edition):
    sides, metrics, matches = pair['sides'], pair['metrics'], pair['alignment']
    if not (metrics['aligned'] == len(matches) == metrics['initial_aligned']+metrics['context_added']):
        raise ValueError(f'Check counts at {pair["id"]}')
    counts = dict(aligned=len(matches), context_added=metrics['context_added'])
    fields = {'exact_raw': 'exact_raw'}
    if edition == 'bdtns':
        fields['exported'] = 'exportable'
    else:
        fields['exact_normalized'] = 'exact'
    for key, field in fields.items():
        counts[key] = sum(m[field] for m in matches)
        if counts[key] != metrics[key]:
            raise ValueError(f'Check {key} at {pair["id"]}')
    sample = next(m for m in matches if m['exact_raw'])
    for i, key in enumerate('ab'):
        lines = sides[i]['lines']
        indices = [m[key] for m in matches]
        if (indices != sorted(set(indices)) or min(indices) < 0 or max(indices) >= len(lines) or
                round(100*len(matches)/len(lines), 1) != metrics['coverage'][i]):
            raise ValueError(f'Check line positions at {pair["id"]}')
        counts['lines_'+key] = len(lines)
        counts['example_'+key] = lines[sample[key]]['label']
    return {edition+'_'+k: v for k, v in counts.items()}


def extract_index(cache, scope):
    """Reduce both public files to factual locators. No script is executed."""
    for i, (x, y) in enumerate(zip(extract(cache, 'bdtns'), extract(cache, 'cdli'), strict=True), 1):
        pair = x['id']
        if not re.fullmatch(r'P\d{6}_P\d{6}', pair) or y['id'] != pair:
            raise ValueError(f'Check pair number {i}')
        p, q = pair.split('_')
        if p not in scope and q not in scope:
            continue
        if p not in scope or q not in scope:
            raise ValueError(f'Review newly partial pair {pair}')
        entry = dict(position=i, pair=pair)
        for field in ('search_shared', 'catalogue_date_comparison'):
            if x[field] != y[field]:
                raise ValueError(f'Check {field} at {pair}')
            entry[field] = x[field]
        for k, s, t in zip('ab', x['sides'], y['sides'], strict=True):
            pid = {'a': p, 'b': q}[k]
            if (s['p'] != pid or s['availability'] != 'available' or
                    s['source']['bdtns'] != s['bdtns'] or s['source']['retrieved_at'][:10] != DATE):
                raise ValueError(f'Check source details at {pid}')
            for h in ('p', 'designation', 'museum', 'catalogue_date', 'bdtns'):
                if s[h] != t[h]:
                    raise ValueError(f'Check comparison labels at {pid}')
                if h != 'p':
                    entry[h+'_'+k] = s[h]
        entry.update(summarize(x, 'bdtns'))
        entry.update(summarize(y, 'cdli'))
        yield {k: str(v) for k, v in entry.items()}


def evidence(cat, pid, side, row):
    museum, label, bid = (row[k+'_'+side] for k in ('museum', 'designation', 'bdtns'))
    anchors = [witness(cat, pid, 'museum_no', museum).cite()]
    ids = cat.bdtns.get(pid, set())
    if not re.fullmatch(r'\d{6}', bid) or {s.zfill(6) for s in ids} != {bid}:
        raise ValueError(f'Check BDTNS association at {pid}')
    actual = cat.lookup(pid, 'designation')
    anchors.append(witness(cat, pid, 'designation', actual).cite())
    issues = []
    if actual != label:
        issues.append(dict(kind='designation_difference', comparison=label, catalogue=actual,
                           detail='The comparison and current catalogue use different designations.'))
    return compact(dict(source=SOURCE, source_id=pid, url=BASE+'#'+row['pair'], status='confirmed',
        basis='Explicit P identifier, matching inventory and BDTNS number in both comparisons and CDLI',
        issues=issues, details=dict(credit_source=CREDIT, cdli_anchors=anchors, bdtns=bid,
        cdli_bdtns_keys=sorted(ids), cited_as=label, date_of_origin=row['catalogue_date_'+side],
        snapshot='update' if pid in cat.current else 'base')))


def add_pair(record, row, side, line):
    pair, serial = row['pair'], int(row['position'])
    p, q = pair.split('_')
    target = q if side == 'a' else p
    title = f'pair {serial}, {pair}'
    points = {}
    for edition, (schema, landing, name) in EDITIONS.items():
        url = landing+'#'+pair
        key = 'avsar:ur3:'+edition
        def value(field):
            return row[edition+'_'+field]
        metrics = {k: int(value(k)) for k in ('aligned', 'exact_raw', 'context_added', 'lines_a', 'lines_b')}
        if edition == 'bdtns':
            metrics.update(exported=int(value('exported')), retrieved=DATE)
        else:
            metrics.update(exact_normalized=int(value('exact_normalized')), built=DATE)
        if not (0 < metrics['exact_raw'] <= metrics['aligned'] <= min(metrics['lines_a'], metrics['lines_b'])):
            raise ValueError(f'Check aligned counts on index line {line}')
        sample = dict(a=value('example_a'), b=value('example_b'))
        points[edition] = dict(url=url, schema_version=schema, first_exact_raw_labels=sample, **metrics)
        record.setdefault('publications', []).append(dict(key=key, title=name, authors=AUTHOR, year='2026',
                 reference=title, url=url, type='comparison', status='asserted'))
        record.setdefault('resources', []).append(dict(kind='text_comparison', key=key, url=url,
                 credit=f'{AUTHOR}, {edition.upper()} transcriptions',
                 rights='See the comparison and the underlying transcription source for reuse terms',
                 reference=title, status='asserted', target=target, side=side))
    record.setdefault('relations', []).append(dict(kind='text_parallel', target=target,
        authority=AUTHOR, identity_merge=False, status='candidate', url=BASE+'#'+pair,
        comparison_id=pair, side=side, index_line=line, reference=title,
        catalogue_date_comparison=row['catalogue_date_comparison'],
        shared_rare_sequences=int(row['search_shared']), comparisons=points,
        evidence='Published computational alignment. Counts and line labels retain A/B order in both directions.'))


def rows(cat, cache=None):
    data = list(table('avsar'))
    if cache is not None and [r for _, r in data] != list(extract_index(cache, cat.by_id)):
        raise ValueError('Check the comparison index against both original files')
    records, seen = {}, set()
    for line, row in data:
        p, q = row['pair'].split('_')
        if p == q or frozenset((p, q)) in seen:
            raise ValueError(f'Repeated pair in comparison index line {line}')
        seen.add(frozenset((p, q)))
        for side, pid in zip('ab', (p, q)):
            item = evidence(cat, pid, side, row)
            record = records.setdefault(pid, item)
            if record['details'] != item['details']:
                raise ValueError(f'Inconsistent side metadata for {pid}')
            add_pair(record, row, side, line)
    if len(records) != 32 or len(seen) != 23:
        raise ValueError('Recheck comparison coverage')
    return (records[pid] for pid in sorted(records))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--index', type=Path, required=True)
    args = parser.parse_args()
    from .cdli_inputs import snapshots
    data = list(extract_index(args.cache, {pid for pid, _, _ in snapshots(args.inputs)}))
    with args.index.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=data[0].keys(), delimiter='\t', lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)


if __name__ == '__main__':
    main()
