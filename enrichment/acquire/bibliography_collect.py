"""Look up bibliography records. No record link is asserted by this step."""
from __future__ import annotations

import argparse
from collections import Counter
import datetime
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import time
import unicodedata
import urllib.parse
from xml.etree import ElementTree as ET

from enrichment.common import ROOT, compact, encode, read
from enrichment.acquire.robots import RobotFileParser

AGENT = 'GirsuCatalogue/1.0 (+https://github.com/caiusdfolkerts/girsu)'
BASE = {
    'gvk': 'https://sru.k10plus.de/gvk!levels=0',
    'k10plus': 'https://sru.k10plus.de/opac-de-627!levels=0',
    'openalex': 'https://api.openalex.org/works',
    'crossref': 'https://api.crossref.org/works',
    'bnf': 'https://catalogue.bnf.fr/api/SRU',
}
MARC = '{http://www.loc.gov/MARC21/slim}'
KEY = re.compile(r'bdtns:(B[0-9]{6})\b')
YEAR = re.compile(r'(?<!\d)(?:18|19|20)[0-9]{2}(?!\d)')


def citations(path, bdtns_cache=None):
    """Accept the scoped works file, or extract cited numbers from tablet rows."""
    works = {}
    counts = Counter()
    for row in read(path):
        counts.update(set(KEY.findall(str(row))))
        for publication in ([row] if 'key' in row else row.get('publications', [])):
            key = KEY.fullmatch(publication.get('key', ''))
            ref = publication.get('citation')
            if key and ref and works.setdefault(key[1], ref) != ref:
                raise ValueError(f'Inconsistent BDTNS citation {key[1]}')
    if bdtns_cache and counts.keys() - works.keys():
        from .bdtns import Works
        index = Works(bdtns_cache).catalogue
        for key in counts.keys() - works.keys():
            if key in index:
                works[key] = index[key]
    return {k: works[k] for k, _ in counts.most_common() if k in works}


def plain(value):
    clean = unicodedata.normalize('NFKD', value.casefold()).translate(
        str.maketrans({'ı': 'i', 'ø': 'o', 'æ': 'ae', 'œ': 'oe'}))
    return ' '.join(re.findall(r'[^\W_]+', ''.join(
        c for c in clean if not unicodedata.combining(c))))


def parse(ref):
    """Heuristics for queries. Retain the full BDTNS citation for verification."""
    text = unicodedata.normalize('NFC', ref).translate(
        str.maketrans('“”„«»', '"""""')).replace('Witzig. S.,', 'Witzig, S.,')
    family = text.split(', ')[0]
    article = re.search(r'[,;] "(.*?)",?\s+(?=[^,])', text)
    if article and '", ' in text[article.start()+3:]:
        start = article.start() + 3
        end = text.index('", ', start)
        title = text[start:end]
        rest = text[end+3:]
        host = re.split(r'\(eds?\.\),? ', rest, maxsplit=1)
        book = host[-1].split(', ')[0] if len(host) == 2 else ''
    else:
        text = re.sub(r'^(?:(?:and )?[^,]{1,48}, (?:[A-Za-zŠĞČÜŠŽ\.\-]{1,14}\.)'
                      r'(?: (?:de|von|van|DeJ\.|\([^)]+\)))?\s*, )+', '', text)
        text = re.sub(r'^(?:Anonymous|A\. Falkenstein), ', '', text)
        title, _, rest = text.partition(', ')
        book = ''
        if title in ('G. Reisner', 'Cuneiform Texts from Babylonian Tablets',
                     'Catalogue des cylindres orientaux', 'Sacred Foods. Bread',
                     'Le temps des rois d\'Ur'):
            title += ', ' + rest.split(', ')[0]
        if title in ('Époque Présargonique', 'Epics', 'Babylonia', 'Religion'):
            title += ', ' + ', '.join(rest.split(', ')[:2])
    years = YEAR.findall(rest)
    return dict(title=title, family=family, year=years[-1] if years else '',
                host=book, rest=rest, article=bool(article))


STOP = set('der die und das des den zur von mit aus und eine ein einer fur im et des les du que de'
           ' and from the for with some under dans pour sous sur aux par del dei una con'.split())


