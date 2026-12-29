"""Verify representative returned CDLI URLs and the targets of source redirects.

Only response headers are retained for media checks. Each HTTP attempt
shares the same crawl-delay lock as the catalogue and asset importers.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
from .robots import RobotFileParser
from .checkpoint import save_json

from .cdli_api import CDLI, ORIGIN, AGENT
from .cdli_media import media_url
from .cdli import artifact
from ..common import p_number, read


def sample_urls(linked):
    """Cover every returned file naming convention, never synthesize a file."""
    with gzip.open(linked/'files.json.gz') as f:
        graph = json.load(f)
    samples = {}
    for value in graph.values():
        native, = value['contentUrl']
        pid = re.search(r'/((?:P)\d{6,})[_.\/]', native)[1]
        url, _ = media_url(native,pid)
        family = url.replace(pid,'P')
        if pid in ('P109033','P100176') or family not in samples:
            samples[family] = url
    for value in samples.values():
        yield value
    for suffix in ('/artifacts/109033/reader/14630', '/artifacts/109033/reader/239010',
                   '/inscriptions/2274286/atf', '/inscriptions/2274286',
                   '/artifacts/109033/history/atf', '/artifacts/109033/history/artifact'):
        yield ORIGIN + suffix


def check(client, urls):
    import requests
    path, _ = client.get('robots', ORIGIN+'/robots.txt','text/plain')
    robots = RobotFileParser()
    with gzip.open(path, 'rt') as f:
        robots.parse(f.read().splitlines())
    for url in dict.fromkeys(urls):
        if not url.startswith(ORIGIN+'/'):
            raise ValueError(f'Unexpected URL {url}')
        name = 'checked-'+hashlib.sha256(url.encode()).hexdigest()[:16]+'.json'
        path = client.cache/name
        if path.exists():
            if json.loads(path.read_bytes())['url'] != url:
                raise ValueError(f'Cache collision at {path}')
            continue
        if not all(robots.can_fetch(bot,url) for bot in (AGENT,'ChatGPT-User','GPTBot')):
            print('Excluded by robots',url)
            continue
        client.throttle()
        with requests.get(url, headers={'User-Agent':AGENT}, stream=True, allow_redirects=False,
                          timeout=(20,90)) as response:
            r = response.headers
            info = dict(url=url,status=response.status_code,date=r.get('Date'),type=r.get('Content-Type'),
                        size=r.get('Content-Length'),location=r.get('Location'))
            if response.status_code in (403,429):
                raise ValueError(f'Access limited for {url}')
            if response.status_code < 500:
                save_json(path, info)
            print(info,flush=True)


def check_redirects(client):
    for path in sorted(client.cache.glob('gap-P*.json')):
        item = json.loads(path.read_bytes())
        if not item.get('target'):
            continue
        target = item['target']
        file, _ = client.get('destination-'+target, artifact(target))
        record, = read(file)
        if p_number(record['id']) != target:
            raise ValueError(f'Unexpected redirect target for {path}')
        print(item['source_id'], target, record['designation'], record.get('museum_no'), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--linked', type=Path)
    parser.add_argument('--redirects', action='store_true')
    args = parser.parse_args()
    client = CDLI(args.cache)
    if args.redirects:
        check_redirects(client)
    if args.linked:
        check(client, sample_urls(args.linked))
