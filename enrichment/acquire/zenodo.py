"""Versioned open corrections and study data by Andrew Pottorf.

Record DOI and edition-specific row locations. A concept DOI identifies a series
of versions and must not be used in place of a version's exact text.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re

from .deposits import fetch
from ..common import ROOT, compact, read, write

# Deposits discovered by the public DataCite queries in deposits.py.
COLLATIONS = ('21459229', '23112104', '23675084', '24613401')
STUDIES = ('24505308', '24662720')
SCREEN = ('24763410', '24702380', '23160062', '18386403', '18281279', '18166221', '18064759')


def get_metadata(cache, zid, download=False):
    from lxml import html
    name = 'zen'+zid
    url = 'https://zenodo.org/records/'+zid
    b = fetch(cache,name,url,delay=11) if download else gzip.decompress((cache/(name+'.gz')).read_bytes())
    doc = html.fromstring(b)
    value = doc.xpath('//*[@data-record]/@data-record')[0]
    record = json.loads(value)
    if record['id'] != zid or record['pids']['doi']['identifier'] != '10.5281/zenodo.'+zid:
        raise ValueError(f'Unexpected Zenodo version at {url}')
    licenses = record['metadata']['rights']
    expected = 'cc-by-nc-4.0' if zid == '17896021' else 'cc-by-4.0'
    if not record['is_published'] or record['access']['files'] != 'public' or licenses[0]['id'] != expected:
        raise ValueError(f'Recheck access and licence for {url}')
    return record


def manifest_entry(record):
    meta = record['metadata']
    result = dict(doi=record['pids']['doi']['identifier'], concept_doi=record['parent']['pids']['doi']['identifier'],
                  title=meta['title'], date=meta['publication_date'], authors=[
                      x['person_or_org']['name'] for x in meta['creators']],
                  rights=meta['rights'][0]['id'], url='https://zenodo.org/records/'+record['id'])
    return result


def file_entry(record, ext):
    files = [x for x in record['files']['entries'].values() if x['ext']==ext]
    if len(files) != 1:
        raise ValueError(f'Expected one {ext} file at {record["id"]}')
    return files[0]


def file_bytes(cache, record, download=False, ext='csv'):
    file = file_entry(record, ext)
    zid = record['id']
    url = file['links']['content']
    if not url.startswith('https://zenodo.org/api/records/'+zid+'/files/'):
        raise ValueError(f'Unexpected file URL at {zid}')
    key = 'zen'+zid+'.'+ext
    data = fetch(cache, key, url, delay=11, limit=3_000_000) if download else gzip.decompress(
        (cache/(key+'.gz')).read_bytes())
    if len(data) != file['size'] or 'md5:'+hashlib.md5(data, usedforsecurity=False).hexdigest()!=file['checksum']:
        raise ValueError(f'Zenodo checksum disagrees for {file["key"]}')
    return data


def harvest(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for zid in COLLATIONS + STUDIES + SCREEN:
        record = get_metadata(cache, zid, True)
        file_bytes(cache, record, True)
        print(zid, record['metadata']['title'], flush=True)


def files(cache, zid):
    record = get_metadata(cache, zid)
    meta = manifest_entry(record)
    file = file_entry(record,'csv')
    data = file_bytes(cache, record)
    meta.update(file=file['key'], file_url=file['links']['content'],
                sha256=hashlib.sha256(data).hexdigest(), repository_checksum=file['checksum'])
    enc = 'mac_roman' if zid=='18166221' else 'utf-8-sig'
    reader = csv.DictReader(io.StringIO(data.decode(enc), newline=''))
    return meta, reader


def table_entries(cache, ids, zid):
    meta, table = files(cache, zid)
    count = matched = 0
    hits = defaultdict(list)
    for row_number, row in enumerate(table,2):
        count += 1
        raw = row.get('CDLI') or row.get('CDLI (Donation)') or ''
        pid = raw.strip()
        if pid not in ids:
            continue
        matched += 1
        location = row.get('Line') or row.get('Line(s)') or row.get('Line(s) (Donation)')
        if zid in COLLATIONS:
            kind = (row.get('Correction Type') or 'correction').strip()
        else:
            kind = 'study_data'
        hits[pid].append(compact(dict(row=row_number, line=location, kind=kind,
            designation=row.get('Text') or row.get('Text (Donation)'),
            bdtns=row.get('BDTNS') or row.get('BDTNS (Donation)'), version=row.get('Version'),
            reading=row.get('Transliteration'), comment=row.get('Comment(s)') if zid in COLLATIONS else None,
            provenience=row.get('Provenience'))))
    meta.update(rows=count, matches=matched, objects=len(hits))
    return meta, hits


def build(cache, output):
    ids = {x['source_id']:{i['value'] for i in x['identifiers'] if i['scheme']=='bdtns' and
            i.get('status')!='candidate'} for x in read(output/'cdli.jsonl.gz')}
    meta_by_key = {}
    objects = defaultdict(list)
    for zid in COLLATIONS + STUDIES + SCREEN:
        meta, matches = table_entries(cache, ids, zid)
        meta_by_key[zid] = meta
        for pid, rows in matches.items():
            issues = []
            paired = set(x['bdtns'].strip() for x in rows if x.get('bdtns'))
            status = 'asserted'
            if paired and ids[pid]:
                if paired == ids[pid]:
                    status = 'confirmed'
                else:
                    status = 'candidate'
                    issues.append(dict(kind='study_bdtns_conflict', study=sorted(paired), cdli=sorted(ids[pid])))
            sites = set(x['provenience'] for x in rows if x.get('provenience'))
            for site in sorted(sites - {'Ĝirsu', 'Girsu'}):
                issues.append(dict(kind='study_provenience_review', value=site))
            work = 'doi:'+meta['doi']
            pubs = [compact(dict(key=work, doi=meta['doi'], title=meta['title'], year=meta['date'][:4],
                     authors=meta['authors'], url=meta['url'], type=r['kind'], designation=r.get('designation'),
                     reference=r.get('line'), csv_row=r['row'])) for r in rows]
            bundle = dict(source='zenodo', source_id=pid, url=meta['url'], status=status,
                          basis='Explicit P identifier in the CDLI column'+(' with matching BDTNS' if status=='confirmed' else ''),
                          publications=pubs, issues=issues,
                          resources=[dict(kind='collation_data' if zid in COLLATIONS else 'study_data',
                            url=meta['file_url'], credit='Andrew Pottorf', format='CSV', rights='CC BY 4.0')],
                          details=dict(deposit=zid, concept_doi=meta['concept_doi'],
                                       version_role='earlier' if zid in COLLATIONS[:-1] else 'selected',
                                       rows=rows))
            objects[pid].append(compact(bundle))
    write(output/'zenodo.jsonl.gz', (row for key in sorted(objects) for row in objects[key]))
    (output/'zenodo.json').write_text(json.dumps(meta_by_key, ensure_ascii=False, indent=2, sort_keys=True)+'\n')
    print(len(objects), 'records with line-level research data')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    args = parser.parse_args()
    if args.fetch:
        harvest(args.cache)
    build(args.cache, args.output)
