"""Recheck the Notizia (2022) loan-table concordance using Poppler pdftotext -layout."""

import csv
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from subprocess import check_output

from lexical.fields import lines


def pack(value):
    return ''.join(value.replace('ᵈ', 'd').replace('ᵏⁱ', 'ki').split())


def publication(value):
    return re.sub(r'(?<!\d)0+(?=\d)', '', re.sub(r'[, ]+', ' ', value.strip())).lower()


def publications(witness, catalogue):
    """Match printed volume/number or British Museum number, never just a date."""
    title = witness.splitlines()[0].partition('=')[2].strip()
    cat = json.loads(catalogue or '{}')
    keys = set()
    for value in (title, cat.get('primary_publication'), cat.get('museum_no')):
        if value:
            for ref in value.split('='):
                keys.add(publication(ref.split('(')[0]))
    return keys


def references(pdf):
    text = check_output(['pdftotext', '-layout', '-f', '21', '-l', '30', pdf, '-']).decode()
    for page, block in enumerate(text.split('\f')[:10], 174):
        rows = block.splitlines()
        header = next(row for row in rows if 'Storage facility' in row)
        tags = [
            'Storage facility',
            'Barley',
            'Provider',
            'Conveyor',
            'Recipient',
            'Beneficiaries',
            'Institution',
            'Remarks',
            'Date',
            'Text',
        ]
        x = [header.index(tag) for tag in tags] + [1000]
        # Correct the left or right edge when a glyph exceeds its nominal
        # column width in pdftotext -layout. No transliteration substitutions.
        if page == 176:
            x[4], x[6] = 68, 131
        if page == 178:
            x[6] = 130
        if page == 179:
            x[4] = 64
        starts = []
        for i, line in enumerate(rows):
            match = re.search(r'\b(Š 48|AS 1)(?: [ivx]+(?:diri)?)?\s+([A-Z].*?)\s*$', line[133:])
            if match:
                starts.append((i, 10 if match[1] == 'Š 48' else 11, match[2].split(' = ')[0]))
        for j, (first, table, pub) in enumerate(starts):
            last = starts[j + 1][0] if j + 1 < len(starts) else len(rows)
            chunk = rows[first:last]
            if any('Tab. 11:' in row for row in chunk):
                chunk = chunk[: next(i for i, row in enumerate(chunk) if 'Tab. 11:' in row)]
            if page == 181 and 'ni-' in chunk[0][:26]:
                x[1] = 27
            cells = {
                tag.lower(): ' '.join(row[x[k] : x[k + 1]].strip() for row in chunk)
                for k, tag in enumerate(tags)
            }
            cells['recipient'], _, cells['seal'] = (
                cells['recipient'].replace('Royal seal:', 'Seal:').partition('Seal:')
            )
            yield (str(table), str(page), pub), cells


def verify(pdf, lexical, database, path):
    db = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    db.execute('ATTACH ? AS lex', (lexical.resolve().as_uri() + '?mode=ro',))
    published = dict(references(pdf))
    assert len(published) == 83
    seen = set()
    sids = set()
    counts = Counter()
    with path.open(newline='', encoding='utf-8') as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            source, raw, category = map(row.get, ('source', 'raw', 'category'))
            line, start, end = [int(row[k]) for k in ('line', 'start', 'end')]
            anchor = (source, line, start, end)
            assert anchor not in seen and source != 'P320170', row
            seen.add(anchor)
            sids.add(source)
            witness, cat = db.execute(
                'SELECT witness, catalogue FROM lex.document WHERE source=?', (source,)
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
                (occurrences[0][0], row['code']),
            ).fetchall() == [(row['reader_label'],)], row
            loc = row['locator'].split(' (')[0]
            table, page, pub, col = re.fullmatch(
                r'table (\d+), p\. (\d+), (.+), ([a-z ]+)', loc
            ).groups()
            assert row['code'] == 'notizia22:' + table
            key = pub.replace('=', ' & ')
            if ' BM ' in key:
                key = 'BM ' + key.partition(' BM ')[2]
            assert publication(key) in publications(witness, cat), row
            value = published[table, page, pub][col]
            assert pack(row['reader_label']) in pack(value), row
            marker = next(
                (
                    ln
                    for ln in reversed(witness.splitlines()[: line - 1])
                    if ln.startswith('@') and not ln.startswith('@column')
                ),
                '',
            )
            assert (col == 'seal') == marker.startswith('@seal'), row
            counts[category] += 1
    print(len(seen), 'spans on', len(sids), 'tablets', dict(counts))


if __name__ == '__main__':
    verify(*map(Path, sys.argv[1:]))
