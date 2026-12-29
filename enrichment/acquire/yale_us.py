"""Reproduce checked American museum and archive locators. See yale.md."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import re

from ..common import ROOT, compact, read, write

WALTERS = 'https://art.thewalters.org/object/48.1806/'
SOUVAY = 'https://libguides.depaul.edu/ld.php?content_id=10136091'
EAMES = 'c8b16940-c5f2-012f-769c-58d385a7bc34'
# CC0, NYPL-publicdomain/data-and-utilities, 2015-12-30 snapshot. The
# template strings reproduce the exact two URL fields for these 11 rows.
NYPL_ITEM = 'http://digitalcollections.nypl.org/items/'
NYPL_PHOTO = 'http://images.nypl.org/index.php?id={}&t=g'
NYPL = {
    # First Image id -> UUID, Database ID, Title, Citation/References Note, Extent
    'p122730': ('178a15c0-c5f3-012f-cfaf-58d385a7bc34', '4034838', 'J-8', 'Oppenheim J08', ''),
    'p122731': ('17ecb770-c5f3-012f-a1e7-58d385a7bc34', '4034845', 'J-10',
                'Eames J10 and unpublished01 ?', 'tablet, 087x051x022'),
    'p122743': ('1c18ab30-c5f3-012f-376e-58d385a7bc34', '4034915', 'KK-24', 'Oppenheim KK24', ''),
    'p122755': ('506db980-c5f3-012f-2be7-58d385a7bc34', '4035827', 'M-4 (oversized)', '', ''),
    'p122756': ('50ba8cb0-c5f3-012f-5fb1-58d385a7bc34', '4035833', 'M-5 (oversized)', '', ''),
    'p122757': ('519443c0-c5f3-012f-0340-58d385a7bc34', '4035849', 'M-7 (oversized)', '', ''),
    'p122775': ('531d5ce0-c5f3-012f-2dfd-58d385a7bc34', '4035875', 'N-29 (oversized)',
                'Oppenheim N29', ''),
    'p122803': ('36452600-c5f3-012f-bccd-58d385a7bc34', '4035368', 'P-6', 'Oppenheim P06', ''),
    'p122804': ('369bd2e0-c5f3-012f-2901-58d385a7bc34', '4035376',
                'P-7 (tablet missing, case present)', 'Oppenheim P07', ''),
    'p122924': ('35e26560-c5f3-012f-9953-58d385a7bc34', '4035360',
                'P-5 ([tablet missing?], case damaged)', 'Oppenheim P05', ''),
    'p122928': ('4efdd9f0-c5f3-012f-0df7-58d385a7bc34', '4035804', 'J-9 (oversized)', '', ''),
}


def verify_nypl(rows):
    """Recheck the original digital collection record, including case and URL."""
    seen = set()
    members = 0
    for r in rows:
        if r['Collection UUID'] != EAMES:
            continue
        members += 1
        key = r['First Image'].partition('?id=')[2].partition('&')[0]
        if key not in NYPL:
            continue
        uuid, dbid, title, note, extent = NYPL[key]
        if (key in seen or r['UUID'] != uuid or r['Database ID'] != dbid or r['Title'] != title
                or r['First Image'] != NYPL_PHOTO.format(key) or r['Number of Captures'] != '1'
                or r['Digital Collections URL'] != NYPL_ITEM + uuid
                or r.get('Physical Description Extent', '') != extent
                or r.get('Note', '') != ('Citation/References Note: ' + note if note else '')):
            raise ValueError(f'Check NYPL item {key}')
        seen.add(key)
    if seen != set(NYPL) or members != 435:
        raise ValueError('Check the 2015 NYPL public domain snapshot')


def nypl(row, key):
    uuid, dbid, title, note, extent = NYPL[key]
    accession = row['object'].get('accession_no', '')
    m = re.fullmatch(r'([A-Z]+)-(\d+)', title.split(' ')[0])
    if (not m or accession.partition(' & ')[0] != f'Eames {m[1]}{int(m[2]):02}'
            or row['source_id'] != key.upper()):
        raise ValueError(f'Check Eames number and capture at {key}')
    url = NYPL_ITEM + uuid
    issues = []
    if key in {'p122804', 'p122924'}:
        issues.append(dict(
            kind='case_preservation',
            detail=f'NYPL’s 2015 snapshot reports “{title}”. CDLI describes a tablet and envelope.',
        ))
    if key == 'p122731':
        issues.append(dict(kind='inventory_qualification',
                           detail='NYPL and CDLI both question a second reference alongside J-10.'))
    return compact(dict(
        source_id=row['source_id'], source='nypl', status='confirmed', url=url,
        basis='NYPL First Image P number and the Eames mark in the title both agree with CDLI',
        object=dict(collection='Wilberforce Eames Babylonian collection, New York Public Library',
                    accession_no=title.split(' ')[0]),
        identifiers=[dict(scheme='nypl', value=uuid, url=url), dict(scheme='nypl_image', value=key)],
        details=compact(dict(
            database_id=dbid, collection_uuid=EAMES, snapshot='2015-12-30', item_title=title,
            citation_note=note, extent_as_printed=extent, capture_count=1,
        )),
        resources=[dict(
            kind='photo', status='asserted', url=NYPL_PHOTO.format(key),
            credit='From The New York Public Library',
            rights='NYPL public domain release, no known US copyright restrictions',
        )],
        issues=issues,
    ))


def walters(row):
    p = row['source_id']
    if p != 'P118420' or row['object']['museum_no'] != 'WAM 48.1806':
        raise ValueError(f'Check Walters accession and inscription link on {WALTERS}')
    return dict(
        source_id=p, source='walters', url=WALTERS, status='confirmed',
        basis='Museum acquisition number and explicit CDLI P number under Inscription',
        identifiers=[dict(scheme='walters', value='48.1806', url=WALTERS)],
        object=dict(
            collection='The Walters Art Museum', accession_no='48.1806',
            artifact_type='Tablet with Seal Impression', material='baked clay',
            period='2100-2050 BCE (Ur III)', provenience='Iraq, Tell Telloh (Ngirsu)',
            dimensions=dict(height='4.5', width='4', depth='2.5', unit='cm'),
            acquisition='Museum purchase, 1941',
        ),
        details=dict(
            origin='Iraq, Tell Telloh (Ngirsu)', discovery='Iraq (Lagash)',
            seal='Cylinder seal of the reign of Shulgi, three inscription lines visible',
            ownership=[
                dict(name='Henry Walters', place='Baltimore'),
                dict(name='Sadie Jones', place='New York', year=1931, mode='inheritance'),
                dict(name='Joseph Brummer', place='Paris and New York', year=1941, mode='purchase'),
                dict(name='Walters Art Museum', year=1941, mode='purchase'),
            ],
            conservation=dict(date='1974-01-29', treatment='stabilized'),
            linked_cdli='https://cdli.ucla.edu/P118420',
        ),
        resources=[dict(
            kind='photo', url='https://art.thewalters.org/images/art/PL9_48.1806_Fnt_SL.jpg',
            rights='https://creativecommons.org/publicdomain/zero/1.0/',
            credit='The Walters Art Museum, Museum purchase, 1941, 48.1806',
        )],
    )


def souvay(row):
    """The guide gives numbered container ranges. No images are linked by the guide."""
    m = re.fullmatch(r'Souvay (\d+)', row['object']['museum_no'])
    if not m or not 1 <= int(m[1]) <= 95:
        raise ValueError(f"Check DePaul range for {row['source_id']}")
    n = int(m[1])
    inventory = '001.018' if n <= 50 else '001.019'
    container = '004.001' if 2 <= n <= 62 else '005.001'
    url = SOUVAY + '#page=6'
    return dict(
        source_id=row['source_id'], source='depaul', url=url, status='asserted', scope='inventory_range',
        basis='Souvay number in the DePaul collection falls in the listed inventory and tablet ranges',
        details=dict(
            tablet_number=n, tablet_box_folder=container, inventory_box_folder=inventory,
            photograph_box_folder='002.001', film_negative_box_folder='003.001',
            inventory_url=SOUVAY + '#page=5', collection_accession='2014.035',
            history_url=SOUVAY + '#page=3', transfer='Kenrick-Glennon Seminary to DePaul, 2014',
        ),
        publications=[dict(
            key='depaul:souvay-2014', title='Finding Aid for Charles L. Souvay Cuneiform Tablets Collection',
            authors='Mike Bencur', year='2014', type='finding_aid', url=url,
            reference=f'pp. 5–6, folders {inventory} and {container}',
        )],
    )


def extract(cdli):
    seen = set()
    for row in read(cdli):
        ids = row.get('object', {}).get('collection_ids', [])
        key = row['source_id'].lower()
        if 603 in ids and key in NYPL:
            seen.add(key)
            yield nypl(row, key)
        if 1127 in ids:
            yield walters(row)
        if 334 in ids:
            yield souvay(row)
    if seen != set(NYPL):
        raise ValueError('Missing NYPL records')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_us.jsonl.gz')
    parser.add_argument('--nypl', type=Path, help='Optionally check the public pd_items_2.csv release')
    args = parser.parse_args()
    if args.nypl:
        csv.field_size_limit(3000000)
        with args.nypl.open(encoding='utf-8-sig', newline='') as f:
            verify_nypl(csv.DictReader(f))
    print(write(args.output, extract(args.cdli)), 'American institutional locators')
