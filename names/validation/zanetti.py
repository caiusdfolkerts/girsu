"""Audit Girsu citations against Zanetti (2023), DOI 10.13133/9788893772914.

python3 -m names.validation.zanetti book.pdf lexical.sqlite3 names.sqlite3 names/zanetti*.tsv

Requires pdftotext. Verifies printed addresses and local anchors. Selection of
the passages within each dossier is editorial and requires human review.
"""

import csv
import hashlib
import re
import sqlite3
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from lexical.fields import lines

PDF = '2b4e40c0895bf9d1cbded894abd3ed9de57922dede2074271b3b24c64dfdc947'
DOI = 'https://doi.org/10.13133/9788893772914'
ROMAN = '0 i ii iii iv v vi vii viii ix x xi xii xiii xiv xv xvi xvii'.split()


def key(text):
    """Match printed publication numbers despite punctuation and zero padding."""
    text = (
        unicodedata.normalize('NFKD', text.upper().replace('–', '-').replace('−', '-'))
        .encode('ascii', 'ignore')
        .decode()
    )
    text = re.sub(r'\b(?:NO|P)\.', ' ', text)
    return ' '.join(s.lstrip('0') or '0' for s in re.findall('[A-Z]+|[0-9]+', text))


def publications(db):
    result = defaultdict(set)
    for sid, header, editions, museum in db.execute("""
        SELECT source,substr(witness,12,instr(witness,char(10))-12),
               json_extract(catalogue,'$.primary_publication'),json_extract(catalogue,'$.museum_no')
        FROM lex.document"""):
        for title in [header, museum] + (editions or '').split(' = '):
            if title:
                result[key(title)].add(sid)
    return result


def tablet_lines(witness):
    """Use continuous column numbers, excluding seals, edges and multi-object witnesses."""
    assert not re.search(r'(?m)^@(?:envelope|case|bulla|prism|fragment)', witness)
    addresses = defaultdict(list)
    col = 0
    side = new_side = True
    for part in lines(witness):
        if part.raw.startswith(('@seal', '@object')):
            break
        if part.raw.startswith(('@obverse', '@reverse')):
            side = new_side = True
        if part.raw.startswith(('@left', '@right', '@bottom', '@top')):
            side = False
        if not side:
            continue
        if part.raw.startswith('@column') or (part.label and new_side):
            col += 1
            new_side = False
        if part.label and re.fullmatch(r"[0-9]+['′]?", part.label):
            addresses[col, int(part.label.rstrip("'′"))].append(part.number)
    return addresses


def printed(row, witness, pub, pages, headings):
    """Check the dossier heading or a publication with a printed tablet line range."""
    sid, code, locator = map(row.get, ('source', 'code', 'locator'))
    if code.startswith('zanetti:'):
        inference = ' (context inferred by author)'
        assert locator.endswith(inference) == (row.get('inferred') == '1'), row
        at = re.fullmatch(r'dossier (\d+), p\. (\d+)(?: n\. (\d+))?', locator.removesuffix(inference))
        assert at and code == 'zanetti:' + at[1], row
        p = int(at[2])
        dossier = max(page for page in headings if page <= p)
        number, title = headings[dossier]
        assert number == at[1] and p <= 547, row
        if at[3]:
            assert re.search(r'(?<!\d)' + at[3] + r'(?!\d)', pages[p]), row
        original = key(witness.splitlines()[0].partition('=')[2])
        if number == '10':
            # Witness gives the first plate and museum number. See cdli.earth/artifacts/108472.
            assert sid == 'P108472' and original == key('CT 03 pl 35 BM 021335'), row
            assert key(title) == key('CT 3, 35 pl. 35-39'), row
        else:
            assert original == key(title), row
        return

    at = re.fullmatch(
        r'p\. (\d+)(?: n\. (\d+))?, (.+) \((([ivx]+)′? (\d+)′?(?:–(?:([ivx]+)′? )?(\d+)′?)?)\)',
        locator,
    )
    assert at and code == 'zanetti-lines:' + at[1], row
    p, note, title, label, col, start, end_col, end = at.groups()
    assert pub[key(title)] == {sid}, row
    body = pages[int(p)]
    if note:
        marker = re.search(r'(?m)^\s*' + note + r'\s*$', body)
        assert marker, row
        next_note = r'(?m)^\s*' + str(int(note) + 1) + r'\s*$'
        body = re.split(next_note, body[marker.end() :], maxsplit=1)[0]
    assert ' ' + key(title + ' ' + label) + ' ' in ' ' + key(body) + ' ', row
    lo = ROMAN.index(col), int(start)
    hi = ROMAN.index(end_col or col), int(end or start)
    addresses = tablet_lines(witness)
    assert lo in addresses and hi in addresses, row
    assert any(lo <= k <= hi and v == [int(row['line'])] for k, v in addresses.items()), row


