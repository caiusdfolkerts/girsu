"""Reconcile Wikidata CDLI identifiers and scoped Met links. Read Commons metadata only."""
from __future__ import annotations

import argparse
from collections import defaultdict
from email.utils import parsedate_to_datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode

from .cdli_inputs import snapshots
from .wikidata_commons import BASE, commons_url, images
from ..common import PID, ROOT, compact, read, write

WD = 'https://www.wikidata.org/wiki/'
ENTITY = WD + 'Special:EntityData/'
QUERY = ('SELECT DISTINCT ?item ?cdli WHERE { ?item <http://www.wikidata.org/prop/direct/P2474> '
         '?cdli . } ORDER BY ?item ?cdli')
INDEX = 'https://qlever.dev/api/wikidata?' + urlencode({'query': QUERY})
QID = re.compile(r'Q[1-9][0-9]*\Z')
LABELS = {'Q853946': 'Girsu', 'Q188395': 'Nippur', 'Q42302': 'clay', 'Q187408': 'diorite',
          'Q3044751': 'Department of Near Eastern Antiquities of the Louvre',
          'Q160236': 'Metropolitan Museum of Art',
          'Q1618891': 'Hilprecht Collection of Babylonian Antiquities',
          'Q990874': 'Ernest de Sarzec', 'Q2395015': 'Henri de Genouillac'}
DIMENSIONS = {'P2043': 'length', 'P2048': 'height', 'P2049': 'width',
              'P2610': 'thickness', 'P2386': 'diameter'}


class Cache:
    """One serial queue. A sidecar is the exact request URL, then HTTP Date."""

    def __init__(self, path, download=False, startup=None):
        self.path = path
        self.download = download
        self.last = 0
        self.startup = {}
        if startup:
            for meta in startup.glob('wiki*.txt'):
                url = meta.read_text().splitlines()[0]
                if url.startswith(ENTITY) and meta.with_suffix('.gz').exists():
                    self.startup[url] = meta.with_suffix('.gz')

    def get(self, name, url, mime):
        path = self.path / (name + '.gz')
        if not path.exists():
            path = self.startup.get(url, path)
        meta = path.with_suffix('.txt')
        if not (path.exists() and meta.exists()):
            if not self.download:
                raise FileNotFoundError(f'Missing cache entry {url}. Use --download to resume.')
            import requests
            if (url != INDEX and not url.startswith((BASE+'File:', BASE+'Category:'))
                    and not re.fullmatch(re.escape(ENTITY) + r'Q[1-9][0-9]*\.json', url)):
                raise ValueError(f'Unexpected endpoint {url}')
            self.path.mkdir(parents=True, exist_ok=True)
            time.sleep(max(0, 3 - (time.monotonic() - self.last)))
            print('Reading', url, flush=True)
            resp = requests.get(url, headers={
                'User-Agent': 'GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)',
                'Accept': mime}, allow_redirects=False, timeout=60)
            self.last = time.monotonic()
            if resp.status_code != 200 or resp.headers.get('Content-Type', '').split(';')[0] != mime:
                raise RuntimeError(f'{resp.status_code} or unexpected response at {url}. '
                                   'Check the source and respect any Retry-After before resuming.')
            temp = path.with_suffix('.part')
            temp.write_bytes(gzip.compress(resp.content, mtime=0))
            temp.replace(path)
            meta.write_text(url + '\n' + resp.headers['Date'])
        saved_url, date = meta.read_text().splitlines()
        if saved_url != url:
            raise ValueError(f'Cache URL mismatch for {name}')
        raw = gzip.decompress(path.read_bytes())
        return raw, dict(sha256=hashlib.sha256(raw).hexdigest(),
                         retrieved=parsedate_to_datetime(date).date().isoformat())


def pairs(doc):
    """Check result-set completeness before taking the exact corpus intersection."""
    rows = doc['results']['bindings']
    meta = doc['meta']
    if meta['result-size-total'] != len(rows) or meta.get('warnings') or not rows:
        raise ValueError('Incomplete P2474 result set or QLever warning')
    result = set()
    for r in rows:
        prefix = 'http://www.wikidata.org/entity/'
        q = r['item']['value'].removeprefix(prefix)
        if not QID.fullmatch(q) or not r['item']['value'].startswith(prefix):
            raise ValueError(f'Unexpected P2474 subject {q}')
        result.add((q, r['cdli']['value']))
    if len(result) != len(rows):
        raise ValueError('Duplicate QLever rows')
    return sorted(result)


def claims(entity, prop):
    for statement in entity['claims'].get(prop, []):
        snak = statement['mainsnak']
        if statement['rank'] != 'deprecated' and snak['snaktype'] == 'value':
            yield statement


def values(entity, prop):
    out = []
    for statement in claims(entity, prop):
        value = statement['mainsnak']['datavalue']['value']
        out.append(value.get('id', value) if isinstance(value, dict) else value)
    return out


