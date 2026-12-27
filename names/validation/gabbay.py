"""Recheck Gabbay’s table and notes against the publication, witnesses and ORACC references."""

import argparse
import csv
import html
import re
import sqlite3
import subprocess
from collections import Counter
from contextlib import closing
from pathlib import Path

from lexical.fields import lines

TABLE = Path(__file__).resolve().parents[1] / 'gabbay.tsv'
# The first three entries follow the columns of the comparison table on p. 236.
TEXTS = {
    'P110666': ('TCTI 1, 796', 'ITT 2 00796'),
    'P113442': ('MVN 2, 143', 'WMAH 143 = MVN 02 143'),
    'P109901': ('HLC 2, 23', 'HLC 2 023 (pl. 62)'),
    'P111531': ('ITT 5, 6823', 'ITT 5 06823'),
    'P112873': ('MCS 8, 65', 'MCS 8, p. 65 Liv 51 63 44 = Orient 16, p. 82 no. 119'),
    'P113448': ('MVN 2, 149', 'WMAH 149 = MVN 02 149'),
    'P207480': ('MVN 22, 113', 'MVN 22 113'),
    'P145703': ('TCS 1, 185', 'TCS 1 185'),
    'P111632': ('ITT 5, 6925', 'ITT 5 06925'),
    'P133569': ('TÉL 61', 'TÉL 061'),
    'P108976': ('DAS 240', 'DAS 240'),
}
# Immediate written context for comparisons covering only a part of the scholarly expression.
CONTEXT = {
    'P113442.25.2': 'ki-sar ki-sur-ra{ki}',
    'P108976.7.2': 'ki-sar ki#-sur-ra{ki}',
    'P109901.106.5': 'sza3-iri ku3-ga',
    'P109901.89.2': 'ma2 ma2-gan{ki}',
    'P112873.6.5': 'igi e2 unu{ki}-sze3',
    'P113448.11.7': 'igi e2 unu{ki}-sze3',
    'P108976.12.4': 'igi e2 unu-sze3',
}


def publication(pdf, concordance):
    text = ' '.join(
        html.unescape(re.sub('<[^>]+>', '', concordance.read_text(encoding='utf-8'))).split()
    )
    if not all(s in text for s in ('001905', 'CDLI P110666', 'TCTI 1 00796', 'ITT 2 00796')):
        raise ValueError('Missing BDTNS 001905 publication concordance')
    pages = (
        subprocess.check_output(['pdftotext', '-layout', '-f', '244', '-l', '246', str(pdf), '-'])
        .decode('utf-8')
        .split('\f')
    )
    first, second, third = (p.splitlines() for p in pages[:3])

    def column(rows, start=0, stop=None):
        return ' '.join(' '.join(r[start:stop] for r in rows).split()).replace('- ', '')

    # Read each printed cell and footnote separately. Notes 36, 46 and 49 continue
    # in the following column or page in the University of Chicago edition.
    notes = {
        '36': column(first[45:], 0, 58) + ' ' + column(first[43:45], 58),
        '44': column(second[32:38], 59),
        '46': column(second[42:], 59) + ' ' + column(third[37:42], 0, 61),
        '49': column(third[53:], 0, 61).removesuffix('-') + column(third[37:], 61),
    }
    photo = column(third[42:48], 0, 61)
    if not all(label in photo for label in ('ĝir₂', 'muš', 'CDLI', 'r. i: 15')):
        raise ValueError('Missing collation in n. 47')
    cells = {}
    for sid, (start, stop) in zip(list(TEXTS)[:3], ((5, 41), (41, 77), (77, None)), strict=True):
        title = TEXTS[sid][0]
        if title not in first[5][start:stop]:
            raise ValueError(f'{title}: missing table column')
        numbers = [i for i in range(8, 31) if first[i][:5].strip().isdigit()]
        for i, j in zip(numbers, numbers[1:] + [31], strict=True):
            item = first[i][:5].strip()
            cells[sid, item] = column(first[i:j], start, stop)
    return cells, notes


def verify(db, table, pdf, concordance):
    cells, notes = publication(pdf, concordance)
    seen, counts = set(), Counter()
    with table.open(encoding='utf-8', newline='') as stream:
        for record in csv.DictReader(stream, delimiter='\t'):
            sid, label, locator = record['source'], record['reader_label'], record['locator']
            code = record['code'].removeprefix('gabbay:')
            title, publication_name = TEXTS[sid]
            if code == 'table':
                item = re.fullmatch(
                    r'p\. 236 table, ' + re.escape(title) + r', item (\d) \(.+\)', locator
                )
                if not item or (sid, item[1]) not in cells:
                    raise ValueError(f'{sid}: missing table entry')
                text = cells[sid, item[1]]
                if label == 'ĝir₂' and 'n. 47' in locator and record['ref'] == 'P109901.95.4':
                    label = 'Ĝir(?)'
                if label.replace('Holy City', 'Holy-City') not in text:
                    raise ValueError(f'{sid}: missing table label')
            else:
                page = {'36': 236, '44': 237, '46': 237, '49': 238}.get(code)
                if sid == 'P133569':  # continuation of n. 46
                    page = 238
                text = notes.get(code, '')
                if (
                    title not in text
                    or label not in text
                    or not locator.startswith(f'p. {page} n. {code}, {title} (')
                ):
                    raise ValueError(f'{sid}: missing publication or label in n. {code}')
                if code == '44' and sid == 'P145703' and ('the former' not in text or label == 'u₃-sur'):
                    raise ValueError('TCS 1, 185 only supports the first canal in n. 44')
            rows = db.execute(
                """
                SELECT o.id,d.witness,o.line,o.start,o.end,o.marked FROM occurrence o
                JOIN lex.document d ON d.source=o.source JOIN reading r ON r.occurrence=o.id
                JOIN lex.analysis a ON a.id=r.analysis JOIN lex.word w ON w.id=a.word
                JOIN lex.alignment l ON l.id=w.alignment
                WHERE o.source=:source AND o.line=:line AND o.start=:start AND o.end=:end
                  AND o.category=:category AND o.raw=:raw AND o.layer!='canonical'
                  AND w.source=o.source AND w.ref=:ref AND w.label=:word_label
                  AND l.line=o.line AND l.end=o.end AND l.match='exact' AND l.marked=o.marked
                  AND json_extract(d.catalogue,'$.primary_publication')=:title""",
                dict(record, title=publication_name),
            )
            ((ident, witness, line, start, end, marked),) = rows
            tokens = next(ln.tokens for ln in lines(witness) if ln.number == line)
            if ident in seen or ' '.join(tokens[start:end]) != record['raw']:
                raise ValueError(f'{sid}: repeated comparison or different witness')
            if str(marked) != record['marked'] or ('marked)' in locator) != bool(marked):
                raise ValueError(f'{sid}: marks changed')
            if 'local ' + record['word_label'] + (', marked)' if marked else ')') not in locator:
                raise ValueError(f'{sid}: line label mismatch')
            if context := CONTEXT.get(record['ref']):
                offset = 0 if context.startswith(record['raw'] + ' ') else 1
                left = start - offset
                if ' '.join(tokens[left : left + len(context.split())]) != context:
                    raise ValueError(f'{sid}: surrounding expression changed')
            seen.add(ident)
            counts[code] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('concordance', type=Path)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--table', type=Path, default=TABLE)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        print(verify(db, args.table, args.pdf, args.concordance))


if __name__ == '__main__':
    main()
