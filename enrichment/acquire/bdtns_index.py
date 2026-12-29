"""Public Girsu provenance results as an independent lookup index."""
import argparse
import gzip
import json
from pathlib import Path
import re
import time
import shutil
from lxml import html

if __package__:
    from .bdtns import BASE, session, mapping, inventory, museum_index
    from .checkpoint import save
else:
    from bdtns import BASE, session, mapping, inventory, museum_index
    from checkpoint import save


QUERY = ('principal.php?numMuseo=&numBDTS=&numCDLI=&procedencia=Ĝirsu&sello=TODOS&'
         'fechaPub=&datacion=&abreviatura=&autor=&propietario=&tipoobjeto=TODOS&'
         'tipotexto=TODOS&lexema_sello=&tipoperiodo=TODOS&tipolenguaje=TODOS&orden=')


def parse(data):
    page = html.fromstring(data.decode('utf-8', 'replace'))
    text = ' '.join(page.text_content().split())
    start, stop, total = map(int, re.search(r'Texts from (\d+) to (\d+) out of (\d+) found', text).groups())
    rows = []
    for a in page.xpath('//a[contains(@href,"resultado_bibliografia.php?id_bdts=")]'):
        bid = a.get('href').split('=')[-1]
        cells = [' '.join(t.text_content().split()) for t in a.xpath('ancestor::tr[1]/td')]
        if len(cells) != 7:
            raise ValueError((bid, cells[2:]))
        pids = sorted(set(re.findall(r'(?:CDLI|ePSD2) (P[0-9]{6})\b', cells[1])))
        rows.append([bid, pids, cells[5]])
    stop = min(total, stop)
    if len(rows) != stop-start+1:
        raise ValueError(('incomplete page',start,stop,total,len(rows)))
    return start, stop, total, rows


def wait_for_space(folder):
    folder.mkdir(parents=True, exist_ok=True)
    while shutil.disk_usage(folder).free < 450 * 1024**2:
        print('waiting for free disk space', flush=True)
        time.sleep(120)


def fetch(cache, delay=3, ids=None):
    museums = museum_index(ids) if ids else {}
    import requests
    s = session()
    def get(path):
        # Keep the search session alive across brief network failures.
        for attempt in range(4):
            time.sleep(delay * 2**attempt)
            try:
                r = s.get(BASE + path, timeout=90)
                r.raise_for_status()
                return r.content
            except requests.exceptions.SSLError:
                raise
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt == 3:
                    raise
                print('Transient disconnect, retrying', path, flush=True)
    get(QUERY.replace('Ĝirsu', 'TODOS') if ids else QUERY)
    first, last, total, rows = parse(get('columna1.php?lexema_sello=&lexema='))
    if first != 1 or last != 100:
        raise ValueError('Unexpected first page')
    cache.mkdir(parents=True, exist_ok=True)
    found = {}
    for start in range(1, total+1, 100):
        p = cache / ('page-%06d.json.gz' % start)
        if p.exists():
            page = json.loads(gzip.decompress(p.read_bytes()))
        elif start == 1:
            page = [first, last, total, rows]
        else:
            page = parse(get('columna1.php?bloque=0&ir_a=%d' % start))
        if list(page[:3]) != [start, min(total, start+99), total]:
            raise ValueError('Results have changed. Refresh cache in an empty directory.')
        if not p.exists():
            if ids:
                # The wider browse is solely a reverse lookup for this corpus.
                kept = [v for v in page[-1] if any(pid in ids for pid in v[1])
                        or (not v[1] and len(museums.get(inventory(v[2]), []))==1)]
                page = list(page[:3]) + [kept]
            wait_for_space(cache)
            save(p, gzip.compress(json.dumps(page).encode(), mtime=0))
        for bid, pids, museum in page[-1]:
            if bid in found:
                raise ValueError('duplicate index entry ' + bid)
            found[bid] = pids, museum
        print(page[1], '/', total, len(found), 'retained', flush=True)
    return found


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--delay', type=float, default=3)
    parser.add_argument('--all-for', type=Path, help='Browse all proveniences and retain only CDLI corpus hits')
    args = parser.parse_args()
    wait_for_space(args.cache)
    if args.all_for:
        fetch(args.cache/'reverse', max(5, args.delay), mapping(args.all_for)[0])
    else:
        fetch(args.cache/'index', max(3, args.delay))
