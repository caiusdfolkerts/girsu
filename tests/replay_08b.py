"""Independently replay the pinned membership trial on local Girsu release files.

Usage: python3 tests/replay_08b.py REPOSITORY [--audit econ-membership.csv] [--index db]
A zero for identical native vectors records an identity even outside trial units.
This tests target minus sum of adopted operands, without interpreting recipes.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
import sqlite3
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

WEIGHTS = {
    'capacity': {'gur': 300, 'barig': 60, 'ban2': 10, 'sila3': 1},
    'mass': {'gu2': 3600, 'ma-na': 60, 'gin2': 1},
    'count': {'count': 1},
}


def rows(directory):
    for path in sorted(directory.glob('part-*.jsonl.gz')):
        with gzip.open(path) as stream:
            yield from map(json.loads, stream)


def trial(quantities):
    if any(not q.get('dimension') or not q.get('components')
           or None in q['components'].values() for q in quantities):
        return 'missing_quantity', '', ''
    dim = quantities[0]['dimension']
    if any(q['dimension'] != dim for q in quantities):
        return 'mixed_dimensions', '', ''
    labels = {(q.get('standard_ref'), (q.get('native_standard') or {}).get('native_term_id'))
              for q in quantities}
    if len(labels) != 1:
        return 'different_standard_labels', dim, ''
    residual = defaultdict(Fraction)
    for i, q in enumerate(quantities):
        for unit, number in q['components'].items():
            residual[unit] += Fraction(number) * (-1 if i else 1)
    if not any(residual.values()):
        return 'equal_native_vector', dim, '0'
    weights = WEIGHTS.get(dim, {})
    if not residual.keys() <= weights.keys():
        return 'unequal_native_vector', dim, ''
    delta = sum(n * weights[u] for u, n in residual.items())
    return ('conditional_difference' if delta else 'conditional_equality'), dim, str(delta)


def census(data):
    complete = {}
    versions = {}
    for row in rows(data / 'default_records'):
        if not row['current']:
            continue
        sid = row['source_id']
        versions[sid] = row['version_hash']
        entries = row['record'].get('entries') or []
        quantities = {m['id']: m.get('adopted') or {} for e in entries for m in (e.get('measurements') or [])}
        for i, entry in enumerate(entries):
            group = entry.get('membership') or {}
            if group.get('state') == 'complete':
                ids = [group['target_measurement_ref'], *group['member_measurement_ids']]
                complete[sid, f'/entries/{i}/membership'] = trial([quantities[m] for m in ids])
    discrepancies = set()
    for row in rows(data / 'graph' / 'accounting_accounts'):
        sid = row['binding']['source_id']
        if versions.get(sid) != row['binding']['version_hash']:
            continue
        for item in row['residuals']:
            if item.get('reason') == 'adopted_value_differs_from_encoded_equation':
                key = sid, item['object']['json_pointer']
                if key in discrepancies:
                    raise ValueError(f'Duplicate discrepancy at {key}')
                discrepancies.add(key)
    return complete, discrepancies


def compare_index(path, complete, discrepancies, export=None):
    """Cross-check every comparable trial delta against the actual query layer."""
    db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        db.execute('BEGIN')
        if db.execute('SELECT mode, messenger_oil FROM metrology').fetchone() != ('conventional', 0):
            raise SystemExit('Use the ordinary conventional index')
        rows = db.execute("SELECT source, pointer, status, residual, unit FROM equation "
                          "WHERE pointer LIKE '%/membership'")
        actual = {(s, p): (status, delta, unit) for s, p, status, delta, unit in rows}
    finally:
        db.close()
    counts = Counter()
    details = []
    bases = {'count': 'count', 'mass': 'gin2', 'capacity': 'sila3'}
    for key, (test, dim, trial_delta) in sorted(complete.items()):
        status, delta, unit = actual[key]
        counts[test, status] += 1
        details.append((*key, key in discrepancies, dim, test, trial_delta, status, delta, unit))
        if test.startswith('conditional_') and status in {'equal', 'different'}:
            if (unit, delta) != (bases[dim], trial_delta) or (status == 'equal') != (delta == '0'):
                raise SystemExit(f'Unexpected residual for {key}: {actual[key]} vs {complete[key]}')
    for (test, status), count in sorted(counts.items()):
        print(f'  {test} -> {status}: {count}')
    # Pin every result and hold, including the individual identities of the
    # seven trial equalities that are insufficient for a production check.
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(('source_id', 'pointer', 'preserved_discrepancy', 'dimension',
                     'trial', 'trial_delta', 'conventional', 'delta', 'unit'))
    writer.writerows(details)
    data = output.getvalue().encode('utf-8')
    digest = hashlib.sha256(data).hexdigest()
    if digest != '507e107d3d3b9534af498cc5e649423a4a93a648efe10b93eda43e777962e2e0':
        raise SystemExit(f'Conventional results differ from the pinned reconciliation ({digest})')
    if export:
        export.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository', type=Path)
    parser.add_argument('--audit', type=Path, help='Path to econ-membership.csv')
    parser.add_argument('--index', type=Path, help='Full conventional metrology index')
    parser.add_argument('--export', type=Path, help='Write all complete comparisons with --index')
    args = parser.parse_args()
    if args.export and not args.index:
        parser.error('--export requires --index')
    complete, discrepancies = census(args.repository / 'data')
    print('Complete memberships:', len(complete), dict(sorted(Counter(v[0] for v in complete.values()).items())))
    print('Preserved discrepancies:', len(discrepancies))
    for (test, dim), count in sorted(Counter(complete[k][:2] for k in discrepancies).items()):
        print(f'  {test} {dim or "unknown"} {count}')
    matches = {k for k, v in complete.items() if v[0] == 'conditional_equality'}
    payload = ''.join(f'{s}\t{p}\n' for s, p in sorted(matches)).encode()
    digest = hashlib.sha256(payload).hexdigest()
    print('Conditional matches:', len(matches), 'SHA-256:', digest)
    if (len(complete), len(discrepancies), len(matches)) != (2495, 848, 521) or matches - discrepancies:
        raise SystemExit('Unexpected trial population')
    if digest != '591dc0e2f9e79bb91860e52d8ac10c977f1e67998b2b0955bd54b110407d3732':
        raise SystemExit('Conditional matches differ from pinned reference')
    if args.audit:
        with args.audit.open(encoding='utf-8', newline='') as stream:
            expected = {(r['source_id'], r['pointer']): (r['test'], r['dimension'], r['conditional_delta'])
                        for r in csv.DictReader(stream) if r['state'] == 'complete'}
        diff = [k for k in sorted(complete.keys() | expected.keys()) if complete.get(k) != expected.get(k)]
        for k in diff[:10]:
            print(k, complete.get(k), expected.get(k))
        if diff:
            raise SystemExit(f'{len(diff)} mismatches')
        print('All complete memberships agree.')
    if args.index:
        compare_index(args.index, complete, discrepancies, args.export)


if __name__ == '__main__':
    main()
