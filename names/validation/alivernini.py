"""Check the CDLB 2017:1 comparison against the live article and local spans."""

import csv
import html
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from lexical.fields import lines


def plain(markup):
    return ' '.join(html.unescape(re.sub('<[^>]*>', '', markup)).split())


def edition(article):
    starts = list(
        re.finditer(r'&sect;3\.(\d+)\.&ensp;\s*<a href="/(P\d+)" target="_blank">BM (\d+)</a>', article)
    )
    for m in starts:
        n, sid, number = m.groups()
        if int(n) not in range(2, 7):
            continue
        printed = article[m.end() :]
        table = re.search('<table.+?</table>', printed, re.S).group()
        face = column = ''
        for row in re.findall('<tr[^>]*>.+?</tr>', table, re.S | re.I):
            value = plain(row)
            if value in ('Obverse', 'Reverse', 'Seal'):
                face = {'Obverse': 'obv.', 'Reverse': 'rev.', 'Seal': 'seal'}[value]
                column = ''
            if value.startswith('Column '):
                column = ['I ', 'II '][int(value.split()[1]) - 1]
            cells = re.findall('<td[^>]*>(.+?)</td>', row, re.S | re.I)
            if len(cells) != 4:
                continue
            label = face + ' ' + column + plain(cells[1]).strip('.').replace('’', '′').replace("'", '′')
            reference = f'§3.{n}.1, BM {number}, {label}'
            yield (sid, n, reference), plain(cells[3])


def verify(article_file, lexical, database, path):
    article = article_file.read_text(encoding='utf-8')
    assert 'creativecommons.org/licenses/by/4.0/' in article
    published = dict(edition(article))
    db = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    db.execute('ATTACH ? AS lex', (lexical.resolve().as_uri() + '?mode=ro',))
    total = Counter()
    seen = set()
    with path.open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            source, raw, code, locator, category = map(
                row.get, ('source', 'raw', 'code', 'locator', 'category')
            )
            line, start, end = [int(row[k]) for k in ('line', 'start', 'end')]
            anchor = (source, line, start, end)
            assert anchor not in seen, row
            seen.add(anchor)
            witness, museum = db.execute(
                "SELECT witness,json_extract(catalogue,'$.museum_no') FROM lex.document WHERE source=?",
                (source,),
            ).fetchone()
            span = next(part.tokens for part in lines(witness) if part.number == line)
            assert ' '.join(span[start:end]) == raw, row
            occurrences = db.execute(
                """
                SELECT id FROM occurrence WHERE source=? AND line=? AND start=? AND end=?
                    AND raw=? AND category=? AND layer<>'canonical'""",
                (*anchor, raw, category),
            ).fetchall()
            assert len(occurrences) == 1, row
            assert db.execute(
                'SELECT reader_label FROM bibliography WHERE occurrence=? AND code=?',
                (occurrences[0][0], code),
            ).fetchall() == [(row['reader_label'],)], row
            project, n = code.split(':')
            reference = re.split(r', cf\.| \(', locator)[0]
            assert reference.startswith(f'§3.{n}.1, BM {int(museum.split()[1])}, '), row
            published_label = published[source, n, reference]
            assert row['reader_label'] in published_label, (row, published_label)
            total[category] += 1
    print(len(seen), dict(total))


if __name__ == '__main__':
    verify(*map(Path, sys.argv[1:]))
