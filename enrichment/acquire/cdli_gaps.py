"""Recheck missing IDs and record CDLI's explicit retirement redirects.

The target of a redirect is evidence for an identifier change, and must
not be used to replace a Girsu source or transfer its inscriptions.
"""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin

if __package__:
    from .cdli_api import AGENT, CDLI, ORIGIN, SEARCH
    from .checkpoint import save_json
else:
    from cdli_api import AGENT, CDLI, ORIGIN, SEARCH
    from checkpoint import save_json


def verified_redirects(folder, inside):
    """Only direct CDLI responses from outside to inside the source population."""
    path = folder / 'cdli_targets.json' if folder else None
    if not path or not path.is_file():
        return
    for pid, row in json.loads(path.read_bytes())['targets'].items():
        check = row.get('record_check', {})
        target = check.get('target')
        if pid in inside or target not in inside or check.get('status') not in (301, 302, 307, 308):
            continue
        if (not re.fullmatch(r'P[0-9]{6}', pid) or check.get('source_id') != pid
                or check.get('url') != f'{ORIGIN}/artifacts/{int(pid[1:])}'
                or check.get('location', '').rstrip('/') != f'{ORIGIN}/artifacts/{int(target[1:])}'):
            raise ValueError(f'Inconsistent CDLI redirect receipt for {pid}')
        yield pid, target, check


def inspect(client, pid):
    """Recheck a transient disconnect with backoff and the shared request interval."""
    import requests
    for attempt in range(3):
        try:
            return _inspect(client, pid)
        except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
            if attempt == 2:
                raise
            time.sleep(62 * 2**attempt)


def _inspect(client, pid):
    import requests
    url = f'{ORIGIN}/artifacts/{int(pid[1:])}'
    path = client.cache / f'gap-{pid}.json'
    if path.exists():
        return json.loads(path.read_bytes())
    client.throttle()
    with requests.get(url, headers={'User-Agent': AGENT, 'Accept': 'text/html'},
                      timeout=(30, 180), allow_redirects=False) as response:
        row = dict(source_id=pid, url=url, status=response.status_code,
                   date=response.headers.get('Date'))
        if response.headers.get('Location'):
            location = urljoin(url, response.headers['Location'])
            row['location'] = location
            match = re.fullmatch(re.escape(ORIGIN)+r'/artifacts/(\d+)/?', location)
            if match:
                row['target'] = f'P{int(match[1]):06d}'
        if response.status_code == 200:
            heading = re.search(r'<h1[^>]*>(.*?)</h1>', response.text, re.S)
            if heading:
                row['heading'] = re.sub('<[^>]+>', '', heading[1]).strip()
        if response.status_code in (200, 301, 302, 307, 308, 404, 410):
            save_json(path, row)
        else:
            response.raise_for_status()
        return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True, type=Path)
    parser.add_argument('--ids', required=True, type=Path)
    parser.add_argument('--facets', action='store_true')
    args = parser.parse_args()
    client = CDLI(args.cache)
    missing = set(args.ids.read_text().split())
    for path, _ in client.pages('girsu', SEARCH):
        with gzip.open(path) as f:
            for line in f:
                missing.discard(f"P{json.loads(line)['id']:06d}")
    for pid in sorted(missing, reverse=True):
        if (args.cache/('current-'+pid+'.gz')).exists():
            continue
        row = inspect(client, pid)
        print(row, flush=True)
        if row.get('status') == 200:
            client.get('current-'+pid, row['url'])
    if args.facets:
        for kind in ('photo','lineart','vcmodels','pdf','rti'):
            url = SEARCH.replace('&limit=', f'&f%5Basset_type%5D%5B%5D={kind}&limit=')
            try:
                for _, meta in client.pages('facet-'+kind, url, 'text/csv'):
                    print(kind, meta['bytes'], flush=True)
            except ValueError as exc:
                print(kind, exc, flush=True)


if __name__ == '__main__':
    main()
