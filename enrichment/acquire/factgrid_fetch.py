"""Small, serial, resumable queries to the public FactGrid Wikibase.

Re-use cached responses only for byte-identical read requests. No image, 3D,
external catalogue, or Wikidata HTTP requests.
"""

from __future__ import annotations

import collections
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
from urllib import robotparser

import requests

BASE = 'https://database.factgrid.de'
ENTITY = BASE + '/entity/'
AGENT = 'GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)'
DETAILS = (
    '?item ?p ?o . FILTER(STRSTARTS(STR(?p), "https://database.factgrid.de/prop/direct/") '
    '|| ?p IN (schema:version, schema:dateModified, wikibase:sitelinks, wikibase:statements) '
    '|| (?p IN (rdfs:label, skos:altLabel) && lang(?o)="en"))'
)
HOLDINGS = (
    '?item p:P329 ?s . ?s ps:P329 ?holder ; ?p ?o . '
    'FILTER (STRSTARTS(STR(?p), "https://database.factgrid.de/prop/qualifier/"))'
)
LINKS = '?s schema:about ?item ; schema:isPartOf <https://www.wikidata.org/> .'
JENA_1068 = (
    'SELECT ?item ?inv ?id WHERE { ?item p:P329 ?s . ?s ps:P329 wd:Q21880 ; '
    '(pq:P804|pq:P10) ?inv . FILTER(CONTAINS(STR(?inv),"1068")) '
    'OPTIONAL { ?item wdt:P692 ?id . } }'
)
# Read the labels of the properties and value items used in the export.
EXTRA = 'P8 P10 P15 P804 P903 P1029 Q893157 Q743328 Q743326 Q743323 Q743327 Q743329 Q743324 Q1355709 Q102135 Q898122 Q898160'.split()


def batches(ids, size):
    ids = sorted(set(ids), key=lambda s: (s[0], int(s[1:])))
    for offset in range(0, len(ids), size):
        yield ids[offset:offset+size]


def values(items):
    if not items or not all(re.fullmatch(r'[PQ][0-9]+', i) for i in items):
        raise ValueError('Bad entity identifiers')
    return 'VALUES ?item { ' + ' '.join('wd:' + i for i in items) + ' } '


def qid(url):
    if url.startswith(ENTITY) and re.fullmatch(r'[PQ][0-9]+', url[len(ENTITY):]):
        return url[len(ENTITY):]
    raise ValueError(url)


