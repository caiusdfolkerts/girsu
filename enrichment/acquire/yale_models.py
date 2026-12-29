"""Museum-issued Sketchfab metadata and viewer links, without models or previews."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, read, write
from .yale_fetch import Metadata, SKETCHFAB

HARVARD = '0968291df4d942a9bdc919d59f6ee16c'
CHESTER = '6eb31e7ae77a4ea7914c8b426885799f'
LANE = '42b3fd8ef238469c990a1b2053ddcd39'
COLLECTION = '86f7504a9f2147368bd154ea7cd32ae7'
# Individual records located by the public CDLI and Girsu searches. The
# first three were outside the Harvard collection at the time of capture.
EXTRA = {
    '9245ccca1ce841f6a6821897c132a09b': HARVARD,
    '343faeb9fd1a425bb34eb1fb0469efd1': HARVARD,
    '76737f4b99c84fff86876c115475131b': HARVARD,
    'e6a2b4573cd7455c8081622cf051007d': LANE,
    '83878898304a4d6b97620f11df07f04c': CHESTER,
    '233c6233b0194cf9bbb4ff224e8714e6': CHESTER,
    'eca3687719484d0984cb94dc48f6f1b1': CHESTER,
    '46e3538d68cc471baa3e1a11689dca3f': CHESTER,
    '54d7e4b06bfe4b41955f6b4e356198ef': CHESTER,
}


def models(cache):
    collection_url = SKETCHFAB + 'collections/' + COLLECTION
    collection = cache.load('hcollection', collection_url)
    if (collection['user']['uid'] != HARVARD or collection['uid'] != COLLECTION
            or collection['models'] != collection_url + '/models'):
        raise ValueError('Harvard model collection or publisher changed')
    url = collection['models'] + '?count=24'
    seen = set()
    page_number = 0
    while url:
        page_number += 1
        if not url.startswith(collection['models'] + '?') or page_number > collection['modelCount']:
            raise ValueError('Unexpected Sketchfab pagination')
        page = cache.load(f'clist{page_number:03}', url)
        for model in page['results']:
            if model['uid'] in seen:
                raise ValueError('Duplicate model in collection, check for changes during retrieval')
            seen.add(model['uid'])
            if model['user']['uid'] == HARVARD:
                yield model
        url = page['next']
    if len(seen) != collection['modelCount']:
        raise ValueError('Incomplete collection')
    for uid, owner in EXTRA.items():
        if uid not in seen:
            model = cache.load(uid, SKETCHFAB + 'models/' + uid)
            if model['uid'] != uid or model['user']['uid'] != owner:
                raise ValueError(f'Check individual model {uid}')
            yield model


def dated_mark(value):
    """Keep the three numeric groups and any letter suffix separate."""
    m = re.fullmatch(r'(\d{4})\.(\d+)\.(\d+)([a-zA-Z]?)', value)
    if m:
        return int(m[1]), int(m[2]), int(m[3]), m[4].upper()


def inventories(rows):
    records, marks = {}, defaultdict(list)
    for row in rows:
        p = row['source_id']
        obj = row.get('object', {})
        records[p] = {}
        ids = obj.get('collection_ids', [])
        if not {17, 1195, 1023}.intersection(ids):
            continue
        records[p] = obj
        mark = obj.get('museum_no', '')
        if 17 in ids and mark.startswith('SM '):
            key = dated_mark(mark[3:])
            if key:
                marks[key].append(p)
        if 1023 in ids and re.fullmatch(r'CBL CT \d+', mark):
            marks[mark[4:]].append(p)
    return records, marks


def base(model, p, status, basis, mark, *, issues=None, details=None, physical=None):
    uid, viewer, publisher = model['uid'], model['viewerUrl'], model['user']
    if (not re.fullmatch('[a-f0-9]{32}', uid) or model['uri'] != SKETCHFAB + 'models/' + uid
            or not viewer.startswith('https://sketchfab.com/3d-models/')
            or not viewer.endswith('-' + uid)):
        raise ValueError(f'Inconsistent model identifiers for {uid}')
    credit = publisher['displayName']
    scan = re.search(r'Scanned (?:by (.*?) )?with the (Artec Spider 3D Scanner)',
                     model['description'])
    if scan and scan[1]:
        credit += ' / ' + scan[1]
    license_url = (model.get('license') or {}).get('url')
    resource = dict(kind='model_3d', url=viewer, credit=credit,
                    rights=license_url or 'No reuse licence specified in the model metadata')
    return compact(dict(
        source_id=p, source='sketchfab', status=status, basis=basis, url=viewer,
        identifiers=[dict(scheme='sketchfab', value=uid, url=viewer)],
        object=dict(museum_no=mark, collection=publisher['displayName'], **(physical or {})),
        resources=[resource], issues=issues,
        details=compact(dict(
            api_record=model['uri'], publisher=publisher['profileUrl'], model_title=model['name'],
            published=model['publishedAt'], faces=model.get('faceCount'), vertices=model.get('vertexCount'),
            scanner=scan[2] if scan else None,
        ) | (details or {})),
    ))


def harvard(model, records, marks):
    name = re.fullmatch(r'(?:Cuneiform Tablet|Cone|Cuneiform Envelope Fragment) '
                        r'(HMANE(\d{4}\.\d+\.\d+[a-zA-Z]?))', model['name'])
    if not name:
        raise ValueError(f"Unreviewed Harvard object label: {model['name']}")
    mark, key = name[1], dated_mark(name[2])
    direct = set(re.findall(r'https://cdli\.ucla\.edu/(P\d{6})\b', model['description']))
    if len(direct) > 1:
        raise ValueError(f'Multiple CDLI links for {mark}')
    exact = set(marks.get(key, ()))
    # A model of a suffixed item can be relevant to the base inventory for
    # a tablet with an envelope. Never strip its suffix to confirm a match.
    possible = set()
    if key[3] and not exact and not direct:
        possible = {p for p in marks.get((*key[:3], ''), ())
                    if records[p].get('artifact_type') == 'tablet & envelope'}
    for p in sorted((direct | exact | possible) & records.keys()):
        details = compact(dict(linked_cdli=next(iter(direct), None)))
        issues = []
        if exact == {p} and not direct - exact:
            status = 'confirmed'
            basis = ('Harvard mark and explicit model link to CDLI' if direct else
                     'Unique dated mark including suffix in the Harvard collection')
        elif p in possible or (p in direct and key[3] and p in marks.get((*key[:3], ''), ())):
            status = 'asserted' if p in direct else 'candidate'
            basis = ('Explicit CDLI link for a suffixed inventory' if direct else
                     'Unsuffixed tablet and envelope record, no explicit model link')
            issues.append(dict(kind='component_inventory', detail=(
                f"{mark} has a letter suffix absent from {records[p]['museum_no']}. "
                'Do not assume which component is shown.')))
        else:
            status = 'candidate'
            basis = 'Harvard model inventory and linked P number disagree'
            issues.append(dict(kind='model_inventory_conflict', detail=(
                f"Model {mark} links to {', '.join(sorted(direct))}. "
                f"Exact Harvard inventory match in this corpus: {', '.join(sorted(exact)) or 'none'}.")))
        row = base(model, p, status, basis, mark, issues=issues, details=details)
        if issues and issues[0]['kind'] == 'component_inventory':
            row['scope'] = 'component'
        yield row


def review_harvard(rows, records):
    models_by_key = {(r['source_id'], r['object']['museum_no']): r for r in rows}
    for pid in ('P110306', 'P110308'):
        disputed = models_by_key[pid, 'HMANE1899.2.121']
        supported = models_by_key['P110308', 'HMANE1899.2.26']
        if (supported['details'].get('linked_cdli') != 'P110308' or supported['status'] != 'confirmed'
                or disputed['details'].get('linked_cdli') != 'P110308' or disputed['status'] != 'candidate'):
            raise ValueError('Check Harvard model links for HMANE1899.2.121')
        disputed['details']['other_model'] = supported['url']
        disputed['issues'][0]['detail'] += (
            ' A separate model titled HMANE1899.2.26 also links P110308 and agrees with its inventory.')
    # CDLI records the dimensions of the envelope on the unsuffixed item.
    # Harvard links each model separately. An accession alone is ambiguous.
    case = models_by_key['P405850', 'HMANE1899.2.64B']
    tablet = models_by_key['P405852', 'HMANE1899.2.64A']
    registration = '01439 (SM catalogue: 0388)'
    size = records['P405850']['dimensions']
    if (case['details'].get('linked_cdli') != 'P405850' or tablet['details'].get('linked_cdli') != 'P405852'
            or records['P405850']['accession_no'] != registration
            or registration not in records['P405852']['accession_no']
            or records['P405852']['preservation']['condition_description'] != 'envelope 49 x 38 x 26'
            or size['unit'] != 'mm' or [float(size[k]) for k in ('height', 'width', 'thickness')] != [49, 38, 26]):
        raise ValueError('Check 1899.2.64 envelope evidence')
    for source, target, kind in [(case, tablet, 'possible_envelope_of'), (tablet, case, 'possible_envelope')]:
        source['relations'] = [dict(
            kind=kind, target=target['source_id'], status='candidate', url=target['url'],
            evidence=('Harvard identifies 64A and 64B separately. CDLI gives accession 01439 with '
                      'SM catalogue 0388 for both. The 49 × 38 × 26 mm size of P405850 matches '
                      'the envelope note for P405852. P405849 also has 01439, but with 0387.'),
        )]


def chester(model, records, marks):
    text = model['description']
    mark = re.search(r'\bCT (\d{3})\b', text)
    viewer = re.search(r'https://viewer\.cbl\.ie/viewer/image/CT_(\d{3})/1/LOG_0000/', text)
    size = re.search(r'(\d+) mm x (\d+) mm \(height x width\)', text)
    if not (mark and viewer and mark[1] == viewer[1] and size
            and all(k in text for k in ('Ur III', 'Amar-Suen', 'clay', 'Girsu', 'Artec Spider'))):
        raise ValueError(f"Review Chester Beatty object {model['uid']}")
    p, = marks[mark[0]]
    dims = dict(height=size[1], width=size[2], unit='mm')
    catalog = records[p].get('dimensions', {})
    issues = []
    if any(k in catalog and float(catalog[k]) != int(dims[k]) for k in ('height', 'width')):
        issues.append(dict(kind='dimensions_difference',
                           detail='Chester Beatty model measurements differ from CDLI in millimetres.'))
    physical = dict(artifact_type='tablet', dimensions=dims, material='clay',
                    period='Ur III', provenience='Girsu')
    details = dict(institutional_reference=viewer[0], reign='Amar-Suen', scanner='Artec Spider')
    if 'cylinder seal' in text:
        physical['seal_information'] = 'Cylinder seal impression'
    yield base(model, p, 'confirmed', 'Unique Chester Beatty CT number and matching catalogue link',
               mark[0], physical=physical, details=details, issues=issues)


def lane(model, records):
    text = model['description']
    if not all(s in text for s in ('X-15B (Tablet 9)', '3 x 3 x 1 cm', 'Girsu', 'Ur III',
                                   'Clay', 'Sumerian', 'Administrative text',
                                   'https://cdli.mpiwg-berlin.mpg.de/artifacts/413900')):
        raise ValueError('SMU Lane record changed')
    p = 'P413900'
    if records[p].get('museum_no') != 'Lane Museum 09':
        raise ValueError('Review Lane Museum number')
    yield base(model, p, 'confirmed', 'SMU Lane Tablet 9 and direct CDLI artifact link',
               'X-15B (Tablet 9)', details=dict(language='Sumerian', genre='Administrative text'),
               physical=dict(artifact_type='tablet', dimensions='3 × 3 × 1 cm', material='clay',
                             period='Ur III', provenience='Girsu'))


def extract(cdli, cache):
    records, marks = inventories(read(cdli))
    rows = []
    for model in models(cache):
        owner = model['user']['uid']
        if owner == HARVARD:
            rows.extend(harvard(model, records, marks))
        elif owner == CHESTER:
            rows.extend(chester(model, records, marks))
        elif owner == LANE:
            rows.extend(lane(model, records))
    review_harvard(rows, records)
    return sorted(rows, key=lambda row: (row['source_id'], row['url']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_models.jsonl.gz')
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, Metadata(args.cache, args.fetch))), 'model associations')
