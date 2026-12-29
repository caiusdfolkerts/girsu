"""Resumable public DataCite and research repository metadata snapshots."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import time
from urllib.parse import urlsplit, parse_qs

from .cdli_api import AGENT

BASE = 'https://api.datacite.org/dois'
QUERIES = {
    'hstablets': ('titles.title:"Cuneiform Tablet HS" AND prefix:10.11588', 1000),
    'fdr3d': ('(tablets OR tablet OR cuneiform) AND prefix:10.25592', 150),
    'allgirsu': ('(Girsu OR Tello) AND (Tablets OR cuneiform OR Hilprecht OR Keilschrift OR Tontafel)', 1000),
    'ut23': ('("1599-23" OR "1599 23") AND (cuneiform OR Inscriptifact OR tablet OR Ur)', 1000),
    'uscremaining': ('prefix:10.25549 AND ("Ur III" OR "Girsu" OR "Drehem") AND NOT titles.title:'
                     '("UT 1599-23" OR "UT 1599-29" OR "UT 1599-3")', 1000),
    'pmentions': ('(descriptions.description:CDLI OR descriptions.description:bdtns) AND '
                  '(descriptions.description:"Ur III" OR descriptions.description:"Ur 3" OR descriptions.description:"Girsu")', 500),
    'ur3zen': ('prefix:10.5281 AND ("Ur III" OR "Girsu" OR "Lagash" OR "BDTNS")', 1000),
    'othermodels': ('("cuneiform" OR "keilschrift") AND (3D OR Model OR photogrammetry OR Sketchfab)'
                    ' AND NOT prefix:10.25549 AND NOT prefix:10.11588', 1000),
    'usccdli': ('prefix:10.25549 AND descriptions.description:CDLI AND (tablets OR tablet OR Cuneiform)', 1000),
    'thirdparty': ('descriptions.description:CDLI AND (tablets OR tablet OR Cuneiform) '
                   'AND NOT prefix:10.11588 AND NOT prefix:10.5281 AND NOT prefix:10.25549', 1000),
}


def fetch(cache, name, url, *, delay=7, limit=32_000_000):
    """Check cache identity before reading. Record access date and URL without cookies."""
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.netloc not in {
            'api.datacite.org','zenodo.org','www.fdr.uni-hamburg.de','api.crossref.org'}:
        raise ValueError(f'Unexpected host at {url}')
    body, headers = cache/(name+'.gz'), cache/(name+'.txt')
    if body.is_file() and headers.is_file():
        prior = urlsplit(headers.read_text().splitlines()[0])
        if prior.path != parts.path or prior.netloc != parts.netloc or parse_qs(prior.query) != parse_qs(parts.query):
            raise ValueError(f'Cache collision for {body}. Choose a new cache directory.')
        return gzip.decompress(body.read_bytes())
    import requests
    for attempt in range(4):
        time.sleep(delay * (3 ** attempt))
        try:
            with requests.get(url, timeout=(30, 180), allow_redirects=False, stream=True,
                              headers={'User-Agent': AGENT}) as r:
                if r.status_code == 429:
                    seconds = r.headers.get('Retry-After', '')
                    time.sleep(max(int(seconds) if seconds.isdigit() else 0, 90))
                if r.status_code != 200:
                    if r.status_code in (429, 500, 502, 503, 504) and attempt<3:
                        continue
                    raise ValueError(f'{name} HTTP {r.status_code}')
                data = bytearray()
                for block in r.iter_content(64*1024):
                    data.extend(block)
                    if len(data) > limit:
                        raise ValueError(f'Unexpectedly large response at {url}')
                if parts.netloc == 'api.datacite.org' and 'data' not in json.loads(data):
                    raise ValueError('DataCite returned no data section')
                partial = body.with_suffix('.partial')
                partial.write_bytes(gzip.compress(bytes(data), 5, mtime=0))
                partial.replace(body)
                headers.write_text(r.url+'\n'+r.headers.get('Date', '')+'\n')
                return bytes(data)
        except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
            if attempt == 3:
                raise


def pages(cache, name, refresh=False):
    from urllib.parse import urlencode
    query, size = QUERIES[name]
    params = {'query':query, 'page[size]':size}
    if name == 'usccdli':
        params['page[cursor]'] = 1
    url = BASE+'?'+urlencode(params)
    page = 1
    seen = set()
    while url:
        if not url.startswith(BASE+'?') or url in seen:
            raise ValueError('Malformed DataCite continuation link')
        seen.add(url)
        key = name if page==1 else name+str(page)
        if refresh:
            payload = fetch(cache, key, url)
        else:
            payload = gzip.decompress((cache/(key+'.gz')).read_bytes())
        meta = (cache/(key+'.txt')).read_text().splitlines()
        data = json.loads(payload)
        yield data['data'], dict(query=name, url=meta[0], date=meta[1] if len(meta)>1 else None,
                                 total=data['meta']['total'], rows=len(data['data']),
                                 sha256=hashlib.sha256(payload).hexdigest())
        url = data.get('links', {}).get('next')
        page += 1


def acquire(cache, groups):
    cache.mkdir(parents=True, exist_ok=True)
    for name in groups:
        keys = set()
        for rows, meta in pages(cache, name, refresh=True):
            keys.update(r['id'] for r in rows)
            print(name, len(keys), '/', meta['total'], flush=True)
        if len(keys) != meta['total']:
            print('Drift or duplicate responses:', name, meta['total'] - len(keys))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--sources', nargs='+', choices=QUERIES, default=list(QUERIES))
    args = parser.parse_args()
    acquire(args.cache, args.sources)
