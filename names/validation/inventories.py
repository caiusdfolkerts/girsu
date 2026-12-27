"""Recheck the tablet inventory and basket translations against pinned witnesses.

The optional CSV checks CDLI's genre comments and Nelson concordances.
The optional PDF is the ETANA scan of the 1910 ITT II inventory. Page 16,
item 723, was read directly. The checksum identifies that scan, not its OCR.
"""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from lexical.fields import lines
from names.validation.translations import verify as translations

TABLES = Path(__file__).resolve().parents[1]
ITT2 = '650bbda05e712ec8b96268f7d151d19baf9cf3f96385e5d5e30795f6e7af1af5'


def read(path, separator='\t'):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        yield from csv.DictReader(stream, delimiter=separator)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def basket_comments(rows, catalogue):
    counts = Counter()
    for row in rows:
        source = row['source']
        artifact = catalogue[source]
        comment = artifact['genres_comment'].strip()
        if 'pisan dub-da' in row['note']:
            require(comment.startswith('pisan dub-da Basket label: pisan-dub-da '), source)
            counts['different'] += 1
        else:
            require(comment.startswith('pisan-dub-ba') and artifact['artifact_type'] == 'tag', source)
            counts['same'] += 1
        keys = artifact['publications_key'].split('; ')
        refs = artifact['publications_exact_ref'].split('; ')
        published = [r for k, r in zip(keys, refs, strict=True) if k == 'Nelson1976pisandubba']
        if published:
            require(
                len(published) == 1 and 'Nelson (1976), ' + published[0] + '.' in row['note'], source
            )
            counts['nelson'] += 1
        else:
            require('Nelson' not in row['note'], source)
    return dict(counts)


def baskets(db, table):
    translations(db, table)
    rows = list(read(table))
    for row in rows:
        source = row['source']
        label = 'o 2' if source == 'P110944' else 'o 1'
        require(row['code'] == 'basket:' + source and row['assessment'] == 'alternate', source)
        require(row['raw'] == 'pisan-dub-ba' and row['locator'] == 'obverse ' + label[2:], source)
        words = db.execute(
            """
            SELECT w.ref, w.form, a.cf, a.gw, a.pos, a.epos, l.local_text, l.match
            FROM lex.word w JOIN lex.analysis a ON a.word=w.id
            JOIN lex.alignment l ON w.alignment=l.id
            WHERE w.source=:source AND w.label=:label AND l.line=:line
              AND l.start=:start AND l.end=:end AND NOT l.marked
            ORDER BY w.position""",
            dict(row, label=label),
        )
        first, second = row['refs'].split()
        require(
            list(words)
            == [
                (first, 'pisan', 'bisaŋ', 'basket', 'N', 'N', row['raw'], 'segmented'),
                (second, 'dub-ba', 'dub', 'tablet', 'N', 'N', row['raw'], 'segmented'),
            ],
            source,
        )
    return rows


def inventory(db, table):
    witness, catalogue = db.execute(
        "SELECT witness,catalogue FROM lex.document WHERE source='P110592'"
    ).fetchone()
    require(witness.splitlines()[0].strip() == '&P110592 = ITT 2, 00723', 'witness header')
    require(json.loads(catalogue)['primary_publication'] == 'TCTI 1 00723', 'catalogue')
    tokens = {line.number: line.tokens for line in lines(witness)}
    counts = Counter()
    seen = set()
    for row in read(table):
        line, start, end = (int(row[k]) for k in ('line', 'start', 'end'))
        raw = ' '.join(tokens[line][start:end])
        require(raw == row['raw'] and re.fullmatch(r'(?:a-sza3 )?a-gesztin-na(?:-ta)?', raw), row)
        require(row['source'] == 'P110592' and row['reader_label'] == 'A-geštin-na', row)
        require(row['category'] == 'place' and row['code'] == 'itt2:723', row)
        require(line not in seen, line)
        seen.add(line)
        words = db.execute(
            """
            SELECT w.form, w.label, l.local_text FROM occurrence o
            JOIN reading r ON r.occurrence=o.id JOIN lex.analysis a ON a.id=r.analysis
            JOIN lex.word w ON w.id=a.word JOIN lex.alignment l ON l.id=w.alignment
            WHERE o.source=:source AND o.raw=:raw AND o.category=:category
              AND o.line=:line AND o.start=:start AND o.end=:end AND o.layer!='canonical'
              AND NOT o.marked AND NOT l.marked AND l.match='exact'
              AND a.cf='aŋeštinak' AND a.gw='vinegar' AND a.pos='N' AND a.epos='N'
              AND w.source=o.source AND w.ref=:ref AND w.form=w.frag
              AND l.line=o.line AND l.start=o.end-1 AND l.end=o.end""",
            row,
        )
        ((form, label, spelling),) = words
        require(spelling == raw.split()[-1] and form == spelling.replace('sz', 'š'), row)
        place = ('obv.' if label.startswith('o ') else 'rev.') + label[1:]
        modifier = ', local -ta' if form.endswith('-ta') else ''
        require(
            row['locator'] == f'p. 16, no. 723 (tablet inventory, field). Compare {place}{modifier}', row
        )
        counts[form] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--tables', type=Path, default=TABLES)
    parser.add_argument('--catalogue', type=Path)
    parser.add_argument('--itt2', type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        inventory_report = inventory(db, args.tables / 'itt2.tsv')
        basket_rows = baskets(db, args.tables / 'basket.tsv')
    result = dict(itt2=inventory_report, baskets=len(basket_rows), catalogue=None, scan=None)
    if args.catalogue:
        sources = {r['source'] for r in basket_rows} | {'P110592'}
        catalogue = {
            'P' + r['artifact_id']: r
            for r in read(args.catalogue, ',')
            if 'P' + r['artifact_id'] in sources
        }
        require(catalogue['P110592']['designation'] == 'ITT 2, 00723', 'P110592')
        result['catalogue'] = basket_comments(basket_rows, catalogue)
    if args.itt2:
        result['scan'] = hashlib.sha256(args.itt2.read_bytes()).hexdigest()
        require(result['scan'] == ITT2, 'ETANA ITT 2 scan differs')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
