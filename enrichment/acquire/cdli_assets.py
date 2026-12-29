"""Retrieve only CDLI asset index pages that can intersect the selected P IDs.

The official index currently caps each response at 100 objects and orders
it by artifact_id, not asset ID. Probe a gap only if a requested P number
could be in it. The inclusive bounds retain records split over page edges.
Validate monotonicity on every page and between pages before claiming coverage.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
import gzip
import heapq
import json
from pathlib import Path

if __package__:
    from .cdli_api import CDLI, ORIGIN, page_number
else:
    from cdli_api import CDLI, ORIGIN, page_number


def visit(targets, get_page, last, *, stop=lambda: False, priority=()):
    """Resolve missing files first, then the largest remaining sets."""
    ranges = []
    observed = {}
    targets = sorted(set(targets))
    priority = sorted(set(priority).intersection(targets))

    def schedule(left, right, low, high):
        n = bisect_right(targets, high) - bisect_left(targets, low)
        if n and right >= left:
            needed = bisect_right(priority, high) - bisect_left(priority, low)
            heapq.heappush(ranges, (-(needed * (len(targets) + 1) + n), left, right, low, high))

    if not targets:
        return {}, []
    schedule(1, last, 0, 10**12)
    while ranges and not stop():
        _, left, right, low, high = heapq.heappop(ranges)
        page = (left + right) // 2
        keys = get_page(page)
        if not keys or keys != sorted(keys) or not low <= keys[0] <= keys[-1] <= high:
            raise ValueError(f'Asset ordering changed at page {page}. Use a fresh cache.')
        observed[page] = (keys[0], keys[-1])
        schedule(left, page-1, low, keys[0])
        schedule(page+1, right, keys[-1], high)
    return observed, sorted([low, high] for _, _, _, low, high in ranges)


def acquire(cache, ids, until=None, priority=()):
    client = CDLI(cache)
    initial = ORIGIN + '/artifact-assets?limit=10000'
    _, meta = client.get('asset-0001', initial)
    last = page_number(meta['links']['last'])
    normal = meta['links']['current'].rsplit('page=', 1)[0] + 'page='
    counts = {}

    def fetch(page):
        url = initial if page == 1 else normal + str(page)
        path, info = client.get(f'asset-{page:04d}', url)
        links = info['links']
        if page_number(links['current']) != page:
            raise ValueError(f'Unexpected asset page for {page}')
        # Only page one is guaranteed to report the total.
        if ('last' in links and page_number(links['last']) != last) or (
                (page < last) != ('next' in links)):
            raise ValueError('Asset page count changed. Start a fresh cache.')
        with gzip.open(path) as f:
            numbers = [json.loads(row)['artifact_id'] for row in f]
        counts[page] = sum(i in ids for i in numbers)
        print(f'{len(counts)} index pages, {sum(counts.values())} assets in scope', flush=True)
        return numbers

    def stop():
        return (cache/'pause-assets').exists() or (
            until is not None and datetime.now(timezone.utc) >= until)

    observed, pending = visit(ids, fetch, last, stop=stop, priority=priority)
    result = {'pages': len(observed), 'assets': sum(counts.values()),
              'last': last, 'observed': observed, 'pending': pending}
    (cache/'asset-index.json').write_text(json.dumps(result, sort_keys=True)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ids', required=True, type=Path)
    parser.add_argument('--cache', required=True, type=Path)
    parser.add_argument('--until', type=datetime.fromisoformat, help='optional ISO datetime with timezone')
    parser.add_argument('--prioritize', type=Path,
                        help='cdli_media.jsonl.gz with unlocated_indexed_asset warnings')
    args = parser.parse_args()
    ids = {int(p[1:]) for p in args.ids.read_text().split()}
    priority = set()
    if args.prioritize:
        with gzip.open(args.prioritize) as stream:
            for record in map(json.loads, stream):
                if any(i['kind'] == 'unlocated_indexed_asset' for i in record.get('issues', [])):
                    priority.add(int(record['source_id'][1:]))
    acquire(args.cache, ids, args.until, priority)
