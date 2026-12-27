"""Check the supplied CDLB 2012:3 HTML, printed coordinates, spans and ORACC endpoint."""

import argparse
import csv
import html
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from lexical.fields import lines

TABLE = Path(__file__).resolve().parents[1] / 'notizia12.tsv'


def plain(text):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', '', text)).split())


def references(article):
    rows = re.findall(r'<tr\b[^>]*>(.*?)</tr>', article, re.S)
    blocks = [plain(r) for r in rows]
    if 'href="/P405912"' not in article or 'Edzard & Farber 1974: 197-198' not in plain(article):
        raise ValueError('Missing tablet or RGTC citation')
    entries = {}
    obverse = blocks[blocks.index('Obv.') : blocks.index('Rev.')]
    for number in ('1', '3', '4', '5'):
        (entry,) = [t for t in obverse if t.startswith(number + '. ')]
        entries['edition', 'P405912', 'obv. ' + number] = entry
    for letter in 'ABCDE':
        (i,) = [i for i, t in enumerate(blocks) if t.startswith(letter + '. ')]
        # A–D name expressions in the heading, E gives the cultic context in the preceding sentence.
        text = rows[i] if letter == 'E' else rows[i + 1]
        heading = 'Tira’aš' if letter == 'E' else blocks[i]
        if letter == 'E' and 'religious events connected with Tira’aš' not in plain(article):
            raise ValueError('Missing cultic context')
        text = re.sub(r'<a href="/(P\d{6})"[^>]*>', r'[\1]', text)
        for part in plain(text).removeprefix('E. ').split('; '):
            (source,) = re.findall(r'\[(P\d{6})\]', part)
            entry = part.replace('[' + source + ']', '')
            entries[letter, source, entry] = heading
    return entries


def verify(db, table, article):
    evidence = references(article)
    counts, seen = Counter(), set()
    with table.open(encoding='utf-8', newline='') as stream:
        for record in csv.DictReader(stream, delimiter='\t'):
            source = record['source']
            code = record['code'].removeprefix('notizia12:')
            locator = record['locator'].partition(', ')[2].split(' (cultic context)')[0]
            if not locator:
                raise ValueError(f'{source}: missing locator')
            if code == 'edition':
                locator = locator.partition(' (')[0]
            matches = [
                heading
                for (group, sid, passage), heading in evidence.items()
                if group == code
                and sid == source
                and re.match(re.escape(locator) + r"(?![0-9'])", passage)
            ]
            if len(matches) != 1 or record['reader_label'] not in matches[0]:
                raise ValueError(f'{source}: missing publication reference or label')
            label = record['word_label']
            face = 'obv.' if label.startswith('o ') else 'rev.'
            if not locator.replace('rev ', 'rev. ').endswith(face + label[1:]):
                raise ValueError(f'{source}: printed coordinate differs')
            rows = db.execute(
                """
                SELECT o.id,d.witness,o.line,o.start,o.end FROM occurrence o
                JOIN lex.document d ON d.source=o.source JOIN reading r ON r.occurrence=o.id
                JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
                JOIN lex.alignment l ON l.id=w.alignment
                WHERE o.source=:source AND o.line=:line AND o.start=:start AND o.end=:end
                  AND o.category=:category AND o.raw=:raw AND o.layer!='canonical' AND NOT o.marked
                  AND w.source=o.source AND w.ref=:ref AND w.label=:word_label
                  AND l.line=o.line AND l.end=o.end AND l.match='exact' AND NOT l.marked""",
                record,
            )
            ((ident, witness, line, start, end),) = rows
            tokens = next(ln.tokens for ln in lines(witness) if ln.number == line)
            if ident in seen or ' '.join(tokens[start:end]) != record['raw']:
                raise ValueError(f'{source}: repeated comparison or different witness')
            seen.add(ident)
            counts[code] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('article', type=Path)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--table', type=Path, default=TABLE)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        print(verify(db, args.table, args.article.read_text(encoding='utf-8')))


if __name__ == '__main__':
    main()