def gvk_query(title, family, year):
    words = [x for x in plain(title).split() if len(x) > 2 and x not in STOP][:12]
    tokens = sorted(dict.fromkeys(words), key=lambda x: -len(x))[:4]
    if not tokens:
        return None
    q = 'pica.tit="' + ' '.join(tokens) + '"'
    if (len(tokens) == 1 or len(''.join(tokens)) < 14) and family:
        q = '(' + q + ' and pica.all="' + plain(family) + '")'
    elif len(tokens) == 1 and year:
        q = '(' + q + ' and pica.jah="' + year + '")'
    return q


def title_phrase(title):
    words = plain(title).split()
    if len(words) < 3 or len(title) < 15:
        return None
    return '"' + ' '.join(words[:10]) + '"'


def queries(source, works, hosts=False):
    for k, ref in works.items():
        doc = parse(ref)
        if 'unpubl. ms.' in ref:
            continue
        if hosts:
            if not doc['host']:
                continue
            doc.update(title=doc['host'], family='')
        if source in ('gvk', 'k10plus'):
            term = gvk_query(doc['title'], doc['family'], doc['year'])
            if term and doc['year'] and (hosts or len(term) < 30 or
                       'babylonian cuneiform tablets texts' in term):
                term = '(' + term + ' and pica.jah="' + doc['year'] + '")'
        elif source == 'openalex':
            term = title_phrase(doc['title'])
        elif source == 'bnf':
            tokens = [x for x in plain(doc['title']).split() if len(x) > 2 and x not in STOP]
            if len(tokens) < 2:
                continue
            term = 'bib.title all "' + ' '.join(sorted(tokens, key=lambda x: -len(x))[:4]) + '"'
        else:
            term = ' '.join((doc['title'], doc['family'], doc['year'])).strip()
        if term:
            yield k, term


def parameters(source, terms):
    if source in ('gvk', 'k10plus'):
        return dict(operation='searchRetrieve', version='1.1', recordSchema='marcxml',
                    maximumRecords=50, query=' or '.join(terms))
    if source == 'openalex':
        return {'filter': 'title.search:' + ' OR '.join(terms), 'per_page': 100,
                'select': 'id,title,doi,type,authorships,biblio,publication_year,primary_location'}
    if source == 'bnf':
        return dict(operation='searchRetrieve', version='1.2', maximumRecords=50,
                    query=' or '.join('(' + term + ')' for term in terms))
    if source == 'crossref':
        return {'query.bibliographic': terms[0], 'rows': 6,
                'select': 'DOI,title,subtitle,author,editor,container-title,volume,issue,page,'
                          'published,published-print,ISBN,ISSN,type,publisher,URL'}
    raise ValueError(source)


def subfields(record, tags, codes):
    for entry in record.findall(MARC + 'datafield'):
        if entry.get('tag') not in tags.split():
            continue
        for field in entry.findall(MARC + 'subfield'):
            if field.get('code') in codes and field.text:
                yield ' '.join(field.text.split())


def marc(record):
    def values(tags, codes):
        return list(subfields(record, tags, codes))

    def control(tag):
        return record.findtext(f"{MARC}controlfield[@tag='{tag}']", '')

    doi = []
    for field in record.findall(f"{MARC}datafield[@tag='024']"):
        if field.findtext(f"{MARC}subfield[@code='2']") == 'doi':
            doi.append(field.findtext(f"{MARC}subfield[@code='a']"))
    oclc = [v[7:] for v in values('035', 'a') if re.fullmatch(r'\(OCoLC\)\d+', v)]
    isbn_statements = []
    for field in record.findall(f"{MARC}datafield[@tag='020']"):
        if field.findtext(f"{MARC}subfield[@code='a']") and field.findtext(f"{MARC}subfield[@code='q']"):
            isbn_statements.append(' '.join(s.text.strip() for s in field if s.text
                                             and s.get('code') in ('a', 'q')))
    names = values('100 700', 'a')
    level = record.findtext(MARC + 'leader', '')[7:8]
    serial = {}
    if level == 's':
        serial.update(issn=values('022', 'a'), numbering=values('362', 'a'),
                      zdb=[v[8:] for v in values('035', 'a')
                           if re.fullmatch(r'\(DE-600\)\d+-[0-9X]', v)])
    return compact(dict(
        registry='k10plus', id=control('001'), level=level,
        title=' '.join(values('245', 'abnp')),
        names=names, responsibility=' '.join(values('245', 'c')),
        year=control('008')[7:11], publisher=values('264 260', 'ab'),
        editions=values('250', 'a'), dates=values('264 260', 'c'),
        series=values('490', 'av'), container=values('773', 't'),
        parts=values('773', 'g'), isbn=values('020', 'a'),
        isbn_statements=isbn_statements,
        oclc=oclc, doi=doi, links=values('856', 'u'), **serial))