def verify(pdf, lexical, database, *paths, anchors_only=False):
    assert paths and hashlib.sha256(pdf.read_bytes()).hexdigest() == PDF
    raw = subprocess.check_output(['pdftotext', '-layout', str(pdf), '-'], text=True)
    pages = dict(enumerate(raw.split('\f')[:-1], -11))
    headings = {}
    for p in range(358, 548):
        found = re.search(r'(?m)^\s*DOSSIER n\. (\d+) +(.+)$', pages[p])
        if found:
            headings[p] = found.groups()
    assert [int(n) for n, title in headings.values()] == list(range(1, 28))
    db = sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)
    db.execute('ATTACH ? AS lex', (lexical.resolve().as_uri() + '?mode=ro',))
    pub = publications(db)
    seen, counts = set(), Counter()
    for path in paths:
        with path.open(encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                sid = row['source']
                line, start, end = (int(row[k]) for k in ('line', 'start', 'end'))
                anchor = (sid, line, start, end, row['category'])
                assert anchor not in seen, row
                seen.add(anchor)
                (witness,) = db.execute(
                    'SELECT witness FROM lex.document WHERE source=?', (sid,)
                ).fetchone()
                printed(row, witness, pub, pages, headings)
                tokens = next(x.tokens for x in lines(witness) if x.number == line and x.label)
                assert 0 <= start < end <= len(tokens) and ' '.join(tokens[start:end]) == row['raw'], row
                if 'ref' in row:
                    matches = db.execute(
                        """
                        SELECT a.start,a.end,w.ref FROM lex.alignment a JOIN lex.word w ON w.alignment=a.id
                        WHERE a.source=:source AND a.line=:line AND a.start>=:start AND a.end<=:end
                          AND a.match='exact' ORDER BY a.start""",
                        row,
                    ).fetchall()
                    assert [(a, b) for a, b, ref in matches] == [
                        (j, j + 1) for j in range(start, end)
                    ], row
                    assert row['ref'] in [ref for a, b, ref in matches], row
                if not anchors_only:
                    hits = db.execute(
                        """
                        SELECT o.id,o.status,b.url,b.citation FROM occurrence o
                        LEFT JOIN bibliography b ON b.occurrence=o.id AND b.code=:code
                        WHERE o.source=:source AND o.line=:line AND o.start=:start AND o.end=:end
                          AND o.category=:category AND o.raw=:raw AND o.layer<>'canonical'""",
                        row,
                    ).fetchall()
                    assert len(hits) == 1, row
                    oid, status, url, citation = hits[0]
                    assert url == DOI and row['locator'] in citation, row
                    if 'ref' in row:
                        assert (
                            status != 'supported'
                            and db.execute(
                                """
                            SELECT 1 FROM reading r JOIN lex.analysis a ON r.analysis=a.id
                            JOIN lex.word w ON w.id=a.word WHERE r.occurrence=? AND w.ref=?""",
                                (oid, row['ref']),
                            ).fetchone()
                        ), row
                counts[path.name] += 1
    db.close()
    print(len(seen), dict(counts))


if __name__ == '__main__':
    args = sys.argv[1:]
    check = args[0] == '--anchors-only'
    verify(*map(Path, args[1:] if check else args), anchors_only=check)
