"""Recheck selected final-word readings on supplied BDTNS record pages.

No BDTNS page text, translation or image is written. Coordinates are those
printed in the edition. The local span can include the field marker.
"""

import argparse
import csv
import html
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from lexical.align import technical
from lexical.fields import lines

TABLE = Path(__file__).resolve().parents[1] / 'bdtns-spellings.tsv'


def plain(text):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>', '', text)).split())


def edition(path):
    page = path.read_text(encoding='utf-8')
    (number,) = re.findall(r'BDTNS\s+(\d{6})\s*=', page)
    (source,) = re.findall(r'>CDLI (P\d{6})</a>', page)
    face, column = 'o', None
    words = defaultdict(list)
    for row in re.findall(r'<tr bgcolor="#C8DCCE".*?</tr>', page, re.S | re.I):
        cells = re.findall(r'<td\b.*?>(.*?)</td>', row, re.S | re.I)
        if len(cells) != 2:
            continue
        label, text = map(plain, cells)
        if label.startswith(('r. ', 'o. ')):
            face, label = label[0], label[3:]
        if label and label[0].isalpha():
            column, _, label = label.partition(' ')
        if column and label and text:
            words[f'{face} {column} {label}'].append(text.split()[-1])
    return (source, number), words


def verify(db, table, pages):
    editions = dict(edition(page) for page in pages)
    counts, seen = Counter(), set()
    with table.open(encoding='utf-8', newline='') as stream:
        for record in csv.DictReader(stream, delimiter='\t'):
            source = record['source']
            number = record['code'].removeprefix('bdtns-spelling:')
            key = source, number
            label = record['word_label']
            if record['url'] != 'https://bdtns.cesga.es/' + number or key not in editions:
                raise ValueError(f'{key}: missing edition or wrong URL')
            (term,) = editions[key].get(label, ())
            if technical(term) != technical(record['reader_label']):
                raise ValueError(f'{key}, {label}: BDTNS spelling differs')
            # The anchor must belong to this reading. Only an explicit edition
            # conflict may have a separate final word in the alignment group.
            results = db.execute(
                """
                SELECT o.id, d.witness, o.line, o.start, o.end, l.match, w.form, a.pos
                FROM occurrence o JOIN lex.document d ON d.source=o.source
                JOIN lex.piece p ON p.target=o.target
                JOIN lex.alignment l ON l.id=p.alignment
                JOIN lex.word w ON w.alignment=l.id JOIN lex.analysis a ON a.word=w.id
                WHERE o.source=:source AND o.category=:category AND o.raw=:raw
                  AND o.line=:line AND o.start=:start AND o.end=:end
                  AND o.layer!='canonical' AND NOT o.marked AND NOT l.marked
                  AND l.line=o.line AND l.start=o.end-1 AND l.end=o.end
                  AND w.source=o.source AND w.ref=:endpoint AND w.label=:word_label
                  AND w.form=w.frag AND a.kind='word'
                  AND EXISTS (SELECT 1 FROM bdtns b WHERE b.source=o.source AND b.number=:number)
                  AND EXISTS (SELECT 1 FROM reading r JOIN lex.analysis f ON f.id=r.analysis
                      JOIN lex.word h ON h.id=f.word WHERE r.occurrence=o.id
                      AND h.source=o.source AND h.ref=:ref AND h.label=w.label
                      AND (h.id=w.id OR (l.match='conflict' AND o.method='edition'
                           AND h.line_no=w.line_no AND h.position=w.position-1 AND h.form='a-ša₃')))
            """,
                dict(record, number=number),
            )
            ((oid, witness, line, start, end, match, form, pos),) = results
            tokens = next(ln.tokens for ln in lines(witness) if ln.number == line)
            if oid in seen or ' '.join(tokens[start:end]) != record['raw']:
                raise ValueError(f'{key}, {label}: duplicate or wrong span')
            seen.add(oid)
            local, compared = technical(tokens[end - 1]), technical(term)
            if match == 'conflict' and pos == 'X' and technical(form) == compared:
                kind = 'other edition'
            elif match != 'exact' or technical(form) != local:
                raise ValueError(f'{key}, {label}: unexpected word alignment')
            elif local == compared:
                kind = 'same'
            elif local.casefold() == compared.casefold():
                kind = 'case'
            else:
                kind = 'variant'
            if (record['alignment'] == 'same') != (kind == 'same'):
                raise ValueError(f'{key}, {label}: inconsistent comparison')
            place = ('obv.' if label.startswith('o ') else 'rev.') + label[1:]
            note = ' (case)' if kind == 'case' else ''
            if record['locator'] != f'{number}, {place}, final word{note}':
                raise ValueError(f'{key}, {label}: printed reference differs')
            counts[kind] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pages', type=Path, nargs='+')
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--table', type=Path, default=TABLE)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        print(verify(db, args.table, args.pages))


if __name__ == '__main__':
    main()
