"""Buchanan's Yale seal catalogue. Keep a seal, its impressions and their carriers distinct."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
from typing import NamedTuple

from ..common import ROOT, compact, normalize, read, write

BOOK = 'https://babylonian-collection.yale.edu/sites/default/files/files/Buchanan1981.pdf'
KEY = 'cdli:1645589'
RIGHTS = '© 1981 Yale University. All rights reserved.'


class Entry(NamedTuple):
    inventory: str
    page: int
    figure_scan: int | None = None
    figure: str | None = None
    view: str | None = None
    inscription_page: int | None = None
    date: str | None = None
    impression_height_mm: str | None = None
    place: str | None = None
    drawing: str | None = None


# Printed pages and figure scan numbers were checked separately. Letter x
# belongs to the reference, not to the arithmetic value of the item number.
ENTRIES = {
    '512': Entry('NCBT 2248', 198, 219, '512a–c', 'reverse, left and right edges',
                 446, 'Shulgi 47 or Amar-Sin 3', '25'),
    '513': Entry('Newell 93', 198, inscription_page=446),
    '524': Entry('Newell 104', 205, 224, '524', 'modern impression', 446),
    '525x': Entry('NBC 18', 205, date='Amar-Sin 6', impression_height_mm='23 extant', place='Tello'),
    '538': Entry('YBC 9685', 209, 228, '538', 'seal impression', 447),
    '541': Entry('NCBT 2251', 210, 231, '541', 'part of reverse', 447, 'Shulgi 47 or Amar-Sin 3',
                 '22 extant'),
    '541x': Entry('NBC 23', 210, date='Shulgi 47'),
    '563': Entry('NBC 28', 217, 236, '563a–b', 'obverse and bottom edge', 448, 'Shulgi 47',
                 '20 (about 26 including cap marks)', 'Tello'),
    '570': Entry('NBC 2', 217, 236, '570', 'left edge', 448, 'Shulgi 49', 'about 26', 'Tello'),
    '570x': Entry('NBC 29', 217, date='Shulgi 41'),
    '571x': Entry('NBC 19 / NBC 22', 217, date='Shulgi 47', impression_height_mm='25'),
    '590': Entry('NCBT 2250', 222, 243, '590', 'reverse', 449, impression_height_mm='27½'),
    '591': Entry('NBC 6', 225, 244, '591a–b', 'bottom edge and reverse', 449, 'Shulgi 47', '24',
                 'Tello', '591c'),
    '592': Entry('NCBT 2252', 225, 244, '592', 'left edge', 449, 'Shulgi 47', '19'),
    '608': Entry('NBC 8', 230, 251, '608a–b', 'reverse and right edge', 450, 'Shulgi 47', '27',
                 'Tello'),
    '617': Entry('NBC 26', 233, 252, '617a–b', 'obverse and bottom edge', 450, 'probably Shulgi 48',
                 '28', 'Tello'),
    '617x': Entry('NBC 14', 233, date='Amar-Sin 1'),
    '617xx': Entry('NCBT 2234', 233, date='Amar-Sin 3 (?)'),
    '621': Entry('NBC 5592', 234, 255, '621', 'reverse', 450, 'Shu-Sin 2', 'about 23', 'Jokha'),
    '639': Entry('NCBT 2249', 241, 260, '639', 'top edge', 451, 'Amar-Sin 1',
                 '19 (about 25 including cap marks)'),
    '656': Entry('NBC 27', 253, 272, '656a–d', 'reverse, right, top and bottom edges', 453,
                 'Amar-Sin 3', '24', 'Tello', '656e'),
    '658': Entry('NCBT 2253', 254, 275, '658a–b', 'obverse and left edge', 453, 'Shulgi 47',
                 'about 23'),
    '672': Entry('NCBT 2263', 258, 279, '672', 'left edge', 454, 'Shulgi 47 or Amar-Sin 3', 'about 25'),
    '673': Entry('YBC 13463', 258, 279, '673', 'case fragment', 454,
                 'Shulgi 26 or 45 or Ibbi-Sin 3 (last favoured)',
                 'A 15 extant, B 23 extant, C 13 extant', 'Tello'),
    '691xx': Entry('NBC 10', 265, date='Shulgi 44', impression_height_mm='15 extant', place='Tello'),
}
# The physical seal measurements are height × diameter (see p. 3). The
# impression heights above cannot be used as tablet or seal dimensions.
SEALS = {
    '513': dict(material='brownish limestone', dimensions='43 × 26 mm', preservation='unperforated'),
    '524': dict(material='dark green serpentine', dimensions='24 × 11 mm'),
    '538': dict(material='green nephrite', dimensions='26 × 15/14 mm (concave)', preservation='cracked'),
}
# Page 258 explicitly reports impression B on the two Istanbul carriers.
OTHER_CARRIERS = {'Ist L 06637': ('ITT 3', '6637', 'II'), 'Ist L 09921': ('ITT 5', '9921', 'I')}


def scan(n):
    return f'{BOOK}#page={n}'


def links(entry, *, illustrate=True):
    resources = []
    if illustrate and entry.figure:
        resources.append(dict(kind='photo', url=scan(entry.figure_scan), locator='fig. ' + entry.figure,
                              face=entry.view, rights=RIGHTS,
                              credit='David Richards and staff, Yale Audio Visual Center'))
        if entry.drawing:
            resources.append(dict(kind='drawing', url=scan(entry.figure_scan), rights=RIGHTS,
                                  locator='fig. ' + entry.drawing, credit='Dale Osterle'))
    if entry.inscription_page:
        resources.append(dict(kind='annotated_edition', url=scan(entry.inscription_page + 18),
                              locator=f'Seal inscriptions, p. {entry.inscription_page}',
                              credit='William W. Hallo', rights=RIGHTS))
    return resources


def record(row, number, carrier, *, part=None):
    p = row['source_id']
    entry = ENTRIES[number]
    obj = row.get('object', {})
    composite = not obj.get('museum_no')
    separate = carrier in OTHER_CARRIERS
    status = 'confirmed'
    issues = []
    physical = {}
    details = compact(dict(entry=number, part=part, printed_page=entry.page,
                           inscription_page=entry.inscription_page))
    if composite:
        basis = 'CDLI seal reference and an explicit impression link to the published carrier'
        details.update(role='composite seal', published_carrier=carrier)
        if part == 'A':
            status = 'candidate'
            basis = 'Seal link on YBC 13463 and the name in 673 A, with no CDLI citation to this entry'
            issues.append(dict(kind='seal_part_uncertain',
                               detail='Several seals occur on YBC 13463. The reading in 673 A is damaged.'))
    elif separate:
        vol, item, plate = OTHER_CARRIERS[carrier]
        basis = 'Buchanan reports seal B on the ITT item also cited by CDLI'
        details.update(role='additional carrier', cited_as=f'{vol}, pl. {plate}, {item}',
                       illustrated_carrier=entry.inventory)
    elif number in SEALS:
        basis = 'Physical seal number and exact ENES reference in CDLI'
        physical.update(SEALS[number], museum_no=carrier, artifact_type='cylinder seal')
        details['role'] = 'physical seal'
        if number == '513':
            details['illustrated'] = False
    else:
        basis = 'Exact inventory in the Yale seal catalogue and CDLI'
        physical.update(museum_no=carrier, provenience=entry.place)
        details.update(role='impression on carrier', source_date=entry.date,
                       impression_height_mm=entry.impression_height_mm)
        if entry.place == 'Jokha':
            issues.append(dict(kind='provenience_difference',
                               detail='Buchanan p. 234 places NBC 5592 at Jokha. CDLI gives Girsu.'))
        if number in {'512', '541', '563', '608', '639', '656', '672'}:
            details['carrier_note'] = 'Case reported unopened'
        if number == '673':
            details['carrier_note'] = 'A, B and C on a case fragment. No impression reported on tablet.'
    url = scan(entry.page + 20)
    reference = number + (f' {part}' if part else '')
    pub = dict(key=KEY, designation='ENES', title='Early Near Eastern Seals in the Yale Babylonian Collection',
               authors='Briggs Buchanan', year='1981', type='seal_catalogue',
               reference=f'{reference}, p. {entry.page}', url=url)
    return compact(dict(
        source_id=p, source='yale_seals', status=status, basis=basis, url=url, issues=issues,
        object=compact(physical), details=compact(details), publications=[pub],
        resources=links(entry, illustrate=not separate and part is None),
    ))


def extract(cdli):
    # Suffixes distinguish variants (e.g. 617, 617x and 617xx).
    inventory = {normalize(label.replace('Newell', 'NCBS')): (number, label)
                 for number, entry in ENTRIES.items() for label in entry.inventory.split(' / ')}
    inventory.update({normalize(k): ('673', k) for k in OTHER_CARRIERS})
    carriers = {}
    seals = []
    rows = []
    for row in read(cdli):
        refs = row.get('publications', ())
        numbers = {m[1] for ref in refs if ref.get('key') == KEY
                   if (m := re.fullmatch(r'0*(\d+x*)(?: \(seal\))?', ref.get('reference', '')))}
        mark = row.get('object', {}).get('museum_no')
        if not mark and (numbers or row['source_id'] == 'P457505'):
            seals.append((row, numbers))
        elif mark and normalize(mark) in inventory:
            number, carrier = inventory[normalize(mark)]
            if numbers and numbers != {number}:
                raise ValueError(f'Check differing seal numbers for {mark}')
            if carrier in OTHER_CARRIERS:
                vol, item, _ = OTHER_CARRIERS[carrier]
                if not any(r.get('designation') == vol and r.get('reference') == item for r in refs):
                    raise ValueError(f'Check ITT references at {mark}')
            if number in SEALS and not numbers:
                raise ValueError(f'Missing direct seal reference for {mark}')
            if carrier in carriers:
                raise ValueError(f'Duplicate carrier {carrier}')
            carriers[carrier] = row['source_id']
            rows.append(record(row, number, carrier, part='B' if carrier in OTHER_CARRIERS else None))
        elif numbers:
            raise ValueError(f'Unreviewed ENES item {mark}')
    if len(carriers) != len(inventory):
        raise ValueError('Missing Yale seal carrier or physical object')
    for row, numbers in seals:
        if row['source_id'] == 'P457505':
            number, part = '673', 'A'
        else:
            number, = numbers
            part = 'B' if number == '673' else None
        carrier = ENTRIES[number].inventory
        linked = {r['target'] for r in row.get('relations', ()) if r['kind'] == 'impressed_on'}
        required = list(OTHER_CARRIERS) if part == 'B' else [carrier]
        if not all(carriers[m] in linked for m in required):
            raise ValueError(f'Check seal-to-carrier link at {row["source_id"]}')
        result = record(row, number, carrier, part=part)
        result['details']['cross_checked_carriers'] = [carriers[m] for m in required]
        rows.append(result)
    return sorted(rows, key=lambda row: row['source_id'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_seals.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli)), 'Yale seal catalogue references')