def single(entity, prop):
    found = values(entity, prop)
    if len(found) > 1:
        raise ValueError(f'Review multiple {prop} statements on {entity["id"]}')
    return found[0] if found else None


def wikidata_links(cdli):
    return {link['external_resource_key'] for link in (cdli or {}).get('external_resources', [])
            if link['external_resource']['abbrev'] == 'Wikidata'}


def met_links(met_rows):
    """Only take reciprocal museum seeds from confirmed, object-level Met matches."""
    out = {}
    for row in met_rows:
        if row['source'] != 'american_met' or row['status'] != 'confirmed':
            continue
        ids = {}
        for x in row['identifiers']:
            if x['scheme'] in ('wikidata', 'met_object') and x.get('status', 'confirmed') == 'confirmed':
                if x['scheme'] in ids:
                    raise ValueError(f'Ambiguous Met identifier for {row["source_id"]}')
                ids[x['scheme']] = x['value']
        if ids.get('wikidata') and ids.get('met_object'):
            pid = row['source_id']
            if pid in out:
                raise ValueError(f'Ambiguous Met seed for {pid}')
            out[pid] = ids
    return out


def seeds(catalogue, links, met):
    """A label, object name, or findspot cannot nominate a record."""
    graph = defaultdict(set)
    for qid, pid in links:
        if PID.fullmatch(pid):
            graph[pid].add(qid)
    pending = []
    owners = defaultdict(set)
    count = 0
    for pid, base, current in catalogue:
        count += 1
        cdli = current or base
        direct = wikidata_links(cdli)
        old = wikidata_links(base)
        qids = direct | old | graph.get(pid, set())
        if pid in met:
            qids.add(met[pid]['wikidata'])
        for qid in sorted(qids):
            if not QID.fullmatch(qid):
                raise ValueError(f'Bad Wikidata ID {pid} {qid}')
            owners[qid].add(pid)
            pending.append(dict(pid=pid, qid=qid, cdli=cdli, direct=direct,
                                in_graph=qid in graph.get(pid, set()), ambiguous=len(qids) != 1,
                                met_id=met.get(pid, {}).get('met_object')))
    for seed in pending:
        seed['ambiguous'] |= len(owners[seed['qid']]) > 1
    print(count, 'CDLI rows scanned,', len(pending), 'candidate pairs')
    return sorted(pending, key=lambda x: (x['pid'], x['qid']))


def inventory(entity, cdli, met_id):
    """An explicit P217 or an exact HS label checks an already nominated pair."""
    collections = {c['collection_id'] for c in cdli.get('collections', [])}
    number = cdli.get('museum_no') or ''
    inv = single(entity, 'P217')
    held = values(entity, 'P195')
    if collections == {647} and held == ['Q3044751']:
        left = re.fullmatch(r'AO ([0-9]+)', number)
        right = re.fullmatch(r'AO ([0-9]+)', inv or '')
        if left and right and int(left[1]) == int(right[1]):
            return 647, inv, 'P217 within the Louvre department, AO numeric padding ignored'
    if (collections == {506} and held == ['Q160236'] and met_id
            and single(entity, 'P3634') == met_id and inv and number == 'MMA ' + inv):
        return 506, inv, 'Met P3634 and P217 in P195, with the CDLI MMA prefix removed'
    if (collections == {829} and 'Q1618891' in values(entity, 'P361')
            and re.fullmatch(r'HS [0-9]+', number)
            and entity['labels'].get('en', {}).get('value') == 'Cuneiform Tablet ' + number
            and inv in (None, number)):
        return 829, number, 'exact HS inventory in the English label and Hilprecht P361'
    return None, None, None


def external_ids(entity):
    for prop, scheme, base in (
            ('P8168', 'factgrid', 'https://database.factgrid.de/wiki/Item:'),
            ('P356', 'doi', 'https://doi.org/'),
            ('P9394', 'louvre', 'https://collections.louvre.fr/ark:/53355/'),
            ('P1212', 'louvre_atlas', None),
            ('P3634', 'met_object', 'https://www.metmuseum.org/art/collection/search/')):
        for raw in values(entity, prop):
            value = 'cl' + raw if prop == 'P9394' else raw
            yield compact(dict(scheme=scheme, value=value, property=prop, status='asserted',
                               source_value=raw if raw != value else None,
                               url=base + value if base else None))


def physical(entity):
    dims = {}
    for prop, name in DIMENSIONS.items():
        amount = single(entity, prop)
        if amount and amount['unit'] == 'http://www.wikidata.org/entity/Q174728':
            dims[name + '_cm'] = amount['amount'].removeprefix('+')
    mass = single(entity, 'P2067')
    if mass and mass['unit'] == 'http://www.wikidata.org/entity/Q41803':
        dims['mass_g'] = mass['amount'].removeprefix('+')
    collection = single(entity, 'P195')
    if not collection and 'Q1618891' in values(entity, 'P361'):
        collection = 'Q1618891'
    return compact(dict(collection=LABELS.get(collection), museum_no=single(entity, 'P217'),
                        material=LABELS.get(single(entity, 'P186')), dimensions=dims,
                        provenience=LABELS.get(single(entity, 'P189'))))


