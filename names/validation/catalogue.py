"""Reproduce the sparse BDTNS source links from CDLI and Sumerian Networks.

The complete downloaded catalogues remain outside the distribution. Save
only references that add to or differ from those in the ePSD2 snapshot.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from lexical.build import read_only

TABLE = Path(__file__).resolve().parents[1] / 'bdtns.tsv'
CDLI = 'f943fed62bacfe42f3a2875a604894fac651a27af838de188da51331d6ed364d'
SUMNET = 'c02f7e0ecc01582cfd571edef566f17459825f8467f906e8599e46fbbd3daf7d'


def records(path, digest, delimiter):
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rb') as binary:
        if hashlib.file_digest(binary, 'sha256').hexdigest() != digest:
            raise ValueError(f'Unexpected catalogue snapshot: {path}')
    with opener(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        yield from enumerate(csv.DictReader(stream, delimiter=delimiter), 2)


def extract(db, cdli, sumnet):
    original = dict(db.execute("SELECT source,json_extract(catalogue,'$.bdtns_id') FROM document"))
    extra = defaultdict(list)
    for i, r in records(cdli, CDLI, ','):
        sid = 'P' + r['artifact_id'].zfill(6)
        if sid not in original or r['retired'] != '0':
            continue
        keys = r['external_resources'].split('; ')
        values = r['external_resources_key'].split('; ')
        for k, raw in zip(keys, values, strict=True):
            if k != 'BDTNS':
                continue
            match = re.fullmatch(r'([0-9]{1,6})( dup\?)?', raw.strip())
            if not match:
                raise ValueError(f'Unrecognized BDTNS reference on {sid}: {raw}')
            extra[sid].append(('cdli', match[1].zfill(6), raw, i))
    for i, r in records(sumnet, SUMNET, '\t'):
        sid = r['CDLI_no']
        if sid in original:
            raw = r['BDTNS_no']
            if not re.fullmatch('[0-9]{6}', raw):
                raise ValueError(f'Unrecognized catalogue reference: {raw}')
            extra[sid].append(('sumnet', raw, raw, i))
    result = io.StringIO()
    out = csv.writer(result, delimiter='\t', lineterminator='\n')
    out.writerow(['source', 'authority', 'number', 'raw', 'row'])
    counts = Counter()
    for sid, base in sorted(original.items()):
        numbers = {item[1] for item in extra[sid]}
        if base:
            numbers.add(base)
        counts['sources'] += bool(numbers)
        counts['additional_sources'] += bool(numbers) and not base
        counts['multiple_numbers'] += len(numbers) > 1
        if numbers - {base}:
            for item in extra[sid]:
                out.writerow([sid, *item])
                counts[item[0]] += 1
    return result.getvalue(), counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--cdli', type=Path, required=True)
    parser.add_argument('--sumnet', type=Path, required=True)
    parser.add_argument('--generate', action='store_true', help='write the new TSV to standard output')
    args = parser.parse_args()
    with closing(read_only(args.lexical)) as db:
        data, summary = extract(db, args.cdli, args.sumnet)
    if args.generate:
        sys.stdout.write(data)
    elif data != TABLE.read_text(encoding='utf-8'):
        raise ValueError('BDTNS table differs')
    else:
        print(json.dumps(summary, sort_keys=True))