class Client:
    def __init__(self, path, fetch=False):
        self.path = Path(path)
        self.path.mkdir(exist_ok=True, parents=True)
        self.fetch = fetch
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': AGENT})
        self.rules = None
        self.next_request = 0.0
        self.delay = 2.0

    def _robots(self):
        r = self.session.get(BASE + '/robots.txt', timeout=30)
        rules = robotparser.RobotFileParser()
        if r.status_code == 404:
            rules.parse([])
        else:
            r.raise_for_status()
            rules.parse(r.text.splitlines())
        self.rules = rules
        self.delay = max(self.delay, rules.crawl_delay(AGENT) or 0)
        self.next_request = time.monotonic() + self.delay

    def response(self, key, query, json_api=False):
        path = self.path / (key + ('.json.gz' if json_api else '.csv.gz'))
        spec = self.path / (key + '.txt')
        if path.exists():
            if spec.read_text(encoding='utf-8') != query:
                raise ValueError(f'Query differs for {key}, use a new cache')
            return path
        if not self.fetch:
            raise FileNotFoundError(f'{path} missing. Re-run with --fetch to populate cache.')
        endpoint = BASE + ('/w/api.php' if json_api else '/sparql')
        if self.rules is None:
            self._robots()
        if not self.rules.can_fetch(AGENT, endpoint):
            raise PermissionError(endpoint)
        if json_api:
            args = ('GET', dict(params=json.loads(query)))
            content_type = 'application/json'
        else:
            args = ('POST', dict(data={'query': query}))
            content_type = 'text/csv'
        for attempt in range(4):
            time.sleep(max(0, self.next_request-time.monotonic()))
            try:
                with self.session.request(args[0], endpoint, **args[1], stream=True,
                                          headers={'Accept': content_type}, timeout=(20, 90)) as r:
                    if r.status_code in (429, 502, 503, 504) and attempt < 3:
                        delay = r.headers.get('Retry-After', '')
                        if delay and not delay.isdigit():
                            r.raise_for_status()
                        self.next_request = time.monotonic() + max(30 * 2**attempt, int(delay or 0))
                        continue
                    r.raise_for_status()
                    if not r.headers.get('Content-Type', '').startswith(content_type):
                        raise RuntimeError(f'{key}: expected {content_type}')
                    data = bytearray()
                    for block in r.iter_content(65536):
                        data.extend(block)
                        if len(data) > 20_000_000:
                            raise ValueError('Unexpected response size')
                self.next_request = time.monotonic() + self.delay
                if json_api:
                    obj = json.loads(data)
                    if obj.get('error', {}).get('code') == 'maxlag' and attempt < 3:
                        self.next_request += 30 * 2**attempt
                        continue
                    if not obj.get('entities'):
                        raise ValueError(f'{key}: missing entities')
                elif not data.endswith(b'\n'):
                    raise ValueError(f'{key}: incomplete CSV response')
                spec.write_text(query, encoding='utf-8')
                tmp = path.with_suffix('.part')
                tmp.write_bytes(gzip.compress(data, compresslevel=4, mtime=0))
                tmp.replace(path)
                print(key, len(data), 'bytes', flush=True)
                return path
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt == 3:
                    raise
                self.next_request = time.monotonic() + 30 * 2**attempt

    def select(self, key, query):
        path = self.response(key, query)
        with gzip.open(path, 'rt', encoding='utf-8', newline='') as source:
            data = csv.reader(source, strict=True)
            cols = next(data)
            # All data-bearing queries select named variables in header order.
            if not query.startswith('SELECT (') and cols != [
                    x[1:] for x in query.split(' WHERE')[0].split()[1:]]:
                raise ValueError(f'{key}: invalid CSV header {cols!r}')
            for row in data:
                if len(row) != len(cols):
                    raise ValueError(f'{key}: malformed CSV row')
                yield row

    def select_many(self, kind, ids, fields, body):
        for batch in batches(ids, 1000):
            q = f'SELECT {fields} WHERE {{ {values(batch)} {body} }}'
            key = kind + '_' + hashlib.sha256(q.encode()).hexdigest()[:16]
            yield from self.select(key, q)

    def index(self, prop):
        count, = self.select('count' + prop, f'SELECT (COUNT(*) AS ?n) WHERE {{ ?item wdt:P{prop} ?id . }}')
        rows = self.select('index' + prop, f'SELECT ?item ?id WHERE {{ ?item wdt:P{prop} ?id . }}')
        n = 0
        for url, ident in rows:
            yield qid(url), ident
            n += 1
        if n != int(count[0]):
            raise ValueError(f'P{prop}: {n} pairs, expected {count[0]}. Refresh both index and count.')

    def summaries(self, ids):
        data = {}
        for url, prop, obj in self.select_many('details', ids, '?item ?p ?o', DETAILS):
            q = qid(url)
            key = prop.rsplit('/', 1)[-1].rsplit('#', 1)[-1]
            data.setdefault(q, {}).setdefault(key, []).append(obj)
        if set(data) != set(ids) or not all('version' in d and 'dateModified' in d for d in data.values()):
            raise ValueError('One or more requested entities lack revision information')
        return data

    def holdings(self, ids):
        data = {}
        for url, holder, prop, obj in self.select_many('holding', ids, '?item ?holder ?p ?o', HOLDINGS):
            key = prop.rsplit('/', 1)[-1]
            data.setdefault(qid(url), {}).setdefault(qid(holder), {}).setdefault(key, []).append(obj)
        return data

    def links(self, ids):
        data = collections.defaultdict(list)
        for url, dest in self.select_many('sitelink', ids, '?item ?s', LINKS):
            data[qid(url)].append(dest)
        return data

    def terms(self, ids):
        result = {}
        for url, label in self.select_many('labels', ids, '?item ?label',
                                           '?item rdfs:label ?label . FILTER(lang(?label)="en")'):
            result[qid(url)] = label
        return result

    def entities(self, ids):
        for batch in batches(ids, 40):
            params = dict(action='wbgetentities', ids='|'.join(batch), format='json',
                          props='claims|labels|info|sitelinks|aliases', languages='en', maxlag=5)
            spec = json.dumps(params, sort_keys=True)
            key = 'entities_' + hashlib.sha256(spec.encode()).hexdigest()[:16]
            data = json.loads(gzip.decompress(self.response(key, spec, True).read_bytes()))
            if set(data['entities']) != set(batch):
                raise ValueError('Incomplete wbgetentities response')
            yield from data['entities'].items()


def get_data(client, ids):
    """Retrieve matches and their property labels. Read the API only for complex items."""
    data = client.summaries(ids)
    holdings = client.holdings([q for q, d in data.items() if d.get('P329')])
    links = client.links([q for q, d in data.items() if d.get('sitelinks') != ['0']])
    terms = set(EXTRA)
    for row in data.values():
        for prop, objects in row.items():
            if prop.startswith('P'):
                terms.add(prop)
                terms.update(qid(obj) for obj in objects if obj.startswith(ENTITY))
    for group in holdings.values():
        for props in group.values():
            for prop, objects in props.items():
                terms.add(prop)
                terms.update(qid(obj) for obj in objects if obj.startswith(ENTITY))
    names = client.terms(terms)
    # Look up the actual unit, qualifier and reference snaks. Direct RDF values
    # do not encode units and collapse duplicated statement nodes.
    complex_props = {'P59', 'P60', 'P61', 'P1091', 'P1020', 'P188', 'P1034'}
    full = dict(client.entities([q for q, d in data.items() if complex_props & d.keys()]))
    remaining = [q for q, d in data.items() if q not in full and (
        'P438' in d or int(d['statements'][0]) != sum(
            len(v) for p, v in d.items() if p.startswith('P')))]
    full.update(client.entities(remaining))
    for q, entity in full.items():
        if int(data[q]['version'][0]) != entity['lastrevid']:
            raise ValueError(f'FactGrid changed revision during download of {q}. Refresh the cache.')
    return data, holdings, links, names, full