def bnf(record):
    """BnF UNIMARC. Preserve the ARK, source number and edition-specific qualifiers."""
    def fields(tags, codes):
        for field in record.findall('{*}datafield'):
            if field.get('tag') not in tags.split():
                continue
            s = ' '.join(sub.text.strip() for sub in field if sub.text and sub.get('code') in codes)
            if s:
                yield s

    def values(tags, codes):
        return list(fields(tags, codes))

    dates = values('210 214', 'd')
    year = YEAR.search(' '.join(dates))
    return compact(dict(
        registry='bnf', id=record.get('id', '').split('/')[-1],
        frbnf=record.findtext("{*}controlfield[@tag='001']"),
        title=' '.join(values('200', 'aehi')), level=record.findtext('{*}leader', '')[7:8],
        names=values('700 701 702', 'ab'), responsibility=' '.join(values('200', 'fg')),
        publisher=values('210 214', 'ac'), dates=dates,
        year=year.group() if year else None, editions=values('205', 'a'),
        series=values('225', 'aiv'), isbn=values('010', 'a'),
        isbn_statements=values('010', 'ab') if values('010', 'a') else None))


def crossref(item):
    def year(kind):
        return str(item.get(kind, {}).get('date-parts', [['']])[0][0])

    names = [', '.join(a.get(key, '') for key in ('family', 'given')).strip(', ')
             for a in item.get('author', []) + item.get('editor', [])]
    title = ' '.join(item.get('title', []) + item.get('subtitle', []))
    return compact(dict(
        registry='crossref', id=item['DOI'], level=item.get('type'),
        title=html.unescape(re.sub(r'<[^>]+>', '', title)),
        names=names, year=year('published-print') or year('published') or year('approved'),
        volume=item.get('volume'), issue=item.get('issue'), pages=item.get('page'),
        container=item.get('container-title'), publisher=[item['publisher']] if item.get('publisher') else None,
        isbn=item.get('ISBN'), doi=[item['DOI']], issn=item.get('ISSN'),
        nnt=[i for i in item.get('alternative-id', []) if item.get('type') == 'dissertation'
             and re.fullmatch(r'[0-9]{4}[0-9A-Z]{8}', i)
             and item.get('resource', {}).get('primary', {}).get('URL') == 'https://theses.fr/' + i]))


def openalex(item):
    location = item.get('primary_location') or {}
    container = location.get('source') or {}
    doi = (item.get('doi') or '').removeprefix('https://doi.org/')
    names = [a.get('raw_author_name') or a['author']['display_name']
             for a in item.get('authorships', [])]
    info = item['biblio']
    return compact(dict(
        registry='openalex', id=item['id'].rsplit('/', 1)[-1],
        level=item['type'], title=item.get('title'), names=names,
        year=str(item.get('publication_year') or ''), doi=[doi] if doi else None,
        container=[container['display_name']] if container.get('display_name') else None,
        pages='-'.join(str(info[x]) for x in ('first_page', 'last_page') if info[x]),
        volume=info.get('volume'), issue=info.get('issue'),
        links=[location['landing_page_url']] if location.get('landing_page_url') else None))


def extract(source, body):
    if source in ('gvk', 'k10plus', 'bnf'):
        response = ET.fromstring(body)
        for error in response.findall('.//{*}diagnostic'):
            raise ValueError(' '.join(error.itertext()))
        if source == 'bnf':
            items = [bnf(r) for r in response.findall('.//{*}recordData/{*}record')]
        else:
            items = [marc(r) for r in response.findall('.//' + MARC + 'record')]
        count = int(response.findtext('{*}numberOfRecords'))
    elif source == 'crossref':
        message = json.loads(body)['message']
        items = [crossref(m) for m in message['items']]
        count = message['total-results']
    elif source == 'openalex':
        data = json.loads(body)
        if data['meta'].get('timed_out'):
            raise ValueError('OpenAlex timed out')
        count = data['meta']['count']
        items = [openalex(m) for m in data['results']]
    else:
        raise ValueError(source)
    return count, items


def previous(cache, source):
    for path in sorted(cache.glob(f'{source}-*.json.gz')):
        yield json.loads(gzip.decompress(path.read_bytes()))


