"""Recompute the seal-number link table from an unmodified CDLI catalogue."""

import argparse
import csv
import gzip
import hashlib
import io
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from names.seal_links import CATALOGUE, CURRENT, TABLE


def extract(db, path, current):
    open_input = gzip.open if path.suffix == '.gz' else open
    with open_input(path, 'rb') as binary:
        if hashlib.file_digest(binary, 'sha256').hexdigest() != CATALOGUE:
            raise ValueError('Different CDLI catalogue')
    with current.open('rb') as binary:
        if hashlib.file_digest(binary, 'sha256').hexdigest() != CURRENT:
            raise ValueError('Different CDLI comparison catalogue')
    with current.open('rt', encoding='utf-8-sig', newline='') as stream:
        modern = {
            'P' + row['artifact_id'].zfill(6): row
            for row in csv.DictReader(stream)
            if row['retired'] == '0' and not row['redirect_artifact_id']
        }
    sources = {s for (s,) in db.execute('SELECT source FROM document')}
    targets = {
        s
        for (s,) in db.execute(
            "SELECT source FROM document WHERE witness LIKE '&P______ = CDLI Seals % (composite)%' AND oracc IS NULL"
        )
    }
    seals = defaultdict(set)
    impressions = defaultdict(set)
    with open_input(path, 'rt', encoding='utf-8', newline='') as stream:
        for row in csv.DictReader(stream):
            sid = 'P' + row['id_text'].zfill(6)
            seal = row['seal_id']
            if (
                sid not in sources
                or sid not in modern
                or not re.fullmatch(r'S[0-9]{6}', seal)
                or seal == 'S999999'
            ):
                continue
            if (
                row['primary_publication'] == 'CDLI Seals ' + seal[1:] + ' (composite)'
                and sid in targets
                and modern[sid]['seal_no'] == seal
            ):
                seals[seal].add(sid)
            elif (
                not row['primary_publication'].startswith('CDLI Seals ') and modern[sid]['seals'] == seal
            ):
                impressions[seal].add(sid)
    out = io.StringIO()
    writer = csv.writer(out, delimiter='\t', lineterminator='\n')
    writer.writerow(['seal', 'composite', 'impression'])
    for seal, ids in sorted(seals.items()):
        if len(ids) == 1:
            for p in sorted(impressions[seal]):
                writer.writerow([seal, next(iter(ids)), p])
    return out.getvalue()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalogue', type=Path)
    parser.add_argument('current', type=Path)
    parser.add_argument('lexical', type=Path)
    parser.add_argument('--generate', action='store_true')
    args = parser.parse_args()
    with closing(sqlite3.connect(args.lexical.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        data = extract(db, args.catalogue, args.current)
    if args.generate:
        print(data, end='')
    elif data != TABLE.read_text(encoding='utf-8'):
        raise ValueError('CDLI seal link table differs')
    else:
        print(len(data.splitlines()) - 1, 'links verified')
