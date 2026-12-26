"""Compare labels for shared spellings. Do not copy external lists into the index."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from lexical.snapshot import checksum
from names.query import Index
from names.resolve import search_key


def load(path, edited):
    readings = defaultdict(set)
    quoting = csv.QUOTE_NONE if edited else csv.QUOTE_MINIMAL
    with path.open(encoding='utf-8-sig', newline='') as stream:
        lines = csv.reader(stream, delimiter='\t', quoting=quoting)
        if 'Transliteration' not in next(lines):
            raise ValueError(f'Unexpected header in {path}')
        total = 0
        for line in lines:
            _, form, label, *_ = [value for value in line if value]
            if edited:
                # The Drehem file uses the BDTNS ASCII conventions in the
                # Veldhuis notebook. The automatic CSV already uses Unicode.
                form = form.casefold().replace('c', 'š').replace('sy', 'ṣ').replace('ty', 'ṭ')
            match = re.fullmatch(r'(.+?)\[\]([A-Z]+)', label.strip())
            readings[search_key(form)].add(match.groups() if match else None)
            total += 1
    return readings, total


def classify(choices, cf, pos):
    if not choices:
        return 'absent'
    if len(choices) > 1:
        return 'several'
    value = next(iter(choices))
    if not value:
        return 'no_label'
    if value[1] != pos:
        return 'different_class'
    return 'same' if value[0] == cf else 'different_cf'


def compare(records, path, edited):
    labels, total = load(path, edited)
    results = defaultdict(Counter)
    for category, raw, cf, pos, n in records:
        outcome = classify(labels.get(search_key(raw)), cf, pos)
        results[category][outcome] += n
    return {'sha256': checksum(path), 'input_rows': total, 'occurrences': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path('girsu-names.sqlite3'))
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('--automatic', type=Path, required=True)
    parser.add_argument('--edited', type=Path, required=True)
    args = parser.parse_args()
    with Index(args.db, args.lexical) as index:
        records = list(
            index.db.execute("""
            SELECT o.category,o.raw,a.cf,a.pos,count(*)
            FROM occurrence o JOIN reading r ON r.occurrence=o.id AND r.part=0
            JOIN analysis a ON a.id=r.analysis
            WHERE o.layer!='canonical' AND o.target IS NOT NULL AND o.status='supported'
              AND o.method IN ('exact','temple') AND a.kind='word'
            GROUP BY o.category,o.raw,a.cf,a.pos""")
        )
    print(
        json.dumps(
            {
                'automatic': compare(records, args.automatic, False),
                'drehem': compare(records, args.edited, True),
            },
            sort_keys=True,
        )
    )


if __name__ == '__main__':
    main()
