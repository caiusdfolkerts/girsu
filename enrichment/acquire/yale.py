"""Verify Yale Peabody IIIF records against checked photograph captions."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re
from typing import NamedTuple
from uuid import UUID

from ..common import ROOT, compact, normalize, read, write
from .yale_fetch import MANIFESTS, Metadata
from .yale_inventory import READINGS
from .yale_publications import JOHNS, NABU, YOS

CC0 = 'https://creativecommons.org/publicdomain/zero/1.0/'
MUSEUM = 'Yale Peabody Museum'
HOMEPAGE = 'https://collections.peabody.yale.edu/search/Record/'
OBJECTS = 'https://lux.collections.yale.edu/data/object/'
CANVAS = 'https://manifests.collections.yale.edu/canvas/ypm/'
IMAGES = 'https://images.collections.yale.edu/iiif/2/ypm:'
COLLECTIONS = {'YBC': 6, 'EAH': 6, 'MLC': 351, 'NBC': 516, 'NCBT': 1189, 'RBC': 905}
# Use exact numbers for the exceptional cases. All ordinary matches must
# resolve uniquely by the collection and the historical number on a photo.
SPECIAL = {
    '001055': ('P295828',),
    '001066': ('P295838',),
    '001167': ('P295936',),
    '001168': ('P295935',),
    '001313': ('P128384',),
    '001317': ('P128383',),
    '002742': ('P512826',),
    '002811': ('P115793', 'P115794'),
    '013014': ('P286566',),
    '013839': ('P127598', 'P289489'),
    '016230': ('P142081',),
    '016231': ('P142081',),
    '026943': ('P210130',),
    '033550': ('P114445', 'P507371'),
    '033552': ('P114443', 'P507373'),
}


class Reading(NamedTuple):
    manifest: str
    bc: str
    caption: str | None
    first_canvas: str
    count: int
    lux_record: str
    lux_object: str


def inventory(lines=READINGS):
    seen = set()
    for line in lines.strip().splitlines():
        manifest, bc, name, number, first, count, record, lux = line.split()
        mark = None if (name, number) == ('-', '-') else f'{name} {number}'
        if (not manifest.isdecimal() or not re.fullmatch(r'[0-9]{6}', bc) or bc in seen
                or not record.isdecimal() or int(count) <= 0 or str(UUID(lux)) != lux
                or str(UUID(first)) != first
                or (mark and (name not in COLLECTIONS or not number.isdecimal()))):
            raise ValueError(f'Check inventory reading {line}')
        seen.add(bc)
        yield Reading(manifest, bc, mark, first, int(count), record, lux)


def verify_lux(records):
    """Audit the extracted keys against a CSV projection of lux-manifests."""
    wanted = {MANIFESTS + i.manifest: i for i in inventory()}
    seen = set()
    for r in records:
        url = r['manifest_url']
        if url not in wanted:
            continue
        item = wanted[url]
        if (url in seen or r['manifest_id'] != item.lux_record or int(r['total_images']) != item.count
                or r['lux_id'] != OBJECTS + item.lux_object):
            raise ValueError(f'Check LUX manifest index for {url}')
        seen.add(url)
    if seen != set(wanted):
        raise ValueError(f'Missing {len(wanted) - len(seen)} LUX cross-references')


def english(obj, field):
    label, = obj[field]['en']
    return label


def photo(canvas, bc):
    page, = canvas['items']
    annotation, = page['items']
    body = annotation['body']
    service, = body['service']
    label = english(canvas, 'label')
    photographer = re.fullmatch(rf'BC\.{bc}: \(photo by (.+)\)', label)
    uid = canvas['id'].removeprefix(CANVAS)
    if (canvas['type'] != 'Canvas' or str(UUID(uid)) != uid or not photographer
            or annotation['motivation'] != 'painting' or annotation['target'] != canvas['id']
            or body['type'] != 'Image' or body['format'] != 'image/jpeg'
            or service['@id'] != IMAGES + uid or body['id'] != service['@id'] + '/full/full/0/default.jpg'
            or any(body[k] != canvas[k] or body[k] <= 0 for k in ('height', 'width'))):
        raise ValueError(f'Check image and credit for YPM BC {bc}')
    return dict(
        kind='photo', url=body['id'], canvas=canvas['id'], rights=CC0,
        credit=(f'YPM BC {bc}, courtesy of Yale Peabody Museum, https://peabody.yale.edu. '
                f'Photo by {photographer[1]}'),
        height_px=body['height'], width_px=body['width'],
    )


def record(item, data):
    url = MANIFESTS + item.manifest
    catalog_number = 'YPM BC ' + item.bc
    number = catalog_number.replace(' ', '-')
    metadata = {english(v, 'label'): english(v, 'value') for v in data['metadata']}
    home, = data['homepage']
    if (data['id'] != url or data['type'] != 'Manifest' or data['rights'] != CC0
            or metadata['Institution'] != MUSEUM or metadata['Catalog Number'] != catalog_number
            or home['id'] != HOMEPAGE + number or len(data['items']) != item.count
            or data['items'][0]['id'] != CANVAS + item.first_canvas):
        raise ValueError(f'Changed Yale manifest, review the photograph at {url}')
    label = english(data, 'label')
    physical = dict(collection=MUSEUM, department='Yale Babylonian Collection',
                    museum_no=item.caption or catalog_number)
    # Leave bracketed descriptions verbatim with Yale's uncertainty.
    if label.endswith('. Ur III. Clay.'):
        physical.update(artifact_type=label.partition('. ')[0], period='Ur III', material='Clay')
    elif not label.startswith('undetermined ['):
        raise ValueError(f'Unreviewed title for {number}')
    identifiers = [
        dict(scheme='yale_peabody', value=number, url=url),
        dict(scheme='yale_iiif', value=item.manifest, url=url),
        dict(scheme='yale_lux', value=item.lux_object, url=OBJECTS + item.lux_object),
    ]
    details = compact(dict(
        catalog_number=catalog_number, manifest_label=label, manifest_homepage=home['id'],
        rights_description=english(data['requiredStatement'], 'value'),
        lux_manifest_id=item.lux_record, caption_inventory=item.caption,
        caption_canvas=CANVAS + item.first_canvas if item.caption else None,
    ))
    if item.bc == '030643':
        details['caption_as_printed'] = 'RBC00349 (YPM BC.030643)'
    return dict(
        source='yale', url=url, status='confirmed', object=physical, identifiers=identifiers,
        details=details, resources=[photo(v, item.bc) for v in data['items']],
        basis='Yale photograph caption and IIIF catalog number, unique CDLI mark in the same collection',
    )


def cdli_bc(row):
    return {i['value'] for i in row.get('identifiers', []) if i['scheme'] == 'ybc'}


def sources(cdli, index):
    records, marks = {}, defaultdict(list)
    exceptions = {p for ids in SPECIAL.values() for p in ids}
    for row in read(cdli):
        p, obj = row['source_id'], row.get('object', {})
        mark = obj.get('museum_no', '')
        name = mark.partition(' ')[0]
        if name in COLLECTIONS and COLLECTIONS[name] in obj.get('collection_ids', []):
            marks[normalize(mark)].append(p)
        if p in exceptions:
            records[p] = row
    if exceptions != set(records):
        raise ValueError('Missing CDLI records in reviewed Yale matches')
    reports = {(r['source_id'], i['value']): r.get('object', {}).get('museum_no')
               for r in read(index) if r['source_id'] in exceptions
               for i in r.get('identifiers', []) if i['scheme'] == 'bdtns'}
    return records, marks, reports


def require(value, expected):
    if value != expected:
        raise ValueError(f'Check updated Yale concordance: {value!r} differed from {expected!r}')


def dispute(value, detail):
    return dict(kind='disputed_identifier', scheme='yale_peabody', value=value, detail=detail)


def messenger(out, item, row, reports):
    # The first pair follows CDLI's inventory. The second follows the
    # author's lid correction, which reverses CDLI's inventory.
    number, mark, cdli_mark, bid, cdli_bid = {
        '001055': (532, 'MLC 1050', 'MLC 01050', '072990', '072979'),
        '001066': (534, 'MLC 1061', 'MLC 01061', '072979', '072990'),
        '001167': (543, 'MLC 1162', 'MLC 01163', '073065', '073065'),
        '001168': (542, 'MLC 1163', 'MLC 01162', '073064', '073064'),
    }[item.bc]
    require(item.caption, mark)
    require(row['object']['museum_no'], cdli_mark)
    require(reports[row['source_id'], bid], f'MLC {int(mark[4:]):05} = BC {item.bc}')
    require({i['value'] for i in row['identifiers'] if i['scheme'] == 'bdtns'}, {cdli_bid})
    observation = {
        532: 'About 50 mm high. Five-wedge groups recur at obverse lines 1, 4, 7 and 9.',
        534: 'About 40 mm high. The obverse has paired wedges.',
        542: 'Ink M1163, fractured tablet, five obverse lines.',
        543: 'Ink M1162, six obverse lines and space after reverse line 2.',
    }[number]
    out['details'].update(messenger_text=number, photograph_observation=observation,
                          collation_url=NABU + ('#page=4' if number < 540 else '#page=5'))
    if bid != cdli_bid:
        require(cdli_bc(row), {'BC-' + item.bc})
        out['basis'] = 'Yale caption, CDLI inventory, BDTNS index and visual comparison with the collation'
        out['issues'] = [dict(
            kind='crossed_messenger_references',
            detail=(f'The scale and numeral layout support McNeil {number}. Notizia p. 52 and ePSD2 '
                    f'give the other inventory. CDLI links BDTNS {cdli_bid}, while the BDTNS index '
                    f'places this P number and {mark} at {bid}.'),
        )]
    else:
        wrong = 'BC-001168' if number == 543 else 'BC-001167'
        require(cdli_bc(row), {wrong})
        out['basis'] = 'Lid correction in Notizia p. 51, photographed ink number and line layout'
        out['issues'] = [dispute(wrong, f'CDLI links the opposite tablet. Yale shows {mark} for McNeil {number}.')]


def silver(out, item, row):
    require(row['object']['museum_no'], 'YBC 01490')
    require(cdli_bc(row), {'BC-016231'})
    if item.bc == '016230':
        require(item.caption, 'YBC 1489')
        out['scope'] = 'photo'
        out['object']['museum_no'] = 'YBC 1490'
        out['identifiers'][0].update(status='candidate', scope='catalogue')
        out['basis'] = 'Ink 1490 on the object, compact lines and dense reverse matching YOS 4 pl. V no. 17'
        out['details'].update(ink_number='1490', compared_with=YOS + '#page=71')
        out['issues'] = [dict(
            kind='caption_conflict',
            detail=('The photograph filed under YPM BC 016230 shows YBC 1490. Its caption gives '
                    'YBC 1489. Only the image identification is supported here.'),
        )]
    else:
        require(item.caption, 'YBC 1490')
        out.update(status='candidate', scope='catalogue',
                   basis='Caption and CDLI catalog number agree, but ink and hand copy disagree')
        out.pop('resources')
        out['details'].update(ink_number='1489', compared_with=YOS + '#page=73')
        out['issues'] = [dispute(
            'BC-016231', 'This image bears ink 1489 and has the fewer lines and rulings of YOS 4 '
            'pl. VI no. 21. See the adjacent YPM BC 016230 image for no. 17.',
        )]


def morgan(out, item, row, reports):
    p = row['source_id']
    if item.bc == '001313':
        old, mlc, bid = 71, 1313, '000099'
        observation = 'Black inventory 1313 and red 71. The title describes a house purchase.'
    else:
        old, mlc, bid = 70, 1317, '000098'
        observation = 'Ink 1317. The scale agrees with the length and breadth in the register.'
    require(item.caption, f'MLC {mlc}')
    require(reports[p, bid], f'MLC {mlc:05} = BC {item.bc} = M(organ) {old:03}')
    require(row['object']['museum_no'], 'unknown')
    out['basis'] = f'Yale mark and BDTNS {bid} concordance, checked against Johns p. 44, M. {old}'
    out['details'].update(photograph_observation=observation, register_url=JOHNS + '#page=54')


def hoffman(out, item, row, reports):
    p = row['source_id']
    out['status'] = 'candidate'
    if item.bc == '002742':
        require(item.caption, 'EAH 98')
        require(row['object']['museum_no'], 'EAH 00089')
        require(reports[p, '197199'], 'EAH 098* = BC 002733 (?)')
        out['basis'] = 'ePSD2 and the RA 76 publication reference give EAH 98'
        detail = ('Yale shows a largely intact tablet with EAH 98. CDLI gives EAH 89 and describes '
                  'damage and an envelope in its transliteration. BDTNS 197199 questions BC 002733. '
                  'The image may show a different tablet.')
    else:
        require(item.caption, 'EAH 166')
        require(reports['P115793', '022517'], 'EAH 162 = BC 002807 (?)')
        require(reports['P115794', '022518'], 'EAH 164 = BC 002809 (+) EAH 166 [EAH 163*] = BC 002811')
        out['details'].update(
            photograph_observation='Ink 166, an additional possible 163 and an obscured earlier mark.',
            ink_detail_url=IMAGES + item.first_canvas + '/pct:48,47,19,7/!820,330/0/default.jpg',
        )
        if p == 'P115793':
            require(row['object']['museum_no'], 'EAH 00166')
            out['basis'] = 'Yale caption matches CDLI and ePSD2 for MVN 9 no. 150'
        else:
            require(row['object']['museum_no'], 'EAH 00163 (+) EAH 00164')
            out['scope'] = 'component'
            out['basis'] = 'BDTNS 022518 lists this fragment alongside EAH 164 for MVN 9 nos. 151–152'
        detail = ('CDLI and ePSD2 associate EAH 166 with P115793. BDTNS 022517 suggests EAH 162 '
                  'there and 022518 puts EAH 166 [EAH 163*] on P115794. Keep both readings open.')
    out['issues'] = [dict(kind='inventory_difference', detail=detail)]


def casts(out, item, row, reports):
    require(item.caption, 'NBC 10879')
    if row['source_id'] == 'P127598':
        require('NBC 10879 [= BC 013839]' in reports['P127598', '066228'], True)
        out.update(status='candidate', scope='cast',
                   basis='BDTNS 066228 includes the Yale inventory among a group of casts')
    else:
        require(row['object']['museum_no'], 'NBC 10879')
        require(cdli_bc(row), {'BC-013839'})
        out['basis'] = 'Physical Yale inventory and both CDLI numbers for the New Haven specimen'
    out['issues'] = [dict(
        kind='cast_group',
        detail=('BDTNS 066228 includes NBC 10879 with several other specimens. The Yale image '
                'identifies this specimen only. It cannot establish that any is an ancient original.'),
    )]


def rosen(out, item, row, reports):
    p = row['source_id']
    mark = 'RBC 3256' if item.bc == '033550' else 'RBC 3258'
    require(item.caption, mark)
    region = '36,15,34,6' if item.bc == '033550' else '35,15,35,6'
    out['details'].update(
        photograph_observation=f'Ink {mark}. Earlier faint marks are not securely readable.',
        ink_detail_url=IMAGES + item.first_canvas + f'/pct:{region}/!1000,250/0/default.jpg',
    )
    if p == 'P114445':
        require(reports[p, '021011'], 'RBC 03256 = BC 033550 (=Amherst 176)')
        out.update(status='asserted', basis='BDTNS 021011 links Amherst 176 with both Yale numbers')
    else:
        require(normalize(row['object']['museum_no']), normalize(mark))
        require(905 in row['object']['collection_ids'], True)
        out['basis'] = 'Yale caption and matching Rosen inventory in CDLI'
    other, = [k for k in SPECIAL[item.bc] if k != p]
    out['issues'] = [dict(
        kind='shared_inventory',
        detail=(f'The same Yale record also occurs at {other}. Both associations are retained '
                'without identifying the two CDLI records as one.'),
    )]


def review(out, item, row, reports):
    bc = item.bc
    if bc in {'001055', '001066', '001167', '001168'}:
        messenger(out, item, row, reports)
    elif bc in {'016230', '016231'}:
        silver(out, item, row)
    elif bc in {'001313', '001317'}:
        morgan(out, item, row, reports)
    elif bc in {'002742', '002811'}:
        hoffman(out, item, row, reports)
    elif bc == '013839':
        casts(out, item, row, reports)
    elif bc in {'033550', '033552'}:
        rosen(out, item, row, reports)
    elif bc in {'013014', '026943'}:
        # These staff photographs are linked by the explicit catalogue
        # concordances. No old number is inferred from a sequence.
        require(item.caption, None)
        require(cdli_bc(row), {'BC-' + bc})
        bid = '077833' if bc == '013014' else '061692'
        mark = row['object']['museum_no']
        require(reports[row['source_id'], bid], f'{mark} = BC {bc}')
        out['basis'] = f'Exact IIIF number in CDLI and BDTNS {bid} for {mark}'
    else:
        raise ValueError(f'No review defined for {bc}')


def extract(cdli, index, cache):
    records, marks, reports = sources(cdli, index)
    rows = []
    seen = set()
    for item in inventory():
        ids = SPECIAL.get(item.bc)
        if ids:
            seen.add(item.bc)
        else:
            p, = marks[normalize(item.caption)]
            ids = (p,)
        manifest = cache.load('m' + item.manifest, MANIFESTS + item.manifest)
        for p in ids:
            row = record(item, manifest)
            row['source_id'] = p
            if item.bc in SPECIAL:
                review(row, item, records[p], reports)
            rows.append(row)
    require(seen, set(SPECIAL))
    return sorted(rows, key=lambda row: (row['source_id'], row['url']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--index', type=Path, default=ROOT / 'evidence/bdtns_index.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale.jsonl.gz')
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--lux', type=Path, help='Optionally check a CSV projection of lux-manifests')
    args = parser.parse_args()
    if args.lux:
        with args.lux.open(encoding='utf-8-sig', newline='') as f:
            verify_lux(csv.DictReader(f))
    print(write(args.output, extract(args.cdli, args.index, Metadata(args.cache, args.fetch))),
          'Yale Peabody associations')
