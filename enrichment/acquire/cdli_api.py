"""Small, restartable reader for the CDLI content-negotiated bulk interfaces.

Uses a single serial queue. Concurrent processes should share one cache.
The body and selected public headers are stored separately. No cookies saved.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import parse_qs, urljoin, urlsplit

if __package__:
    from .checkpoint import save_json
else:
    from checkpoint import save_json

ORIGIN = "https://cdli.earth"
ACCEPT = "application/x-ndjson"
SEARCH = ORIGIN + "/search?period=Ur%20III&provenience=Girsu&limit=10000"
AGENT = "GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)"


def describe(path, url, mime, date, links):
    digest = hashlib.sha256()
    n = 0
    size = 0
    with gzip.open(path, 'rb') as f:
        for line in f:
            if mime == ACCEPT and line.strip():
                if not isinstance(json.loads(line), dict):
                    raise ValueError(f"{url}: expected NDJSON objects")
                n += 1
            size += len(line)
            digest.update(line)
    if not size:
        raise ValueError(f"{url}: empty response")
    return dict(url=url, mime=mime, date=date, links=links, bytes=size,
                sha256=digest.hexdigest(), **({"rows": n} if mime == ACCEPT else {}))


def parse_links(header):
    return {rel: url for url, rel in re.findall(r'<([^>]+)>;\s*rel="([^"]+)"', header)}


def page_number(url):
    return int(parse_qs(urlsplit(url).query).get('page', ['1'])[0])


class CDLI:
    def __init__(self, cache):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)

    def throttle(self):
        # The project's robots.txt specifies a 60-second crawl delay.
        import fcntl
        with (self.cache / 'last').open('a+') as stamp:
            fcntl.flock(stamp, fcntl.LOCK_EX)
            stamp.seek(0)
            raw = stamp.read()
            try:
                last = float(raw)
            except ValueError:
                # An interrupted stamp cannot shorten the delay.
                last = os.fstat(stamp.fileno()).st_mtime
            time.sleep(max(0, last + 62 - time.time()))
            stamp.seek(0)
            stamp.truncate()
            stamp.write(str(time.time()))
            stamp.flush()
            os.fsync(stamp.fileno())

    def get(self, name, url, mime=ACCEPT):
        if not re.fullmatch(r'[A-Za-z0-9._-]+', name) or not url.startswith(ORIGIN + '/'):
            raise ValueError(f"Unexpected origin for {url}")
        body = self.cache / (name + '.gz')
        info = self.cache / (name + '.json')
        if info.exists() and body.exists():
            data = json.loads(info.read_bytes())
            if (data['url'], data['mime']) != (url, mime):
                raise ValueError(f"Cache collision at {info}, start a new snapshot")
            with gzip.open(body, 'rb') as f:
                if hashlib.file_digest(f, 'sha256').hexdigest() != data['sha256']:
                    raise ValueError(f"Damaged cached response {body}")
            return body, data
        import requests
        partial = body.with_suffix(".partial")
        requested = url
        redirects = []
        for attempt in range(4):
            self.throttle()
            print(time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), url, mime, flush=True)
            try:
                with requests.get(url, headers={'Accept': mime, 'User-Agent': AGENT},
                                  allow_redirects=False, stream=True, timeout=(25, 300)) as res:
                    if res.is_redirect:
                        url = urljoin(url, res.headers['Location'])
                        if not url.startswith(ORIGIN + '/') or attempt == 3:
                            raise ValueError(f"Unexpected redirect from {requested} to {url}")
                        redirects.append(url)
                        continue
                    if res.status_code in (429, 502, 503, 504) and attempt < 3:
                        delay = res.headers.get('Retry-After', '')
                        time.sleep(max(62 * 2**attempt, int(delay) if delay.isdigit() else 0))
                        continue
                    res.raise_for_status()
                    content_type = res.headers.get('Content-Type', '').split(';')[0]
                    if res.status_code != 200 or content_type != mime:
                        raise ValueError(f"{url}: unexpected {res.status_code} {content_type}")
                    with partial.open('wb') as raw, gzip.GzipFile(
                            filename='', fileobj=raw, mode='wb', compresslevel=3, mtime=0) as f:
                        for chunk in res.iter_content(128 * 1024):
                            f.write(chunk)
                    meta = describe(partial, requested, mime, res.headers.get('Date'),
                                    parse_links(res.headers.get('Link', '')))
                    if redirects:
                        meta['redirects'] = redirects
                    partial.replace(body)
                    save_json(info, meta)
                    print(name, meta['bytes'], meta.get('rows', ''), flush=True)
                    return body, meta
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt == 3:
                    raise
                time.sleep(62 * 2**attempt)

    def pages(self, label, url=SEARCH, mime=ACCEPT):
        """Follow actual Link headers, including the opaque search_after cursor."""
        number = 1
        while url:
            if page_number(url) != number:
                raise ValueError(f"Non-consecutive page {url}")
            body, meta = self.get(f'{label}-{number:04d}', url, mime)
            links = meta['links']
            if 'last' in links and page_number(links['last']) > number and 'next' not in links:
                raise ValueError(f"Incomplete pagination at {url}")
            yield body, meta
            url = links.get('next')
            number += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--label', default='girsu')
    parser.add_argument('--url', default=SEARCH)
    parser.add_argument('--mime', default=ACCEPT)
    parser.add_argument('--single', action='store_true')
    args = parser.parse_args()
    client = CDLI(args.cache)
    if args.single:
        client.get(args.label, args.url, args.mime)
    else:
        for _, meta in client.pages(args.label, args.url, args.mime):
            print(meta['sha256'], meta.get('rows', ''))


if __name__ == '__main__':
    main()