def api_session(endpoint):
    import requests
    session = requests.Session()
    session.headers['User-Agent'] = AGENT
    rules = session.get(urllib.parse.urljoin(endpoint, '/robots.txt'), timeout=30)
    robots = RobotFileParser()
    if rules.status_code != 404:
        rules.raise_for_status()
        robots.parse(rules.text.splitlines())
        if not robots.can_fetch(AGENT, endpoint):
            raise RuntimeError(f'Check access instructions for {endpoint}')
        session.girsu_robots = robots
    rate = robots.request_rate(AGENT)
    interval = max(robots.crawl_delay(AGENT) or 0, rate.seconds / rate.requests if rate else 0)
    return session, interval


def api_get(session, endpoint, params):
    """Apply the site's rules to the complete API path, including any query."""
    import requests
    address = requests.Request('GET', endpoint, params=params).prepare().url
    policy = getattr(session, 'girsu_robots', None)
    if policy and not policy.can_fetch(AGENT, address):
        raise RuntimeError(f'Check access instructions for {endpoint}')
    response = session.get(endpoint, params=params, timeout=40, allow_redirects=False)
    if 300 <= response.status_code < 400:
        raise RuntimeError(f'Review redirect for {endpoint}')
    return response


def acquire(cache, source, terms, limit=None):
    import requests
    cache.mkdir(parents=True, exist_ok=True)
    done = set(t for block in previous(cache, source) for t in block['terms'])
    queue = list(dict.fromkeys(t for _, t in terms if t not in done))
    if not queue:
        return
    endpoint = BASE[source]
    session, interval = api_session(endpoint)
    size = {'gvk': 5, 'k10plus': 5, 'openalex': 10, 'crossref': 1, 'bnf': 4}[source]
    delay = max(6.0 if source == 'bnf' else 4.0, interval)
    failures = 0
    print(source, len(queue), 'new terms', len(done), 'cached terms', flush=True)
    for i in range(0, len(queue), size):
        if limit is not None and i // size >= limit:
            break
        if shutil.disk_usage(cache).free < 450 * 1024**2:
            raise RuntimeError('Insufficient local free space')
        batch = queue[i:i + size]
        params = parameters(source, batch)
        time.sleep(delay)
        try:
            response = api_get(session, endpoint, params)
            if response.status_code in (401, 403, 429):
                wait = response.headers.get('Retry-After', 'not specified')
                raise SystemExit(f'Stopped {source} at {response.status_code}, Retry-After {wait}')
            response.raise_for_status()
            count, items = extract(source, response.content)
        except (ValueError, ET.ParseError, requests.RequestException) as exc:
            failures += 1
            print('Skipped', type(exc).__name__, str(exc)[:300], flush=True)
            if failures >= 3:
                raise
            time.sleep(20 * failures)
            continue
        failures = 0
        fetched = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        data = dict(terms=batch, url=response.url, fetched=fetched, count=count,
                    sha256=hashlib.sha256(response.content).hexdigest(), records=items)
        path = cache / f'{source}-{hashlib.sha256(encode(params)).hexdigest()[:20]}.json.gz'
        partial = path.with_suffix('.tmp')
        partial.write_bytes(gzip.compress(encode(data), mtime=0))
        partial.replace(path)
        credits = response.headers.get('X-RateLimit-Remaining')
        print(i, count, len(items), credits, flush=True)
        if source == 'openalex':
            if credits is None:
                print('Check current OpenAlex budget before more queries', flush=True)
                break
            if float(credits) <= 200:
                print('Stopping before shared OpenAlex budget exhaustion', flush=True)
                break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT / 'evidence/bdtns_works.jsonl.gz')
    parser.add_argument('--bdtns-cache', type=Path)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--source', choices=BASE, required=True)
    parser.add_argument('--hosts', action='store_true')
    parser.add_argument('--keys', type=Path, help='only these B numbers, one per line')
    parser.add_argument('--limit', type=int, help='maximum new HTTP queries')
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    works = citations(args.input, args.bdtns_cache)
    if args.keys:
        keys = set(args.keys.read_text(encoding='utf-8').split())
        works = {k: v for k, v in works.items() if k in keys}
    terms = queries(args.source, works, args.hosts)
    if args.fetch:
        acquire(args.cache, args.source, terms, args.limit)
    else:
        for key, term in terms:
            print(key, term)


if __name__ == '__main__':
    main()
