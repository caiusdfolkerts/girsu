"""Replay masked passage judgments against the current names index."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from names.query import Index

HERE = Path(__file__).resolve().parent
TABLES = ('review.tsv', 'review2.tsv', 'review3.tsv')
FIELDS = ('refs', 'cf', 'pos', 'transcription', 'decision')


def readings(row, first):
    words = [a for a in row['readings'] if a['kind'] == 'word']
    whole = [a for a in row['readings'] if a['part'] == 0 and a['kind'] in ('word', 'psu')]
    forms = (whole or words) if first else words
    return {
        'refs': ' '.join(a['ref'] for a in words),
        'cf': ' '.join(a['cf'] for a in forms),
        'pos': ' '.join(a['pos'] for a in forms),
    }


def decision(row, first):
    if first:
        return {'supported': 'match', 'candidate': 'open'}.get(row['status'], row['status'])
    if row['status'] == 'supported':
        if row['level'] == 'name' and row['method'] == 'attested_base':
            return 'variant'
        return row['level']
    if row['reported']:
        return 'qualified'
    return 'open' if row['status'] == 'candidate' else row['status']


def locate(index, case, first):
    rows = index.search(
        source=case['source'], category=case['category'], line=int(case['line']), status='all'
    )
    candidates = [r for r in rows if (r['start'], r['end']) == (int(case['start']), int(case['end']))]
    matches = [r for r in candidates if r['owner'] == (case['owner'] or None)]
    if not matches and first and not case['owner']:
        # A later prefix analysis can attach a previously unowned span to a mention.
        matches = [
            r
            for r in candidates
            if r['method'] in ('base', 'attested_base') and readings(r, first)['refs'] == case['refs']
        ]
    return matches


def check(index, folder=HERE):
    groups = defaultdict(Counter)
    differences = []
    seen = set()
    for number, name in enumerate(TABLES, 1):
        first = number == 1
        with (folder / name).open(encoding='utf-8', newline='') as stream:
            for case in csv.DictReader(stream, delimiter='\t'):
                key = (number, case['case'])
                if key in seen:
                    raise ValueError(f'Duplicate review case {key}')
                seen.add(key)
                matches = locate(index, case, first)
                result = Counter(total=1)
                detail = dict(round=number, **case)
                if len(matches) != 1:
                    method = 'unmatched' if not matches else 'ambiguous'
                    detail['resolution'] = method
                    differences.append(detail)
                else:
                    (row,) = matches
                    method = row['method']
                    actual = readings(row, first)
                    result['resolved'] = 1
                    for field in actual:
                        result[field] = int(actual[field] == case[field])
                    result['transcription'] = int(all(result[k] for k in ('refs', 'cf', 'pos')))
                    actual['assessment'] = decision(row, first)
                    result['decision'] = int(actual['assessment'] == case['assessment'])
                    if (
                        not result['transcription']
                        or not result['decision']
                        or (row['owner'] != (case['owner'] or None))
                    ):
                        detail['current'] = dict(
                            actual,
                            owner=row['owner'],
                            raw=row['raw'],
                            method=method,
                            status=row['status'],
                            level=row['level'],
                            reported=row['reported'],
                        )
                        differences.append(detail)
                for group in ('all', str(number), f'{number}/{case["category"]}/{method}'):
                    groups[group].update(result)
    return {
        'agreement': {
            group: {k: counts[k] for k in ('total', 'resolved', *FIELDS)}
            for group, counts in sorted(groups.items())
        },
        'differences': differences,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--lexical', required=True)
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        print(json.dumps(check(index), ensure_ascii=False, indent=2))
