"""Recheck the Greco concordance against the CDLJ HTML and built Girsu database.

From the repository root, with the four or five filenames supplied:
python3 -m names.validation.greco article.html lexical.sqlite3 names.sqlite3 greco-labels.tsv [greco.tsv]
"""

import csv
import html
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from lexical.align import technical
from lexical.fields import lines


def plain(markup):
    return ' '.join(html.unescape(re.sub('<[^>]*>', '', markup)).split())


def edition(article):
    """Read published section numbers, P-numbers and printed line labels."""
    headings = list(
        re.finditer(r'&sect;(5\.[^<]{1,14}?)\s*Text (\d+):[\s\S]{1,45}?href="/(P[0-9]+)">', article)
    )
    assert len(headings) == 29
    for m in headings:
        section, n, source = m.groups()
        table = re.search('<table.+?</table>', article[m.end() :], re.S).group()
        face = column = ''
        for row in re.findall('<tr[^>]*>.+?</tr>', table, re.S | re.I):
            value = plain(row)
            if value in ('Obverse', 'Reverse'):
                face, column = value.lower()[:3] + '.', ''
            if value.endswith(' edge'):
                face, column = value, ''
            if value.startswith('column '):
                column = value.split()[1].upper() + ' '
            cells = re.findall('<td[^>]*>(.+?)</td>', row, re.S | re.I)
            if len(cells) < 3 or not plain(cells[0]):
                continue
            label = face + ' ' + column + plain(cells[0]).strip('.').replace('’', '′')
            reference = f'§{section[:-1]}, text {n}, {label}'
            raw = re.sub(r'<sup><a href="#n\d+" id="r\d+">\[\d+\]</a></sup>', '', cells[1])
            # The supplied divine determinative is visible in the PDF, but
            # is disguised as an empty tag in several HTML transcriptions.
            raw = raw.replace('<sup><d></d></sup>', '{<d>}')
            raw = plain(re.sub(r'<sup>([^<]+?)</sup>', r'{\1}', raw)).replace('-/', '-')
            yield (source, n, reference), (raw, plain(cells[2]))


def verify(article_file, lexical, database, *paths):
    article = article_file.read_text(encoding='utf-8')
    assert 'creativecommons.org/licenses/by/4.0/' in article
    published = dict(edition(article))
    db = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    db.execute('ATTACH ? AS lex', (lexical.resolve().as_uri() + '?mode=ro',))
    total = Counter()
    seen = set()
    for path in paths:
        with path.open(newline='', encoding='utf-8') as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                source, raw, code, locator = map(row.get, ('source', 'raw', 'code', 'locator'))
                line, start, end = [int(row[k]) for k in ('line', 'start', 'end')]
                key = source, line, start, end
                assert key not in seen, key
                seen.add(key)
                category = 'person' if 'reader_label' in row else 'place'
                (witness,) = db.execute(
                    'SELECT witness FROM lex.document WHERE source=?', (source,)
                ).fetchone()
                tokens = next(part.tokens for part in lines(witness) if part.number == line)
                assert ' '.join(tokens[start:end]) == raw, row
                occurrences = db.execute(
                    """
                    SELECT id FROM occurrence WHERE source=? AND line=? AND start=? AND end=?
                        AND raw=? AND category=? AND layer <> 'canonical'""",
                    (*key, raw, category),
                ).fetchall()
                assert len(occurrences) == 1, row
                assert db.execute(
                    'SELECT reader_label,alignment FROM bibliography WHERE occurrence=? AND code=?',
                    (occurrences[0][0], code),
                ).fetchall() == [(row.get('reader_label'), row.get('alignment'))], row
                project, n = code.split(':')
                if project == 'greco-note':
                    assert source in {'P100286', 'P112876'} and n == '2'
                    note = article.split('&sect;5.1.2.1.2.', 1)[1].split('</p>', 1)[0]
                    assert f'href="/{source}"' in note, row
                    total['tentative comparison'] += 1
                    continue
                reference = re.split(r', cf\.| \(', locator)[0]
                written, translation = published[source, n, reference]
                if category == 'person':
                    label = row['reader_label']
                    assert re.search(
                        r'(?<![A-ZŠĜḪṢṬ’\-])' + re.escape(label) + r'(?![\w’\-])', translation
                    ), row
                    same = technical(raw) in map(technical, written.split())
                    assert same == (row['alignment'] == 'same'), row
                    total['person, exact' if same else 'person, different edition reading'] += 1
                else:
                    assert re.search(r'field|village|Pasir', translation, re.I), row
                    section = locator.partition('cf. §')[2]
                    paragraph = article.split('&sect;' + section, 1)[1].split('</p>', 1)[0]
                    assert f'/{source}' in paragraph or (n == '29' and '29' in paragraph), row
                    total['field passage'] += 1
    print(dict(total))


if __name__ == '__main__':
    verify(*map(Path, sys.argv[1:]))
