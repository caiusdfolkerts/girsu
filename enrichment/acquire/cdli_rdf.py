"""Bulk CDLI entity, digital asset and publication metadata from the linked-data export.

Requests only bounded VALUES queries against named CDLI entities. No image
binaries are acquired. The export can predate the site's current catalogue.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import time

ENDPOINT = 'https://cdli.utoronto.ca/sparql'
ENTITY = 'https://cdli.network/entity/'
BIB = 'http://purl.org/net/nknouf/ns/bibtex#'
SCHEMA = 'https://schema.org/'
AGENT = 'GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)'


def values_query(ids):
    if not ids or not all(re.fullmatch(r'[A-Za-z0-9_/#-]+', k) for k in ids):
        raise ValueError('Expected CDLI resource identifiers')
    values = ' '.join(f'<{ENTITY}{k}>' for k in ids)
    return 'SELECT ?s ?p ?o WHERE { VALUES ?s { ' + values + ' } ?s ?p ?o }'


def fetch(cache, query, *, offline=False):
    """Use a content-addressed cache so corpus changes cannot reuse the wrong response."""
    key = hashlib.sha256(query.encode()).hexdigest()
    filename = cache / (key + '.json.gz')
    if filename.exists():
        result = json.loads(gzip.decompress(filename.read_bytes()))
        if result.get("query_sha256") != key:
            raise ValueError(f"Incorrect query receipt at {filename}")
        return result
    if offline:
        raise FileNotFoundError(f"Missing linked-data response in offline replay: {filename}")
    import requests
    for attempt in range(4):
        time.sleep(4 * 3**attempt)
        try:
            r = requests.post(ENDPOINT, data={'query': query}, timeout=(30, 120),
                              headers={'User-Agent': AGENT, 'Accept': 'application/sparql-results+json'})
            if r.status_code == 429:
                delay = r.headers.get('Retry-After', '')
                time.sleep(max(90, int(delay) if delay.isdigit() else 0))
            r.raise_for_status()
            result = r.json()
            if result['head']['vars'] != ['s', 'p', 'o']:
                raise ValueError('Incorrect SPARQL projection')
            rows = [[x[k]['value'] for k in ('s', 'p', 'o')] for x in result['results']['bindings']]
            data = {'date': r.headers.get('Date'), 'query_sha256': key,
                    'response_sha256': hashlib.sha256(r.content).hexdigest(), 'rows': rows}
            tmp = filename.with_suffix('.partial')
            tmp.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False).encode(), 4, mtime=0))
            tmp.replace(filename)
            return data
        except (requests.RequestException, ValueError) as exc:
            if attempt == 3 or (getattr(exc, 'response', None) is not None
                                and exc.response.status_code in (400, 401, 403, 404)):
                raise
            print(f'Retrying {key[:12]} after {exc}', flush=True)


def batches(cache, ids, name, size, manifest, *, offline=False):
    """Deduplicate before fetching. Never request unconstrained graph traversals."""
    ids = sorted(set(ids))
    for offset in range(0, len(ids), size):
        parts = ids[offset:offset+size]
        data = fetch(cache, values_query(parts), offline=offline)
        rows = data.pop('rows')
        manifest.append({**data, 'type': name, 'first': parts[0], 'last': parts[-1],
                         'subjects': len(parts), 'triples': len(rows)})
        wanted = set(parts)
        print(name, offset + len(parts), '/', len(ids), len(rows), 'triples', flush=True)
        for subject, predicate, obj in rows:
            if not subject.startswith(ENTITY) or subject[len(ENTITY):] not in wanted:
                raise ValueError('Misdirected query result')
            yield subject[len(ENTITY):], predicate, obj


def get_graph(cache, ids, works):
    cache.mkdir(parents=True, exist_ok=True)
    manifest = []
    objects = defaultdict(dict)
    assets = set()
    aspects = {}
    identifiers = {}
    impressions = set()
    for pid, p, obj in batches(cache, ids, 'artifacts', 500, manifest):
        d = objects[pid]
        if p.endswith('#label'):
            d['label'] = obj
        if p.endswith('/P70i_is_documented_in') and obj.startswith(ENTITY + 'artifact-assets/'):
            asset = obj[len(ENTITY):]
            assets.add(asset)
            d.setdefault('assets', []).append(asset)
        if p.endswith('/P67i_is_referred_to_by') and obj.startswith(ENTITY + 'publications/'):
            d.setdefault('works', []).append(int(obj.rsplit('/',1)[1]))
        if p.endswith('/P128_carries') and obj.startswith(ENTITY + 'inscriptions/'):
            d.setdefault('inscriptions', []).append(int(obj.rsplit('/',1)[1]))
        if p.endswith('/P46_is_composed_of') and obj.endswith('#aspect'):
            aspects[obj.removeprefix(ENTITY)] = pid
        if p.endswith('/P1_is_identified_by') and obj.startswith(ENTITY + 'artifacts-external-resources/'):
            identifiers[obj.removeprefix(ENTITY)] = pid
        if p.endswith(('/P31i_was_modified_by', '/P16i_was_used_for')) and '#impression/' in obj:
            impressions.add(obj.removeprefix(ENTITY))
    for d in objects.values():
        works.update(d.get('works', []))
    materials = defaultdict(lambda: defaultdict(list))
    for item, p, obj in batches(cache, [f'publications/{key}#record' for key in works],
                                'bibliography', 200, manifest):
        work = int(item.split('/')[1].split('#')[0])
        if p.startswith(BIB + 'has'):
            materials[work][p[len(BIB+'has'):]].append(obj)
        if p.endswith('#type') and obj.startswith(BIB):
            materials[work]['EntryType'].append(obj[len(BIB):])
    descriptions = defaultdict(lambda: defaultdict(list))
    for item, p, obj in batches(cache, assets, 'assets', 750, manifest):
        if p.endswith('#type') and obj.startswith(SCHEMA):
            descriptions[item]['type'].append(obj[len(SCHEMA):])
        elif p.endswith('/P70_documents'):
            descriptions[item]['documents'].append(obj.removeprefix(ENTITY))
        elif p.endswith('/P138i_has_representation'):
            descriptions[item]['representations'].append(obj.removeprefix(ENTITY))
        elif not p.endswith('#type'):
            descriptions[item][p].append(obj)
    files = {f for a in descriptions.values() for f in a['representations'] if not f.endswith('#thumbnail')}
    data_files = defaultdict(lambda: defaultdict(list))
    for item, p, obj in batches(cache, files, 'files', 750, manifest):
        if p.startswith(SCHEMA):
            data_files[item][p[len(SCHEMA):]].append(obj)
        elif not p.endswith(('#type', '/P138_represents')):
            data_files[item][p].append(obj)
    # A photograph of one face is attached to an E26 Physical Feature,
    # not directly to the tablet. Preserve the two-step attribution.
    faces = defaultdict(dict)
    for item, p, obj in batches(cache, aspects, 'aspects', 500, manifest):
        if p.endswith('/P46i_forms_part_of'):
            faces[item]['parent'] = obj.removeprefix(ENTITY)
        if p.endswith('/P70i_is_documented_in'):
            faces[item]['asset'] = obj.removeprefix(ENTITY)
        if p.endswith(('#label', '#value', '/P3_has_note')):
            faces[item].setdefault('labels', []).append(obj)
    face_assets = set()
    for item, feature in faces.items():
        if feature.get('parent') != aspects[item] or 'asset' not in feature:
            raise ValueError(f'Unconfirmed inverse aspect relation for {item}')
        asset = feature['asset']
        objects[feature['parent']].setdefault('aspects', {})[asset] = feature
        face_assets.add(asset)
    for item, p, obj in batches(cache, face_assets - assets, 'aspect-assets', 750, manifest):
        if p.endswith('#type') and obj.startswith(SCHEMA):
            descriptions[item]['type'].append(obj[len(SCHEMA):])
        elif p.endswith('/P70_documents'):
            descriptions[item]['documents'].append(obj.removeprefix(ENTITY))
        elif p.endswith('/P138i_has_representation'):
            descriptions[item]['representations'].append(obj.removeprefix(ENTITY))
    face_files = {f for asset in face_assets for f in descriptions[asset]['representations']
                  if not f.endswith('#thumbnail')}
    for item, p, obj in batches(cache, face_files-files, 'aspect-files', 750, manifest):
        if p.startswith(SCHEMA):
            data_files[item][p[len(SCHEMA):]].append(obj)
    seals = defaultdict(dict)
    for item, p, obj in batches(cache, impressions, 'impressions', 750, manifest):
        if p.endswith('/P31_has_modified'):
            seals[item]['carrier'] = obj.removeprefix(ENTITY)
        if p.endswith('/P16_used_specific_object'):
            seals[item]['seal'] = obj.removeprefix(ENTITY)
    for item, relation in seals.items():
        if relation.get('carrier') in objects:
            objects[relation['carrier']].setdefault('impressions', {})[item] = relation
        if relation.get('seal') in objects:
            objects[relation['seal']].setdefault('uses', {})[item] = relation
    links = defaultdict(dict)
    for item, p, obj in batches(cache, identifiers, 'external', 750, manifest):
        if p.endswith('/P190_has_symbolic_content'):
            links[item]['value'] = obj
        if p.endswith('/P1i_identifies'):
            links[item]['parent'] = obj.removeprefix(ENTITY)
    for item, link in links.items():
        if link.get('parent') != identifiers[item]:
            raise ValueError(f'Unconfirmed inverse identifier relation for {item}')
        objects[link['parent']].setdefault('external', {})[item.split('/')[-1]] = link.get('value')
    return objects, materials, descriptions, data_files, manifest


def run(cache, ids, pub_ids):
    objects, records, assets, files, manifest = get_graph(cache, ids, pub_ids)
    for name, result in [('objects',objects),('records',records),('assets',assets),('files',files)]:
        path = cache / f'{name}.json.gz'
        with gzip.open(path, 'wt', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, sort_keys=True)
    (cache/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True, type=Path)
    parser.add_argument('--cdli', required=True, type=Path)
    parser.add_argument('--ids', required=True, type=Path)
    args = parser.parse_args()
    ids = set(args.ids.read_text().split())
    works = set()
    with gzip.open(args.cdli, 'rb') as f:
        for line in f:
            record = json.loads(line)
            works.update(ref['publication_id'] for ref in record.get('publications', []))
    run(args.cache, ids, works)


if __name__ == '__main__':
    main()
