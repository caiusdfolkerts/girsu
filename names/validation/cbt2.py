"""Verify CBT II comparisons against the local edition, accounting roles and optional scan."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
import subprocess
from collections import Counter
from contextlib import closing
from pathlib import Path

from names.validation.translations import digest, occurrence

TABLE = Path(__file__).resolve().parents[1] / 'bm-catalogue.tsv'
SCAN = '34b15121d3d6dd2a7c03c85ede849ef1f057c3569392ab77123f0f866d9c2a8e'
URL = 'https://etana.org/sites/default/files/coretexts/20240.pdf#page='
BOOK = 'M. Sigrist, H. H. Figulla & C. B. F. Walker, Catalogue of the Babylonian Tablets in the British Museum II (1996)'


def catalogue(scan):
    """Use OCR to check entry locators only. Each label requires reading the scan."""
    with scan.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != SCAN:
            raise ValueError('Different CBT II scan')
    text = subprocess.check_output(['pdftotext', '-layout', str(scan), '-'], encoding='utf-8')
    return {
        (page, number, bm)
        for page, body in enumerate(text.split('\f'), 1)
        for number, bm in re.findall(r'^ *(\d{1,4}[ab]?)\s+([12]\d{4})(?!\w)', body, re.MULTILINE)
    }


def multipart(db, row):
    """Reconstruct a split mention, including repeated text on different faces."""
    code = row['code']
    hits = db.execute(
        """SELECT o.id,t.id,d.witness FROM occurrence o JOIN lex.target t ON t.id=o.target
           JOIN lex.document d ON d.source=o.source
           WHERE o.source=:source AND t.owner=:owner AND o.category=:category
             AND o.line IS NULL AND o.marked=:marked AND o.layer!='canonical'""",
        row,
    ).fetchall()
    if len(hits) != 1:
        raise ValueError(f'{code}: expected one split mention')
    oid, target, witness = hits[0]
    pieces = db.execute(
        'SELECT line,token,start,end,spelling FROM lex.piece WHERE target=? ORDER BY position', (target,)
    )
    actual = [list(p) for p in pieces]
    lines = witness.splitlines()
    hashes = {str(i): digest(lines[i - 1]) for i, *_ in actual}
    refs = db.execute(
        """SELECT DISTINCT w.ref,w.line_no,w.position FROM reading r
            JOIN lex.analysis a ON r.analysis=a.id JOIN lex.word w ON w.id=a.word
            WHERE r.occurrence=? ORDER BY w.line_no,w.position""",
        (oid,),
    )
    if (
        actual != json.loads(row['pieces'])
        or hashes != json.loads(row['line_sha256'])
        or [r[0] for r in refs] != row['refs'].split()
        or not set(row['selected_lines'].split()) <= hashes.keys()
        or bool(row['selected_lines']) != bool(row['reader_label'])
        or (row['comparison'] == 'omitted') != (not row['reader_label'])
    ):
        raise ValueError(f'{code}: changed split evidence or comparison')
    return oid


def verify(db, table=TABLE, scan=None):
    entries = catalogue(scan) if scan else None
    seen = set()
    counts = Counter()
    with table.open(encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            code = row['code']
            bm = row['museum'].removeprefix('BM 0')
            locator = re.fullmatch(
                re.escape(BOOK) + r', p\. (\d+), BM ' + re.escape(bm) + r', no\. (\d+[ab]?)',
                row['citation'],
            )
            if not (locator and row['scope'] == 'document' and code == f'cbt2:{bm}.{row["owner"]}'):
                raise ValueError(f'{code}: invalid catalogue address')
            page = int(locator[1]) + 16
            if row['url'] != URL + str(page) or (
                entries is not None and (page, locator[2], bm) not in entries
            ):
                raise ValueError(f'{code}: wrong scan locator')
            split = 'pieces' in row
            oid = multipart(db, row) if split else occurrence(db, row)
            witness = db.execute(
                """SELECT d.witness FROM occurrence o JOIN lex.document d ON o.source=d.source
                   WHERE o.id=:oid AND d.original=:original AND json_extract(d.catalogue,'$.museum_no')=:museum
                     AND o.method=:method AND o.status=:status AND o.marked=:marked
                     AND EXISTS (SELECT 1 FROM accounting a WHERE a.source=o.source
                                 AND a.owner=:owner AND a.role=:role AND a.layer!='canonical')""",
                dict(row, oid=oid, marked=row.get('marked', 0)),
            ).fetchone()
            if not witness or (
                not split and digest(witness[0].splitlines()[int(row['line']) - 1]) != row['line_sha256']
            ):
                raise ValueError(f'{code}: changed evidence, role or analysis')
            actual = db.execute(
                'SELECT occurrence,reader_label FROM bibliography WHERE code=?', (code,)
            ).fetchall()
            label = row['reader_label'].strip()
            if actual != ([(oid, label)] if label else []):
                raise ValueError(f'{code}: catalogue link differs')
            if code in seen or not (row['refs'] and (label or split) and row['note'].strip()):
                raise ValueError(f'{code}: duplicate or incomplete comparison')
            seen.add(code)
            counts[row['category'], row['status'], row['method'] if label else 'omitted'] += 1
    if not seen:
        raise ValueError('Empty CBT II comparison')
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--table', type=Path, help='check only this table')
    parser.add_argument('--scan', type=Path, help='CBT II PDF from ETANA, requires Poppler pdftotext')
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('ATTACH ? AS lex', (args.lexical.resolve().as_uri() + '?mode=ro',))
        results = {}
        for path in [args.table] if args.table else [TABLE, TABLE.with_name('bm-multipart.tsv')]:
            totals = verify(db, path, args.scan)
            results[path.name] = {'/'.join(k): n for k, n in sorted(totals.items())}
        print(json.dumps(results, sort_keys=True))