def reconcile(seed, entity, info):
    qid, pid, cdli = seed['qid'], seed['pid'], seed['cdli']
    if entity.get('id') != qid or entity.get('type') != 'item':
        raise ValueError(f'Unexpected EntityData result for {qid}')
    url = WD + qid
    back = values(entity, 'P2474')
    direct = qid in seed['direct']
    cid, number, check = inventory(entity, cdli, seed['met_id'])
    meta = compact(dict(info, entity_data=ENTITY + qid + '.json', revision=entity['lastrevid'],
                        modified=entity['modified'], label_en=entity['labels'].get('en', {}).get('value'),
                        P2474=back, cdli_link=direct, qlever_match=seed['in_graph'],
                        P2474_statements=[c['id'] for c in claims(entity, 'P2474')]))
    ids = [dict(scheme='wikidata', value=qid, url=url)]
    result = dict(source='wikidata', source_id=pid, url=url, identifiers=ids, details=meta)
    conflict = (seed['ambiguous'] or (back and back != [pid])
                or (seed['direct'] and not direct) or (seed['in_graph'] and pid not in back))
    if conflict or not check:
        result.update(status='candidate', basis='Unresolved Wikidata cross-reference',
                      issues=[dict(kind='wikidata_identity_review',
                                   detail='Check reciprocal IDs, inventory and collection before using.')])
        return result, None
    if direct and back == [pid]:
        result.update(status='confirmed', basis='Reciprocal CDLI and P2474 IDs, ' + check)
    elif cid == 506 and seed['met_id']:
        result.update(status='confirmed', basis='Reciprocal Met object link, ' + check)
    elif pid in back or direct:
        result.update(status='asserted', basis='One-way CDLI link, ' + check)
    else:
        result.update(status='unresolved', basis='Only an archival CDLI link remains')
        return result, None
    ids.extend(external_ids(entity))
    result['object'] = physical(entity)
    for prop in ('P195', 'P361', 'P186', 'P189', 'P1071', 'P61', 'P575', 'P407', 'P2348'):
        if found := values(entity, prop):
            meta[prop] = found
    if who := single(entity, 'P61'):
        if who in LABELS:
            meta['discoverer'] = LABELS[who]
    if creation := single(entity, 'P1071'):
        label = LABELS.get(creation, creation)
        meta['location_of_creation'] = label
        place = (cdli.get('provenience') or {}).get('provenience')
        if place and creation in LABELS and place.split(' (')[0] != label:
            result['issues'] = [dict(kind='creation_place_vs_provenience',
                                     detail=f'Wikidata records creation in {label} (P1071). '
                                            f'CDLI records {place} as provenience.')]
    return result, dict(qid=qid, number=number, collection_id=cid, met_id=seed['met_id'])


def build(cache, inputs, evidence):
    raw, info = cache.get('cdli-claims', INDEX, 'application/sparql-results+json')
    links = pairs(json.loads(raw))
    digest = hashlib.sha256(''.join(f'{q}\t{p}\n' for q, p in links).encode()).hexdigest()
    print('QLever', info['retrieved'], len(links), 'P2474 pairs, sorted TSV SHA-256', digest)
    met = met_links(read(evidence/'american_met.jsonl.gz'))
    shared = defaultdict(dict)
    for row in read(evidence/'museums_commons.jsonl.gz'):
        for item in row.get('resources', []):
            shared[row['source_id']][item['file_page']] = item['url']
    for seed in seeds(snapshots(inputs), links, met):
        qid = seed['qid']
        raw, head = cache.get('wiki'+qid, ENTITY+qid+'.json', 'application/json')
        entity = json.loads(raw)['entities'][qid]
        row, item = reconcile(seed, entity, head)
        if item and row['status'] == 'confirmed':
            categories = values(entity, 'P373')
            if categories:
                row['details']['commons_categories'] = [commons_url('Category', s) for s in categories]
            media, overlaps = images(cache, item, values(entity, 'P18'), categories, shared[seed['pid']])
            if media:
                row['resources'] = media
            if overlaps:
                row['details']['images_in_commons_evidence'] = overlaps
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--evidence', type=Path, default=ROOT/'evidence')
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--startup-cache', type=Path, help='optional preexisting wiki*.gz and .txt pairs')
    parser.add_argument('--download', action='store_true', help='fetch missing records sequentially')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence'/'wikidata.jsonl.gz')
    args = parser.parse_args()
    cache = Cache(args.cache, args.download, args.startup_cache)
    print(write(args.output, build(cache, args.inputs, args.evidence)), 'Wikidata records')


if __name__ == '__main__':
    main()
