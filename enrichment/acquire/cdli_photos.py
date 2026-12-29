"""Read the current CDLI image URLs absent from the older linked-data graph.

The search's photo facet confirms membership but does not state a file URL.
Use the catalogue page's canonical preview and linked reader together. Do not
derive filenames from inventory numbers, conventions, or nearby records.
"""
from __future__ import annotations

import argparse
import gzip
from pathlib import Path
import re
from urllib.parse import urljoin

from .cdli_api import CDLI, ORIGIN
from .cdli import artifact
from .cdli_media import facet_ids, media_url
from ..common import ROOT, compact, read, write


def pending(cache, evidence):
    ids, known = set(), set()
    for row in read(evidence / 'cdli_media.jsonl.gz'):
        pid = row['source_id']
        ids.add(pid)
        if any('rdf' in obj.get('metadata_sources', ()) and obj['kind'] == 'photo'
               for obj in row.get('resources', ())):
            known.add(pid)
    return facet_ids(cache, ids)['photo'] - known


def preview_links(body, pid):
    from lxml import html
    doc = html.fromstring(body)
    canonical = doc.xpath('//meta[@property="og:url"]/@content')
    if canonical and canonical != [artifact(pid)]:
        raise ValueError(f'Unexpected CDLI canonical URI on {pid}: {canonical}')
    previews = doc.xpath('//meta[@property="og:image"]/@content')
    out = []
    for thumb in doc.xpath('//*[@id="artifact-media-carousel"]//a[@href]//img[@src]'):
        src = thumb.get('src')
        if not src.startswith('/dl/tn_photo/'):
            continue
        reader, = thumb.xpath('ancestor::a[1]/@href')
        route = re.fullmatch(r'/artifacts/' + str(int(pid[1:])) + r'/reader/([0-9]+)', reader)
        if not route or not re.fullmatch(r'/dl/tn_photo/'+pid+r'(?:_[A-Za-z0-9_-]+)?\.\w+', src):
            raise ValueError(f'Check CDLI thumbnail and reader on {pid}')
        matches = [u for u in previews if u.rsplit('/',1)[1] == src.rsplit('/',1)[1]]
        link = None
        if len(matches) == 1:
            link, kind = media_url(urljoin(ORIGIN, matches[0]), pid)
            if kind != 'photo':
                raise ValueError(f'Unexpected thumbnail type for {pid}')
        out.append(compact(dict(asset_id=int(route[1]), thumbnail=ORIGIN+src,
                                reader=ORIGIN+reader, url=link)))
    return out


def collect(cache, directory, fetch):
    client = CDLI(cache)
    for pid in sorted(pending(cache, directory)):
        name = 'page-' + pid
        path = cache / (name + '.gz')
        if not path.exists() and (not fetch or (cache/'pause-pages').exists()):
            continue
        path, receipt = client.get(name, artifact(pid), 'text/html')
        try:
            images = preview_links(gzip.decompress(path.read_bytes()), pid)
        except ValueError as exc:
            print('Inspect', pid, exc, flush=True)
            continue
        yield dict(source_id=pid, images=images, receipt=receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    evidence = ROOT / 'evidence'
    records = list(collect(args.cache, evidence, args.fetch))
    if records:
        print(write(ROOT/'inputs/cdli_photos.jsonl.gz', records), 'catalogue pages')
        print(sum('url' in i for r in records for i in r['images']), 'full URLs')


if __name__ == '__main__':
    main()
