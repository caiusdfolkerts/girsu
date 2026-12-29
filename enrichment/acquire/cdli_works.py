"""Resolve CDLI works against the publication API and its earlier RDF BibTeX export."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import quote

from .cdli import qualify_title
from .cdli_api import ACCEPT, AGENT, CDLI, ORIGIN, page_number
from .checkpoint import save_json
from .robots import RobotFileParser
from .cdli_inputs import snapshots
from ..common import ROOT, compact, p_number, read, write

PUB_URL = ORIGIN+'/publications?limit=10000'
BIB = ('designation','bibtexkey','year','title','book_title','publisher','volume','series',
       'number','pages','journal_id','address','note','school','chapter','institution',
       'month','edition','how_published','entry_type_id','organization')
RDF_FIELDS = {'Key':'bibtexkey', 'Year':'year', 'Title':'title', 'Booktitle':'book_title',
              'Publisher':'publisher', 'Volume':'volume', 'Series':'series', 'Pages':'pages',
              'Number':'number', 'Address':'address', 'Journal':'journal', 'Note':'note',
              'School':'school', 'Institution':'institution', 'EntryType':'entry_type'}


def check_residual(cache, output, fetch=False):
    """Test only publication IDs still known from RDF alone after the complete index.

    Never transfer authorship across a redirect. Keep an HTTP receipt even
    for an obsolete record and feed valid objects to the same bulk reader.
    """
    needed = {x["publication_id"] for x in read(output/"cdli_works.jsonl.gz")
              if x["evidence"] == ["rdf"]}
    client = CDLI(cache)
    if fetch:
        import requests
        path, _ = client.get("robots", ORIGIN+"/robots.txt", "text/plain")
        policy = RobotFileParser()
        with gzip.open(path, "rt") as src:
            policy.parse(src.read().splitlines())
    for number in sorted(needed):
        url = f"{ORIGIN}/publications/{number}"
        path = cache/f"work-check-{number}.json"
        if path.exists() or not fetch:
            continue
        if not all(policy.can_fetch(bot,url) for bot in (AGENT,"ChatGPT-User","GPTBot")):
            raise ValueError(f"Excluded by robots: {url}")
        client.throttle()
        with requests.get(url, headers={"Accept":ACCEPT, "User-Agent":AGENT},
                          allow_redirects=False, timeout=(25,180), stream=True) as response:
            status, h = response.status_code, response.headers
            data = compact(dict(url=url, status=status, date=h.get("Date"), location=h.get("Location"),
                                mime=h.get("Content-Type","").split(";")[0]))
            if status == 200 and data.get("mime") == ACCEPT:
                body = response.content
                pub = json.loads(body)
                if pub.get("id") != number:
                    raise ValueError(f"Wrong CDLI publication response for {number}")
                data["sha256"] = hashlib.sha256(body).hexdigest()
                data["bytes"] = len(body)
                target = path.with_suffix(".gz")
                part = target.with_suffix(".part")
                part.write_bytes(gzip.compress(body, mtime=0))
                part.replace(target)
            elif status not in (301,302,303,307,308,404,410):
                raise ValueError(f"Unexpected CDLI response, pausing at {number}: {data}")
            save_json(path, data)
            print(number, status, data.get("location",""), flush=True)


def details(cache):
    """Validate single-work API responses, including recorded HTTP failures."""
    for meta in sorted(cache.glob("work-*.json")):
        info = json.loads(meta.read_bytes())
        match = re.fullmatch(re.escape(ORIGIN) + r"/publications/(\d+)", info.get("url", ""))
        if not match:
            continue
        number = int(match[1])
        if meta.stem.startswith("work-check-") and meta.stem != f"work-check-{number}":
            raise ValueError(f"Wrong CDLI publication receipt {meta}")
        if info.get("status", 200) != 200:
            if info["status"] not in (301, 302, 303, 307, 308, 404, 410):
                raise ValueError(f"Incomplete CDLI publication check {meta}")
            yield number, info, None
            continue
        with gzip.open(meta.with_suffix(".gz"), "rb") as f:
            body = f.read()
        if hashlib.sha256(body).hexdigest() != info["sha256"]:
            raise ValueError(f"Damaged CDLI publication response {meta}")
        pub = json.loads(body)
        if pub.get("id") != number:
            raise ValueError(f"Wrong CDLI publication id {meta}")
        yield number, info, pub


def backlinks(publication, receipt, ids):
    """Independent keys from the publication end of CDLI's many-to-many link."""
    work = publication["id"]
    links, outside = [], []
    seen = set()
    for item in publication["artifacts"]:
        r = item["entities_publication"]
        if (r["table_name"] != "artifacts" or r["entity_id"] != item["id"]
                or r["publication_id"] != work or r["id"] in seen):
            raise ValueError(f"Invalid publication link on {work}, artifact {item['id']}")
        seen.add(r["id"])
        pid = p_number(item["id"])
        if pid in ids:
            links.append(compact(dict(source_id=pid, link_id=r["id"], type=r["publication_type"],
                                      reference=r.get("exact_reference"))))
        else:
            outside.append(pid)
    return dict(key=f"cdli:{work}", receipt=receipt, count=len(seen), outside=sorted(outside),
                links=sorted(links, key=lambda x: (x["source_id"], x["link_id"])))


def valid_isbn(value):
    clean = re.sub(r'[-\s]', '', value.upper())
    if re.fullmatch(r'\d{9}[\dX]',clean):
        return sum((10-i)*(10 if x=='X' else int(x)) for i,x in enumerate(clean))%11 == 0
    if re.fullmatch(r'97[89]\d{10}',clean):
        return sum(int(x)*(3 if i%2 else 1) for i,x in enumerate(clean))%10 == 0
    return False


def identifier(record, issues):
    reg = record.get('external_resource') or {}
    name = (reg.get('abbrev') or '').strip().lower()
    raw = record.get('external_resource_key') or ''
    if not name or not raw.strip():
        issues.append(compact(dict(kind='incomplete_publication_identifier',
                                   scheme=name, value=raw, link_id=record.get('id'),
                                   registry=reg.get('external_resource'))))
        return None
    value = raw.strip()
    if name == 'doi':
        value = re.sub(r'^(https?://(?:dx\.)?doi\.org/|doi:\s*)', '', value, flags=re.I)
    invalid = ((name=='isbn' and not valid_isbn(value)) or
               (name=='doi' and not re.fullmatch(r'10\.\d{4,9}/\S+',value,re.I)))
    if invalid:
        issues.append(dict(kind='invalid_publication_identifier', scheme=name, value=raw))
    url = None
    if reg.get('base_url') and not invalid:
        url = reg['base_url'] + quote(value, safe='/.,()-_:')
    return compact(dict(scheme=name, value=value, source_value=raw if raw!=value else None,
                        status='unresolved' if invalid else 'asserted', url=url, link_id=record['id']))


def qualify_work_title(doc):
    """Keep both sources. The indexed title comes from the article itself."""
    if qualify_title(doc):
        from .relations_casts import CHECKSUMS, FIRTH, FIRTH_TITLE
        doc.setdefault('issues', []).append(dict(
            kind='cdln_title_disagreement', source_title=doc['source_title'],
            article_title=FIRTH_TITLE, article_url=FIRTH, article_sha256=CHECKSUMS['cdln-2015-10'],
            other_article_url=ORIGIN+'/articles/cdln/2015-14',
            detail='Both notes are by Richard Firth. The title supplied for CDLN 2015:10 belongs to 2015:14.'))
        doc.setdefault('links', []).append(dict(kind='article', scope='work', url=FIRTH,
                                              status='asserted', via='CDLN 2015:10, heading and Table 1'))


def normalize(publication, graph):
    """Keep author names, role and original order. Never serialize contact fields."""
    work = publication['id']
    url = ORIGIN+'/publications/'+str(work)
    doc = {k:publication[k] for k in BIB if publication.get(k)}
    if re.fullmatch(r"https?://(?:www\.)?jstor\.org/stable/\d+\?.+", doc.get("how_published", "")):
        # A stable JSTOR item needs no referral or session query.
        doc["how_published"] = doc["how_published"].partition("?")[0]
    doc.update(key='cdli:'+str(work), publication_id=work, url=url, source='cdli',
               status='confirmed' if 'authors' in publication else 'asserted')
    if publication.get('entry_type'):
        doc['entry_type'] = publication['entry_type']['label']
    if publication.get('journal'):
        doc['journal'] = publication['journal']['journal']
    for role in ('author','editor'):
        people = [x[role]['author'] for x in publication.get(role+'s',[]) if x.get(role,{}).get('author')]
        if people:
            doc[role+'s'] = people
    details = {}
    if graph:
        details['rdf'] = graph
        details['rdf_uri'] = 'https://cdli.network/entity/publications/'+str(work)+'#record'
        fallback = []
        for field,target in RDF_FIELDS.items():
            values = graph.get(field, [])
            if len(values)==1 and not doc.get(target):
                doc[target] = values[0]
                fallback.append(target)
        if 'authors' not in doc and graph.get('Author'):
            doc['authors'] = graph['Author']
            fallback.append('authors')
        if fallback:
            details['rdf_fields'] = sorted(fallback)
    issues = []
    identifiers = [x for item in publication.get('external_resources', [])
                   if (x := identifier(item, issues)) is not None]
    if doc.get('bibtexkey') and graph.get('Key') and doc['bibtexkey'] not in graph['Key']:
        issues.append(dict(kind='cdli_rdf_bibtexkey_disagrees', value=graph['Key']))
    result = compact(dict(**doc, identifiers=identifiers, details=details, issues=issues))
    qualify_work_title(result)
    return result


def publication_pages(cache):
    pages = []
    duplicate = []
    seen = set()
    for path in sorted(cache.glob('works-????.gz')):
        meta = json.loads(path.with_suffix('.json').read_bytes())
        if page_number(meta['url']) != len(pages)+1:
            raise ValueError(f'Publication index gap before {path}')
        pages.append(meta)
        for record in read(path):
            if record['id'] in seen:
                duplicate.append(record['id'])
            seen.add(record['id'])
            yield record
    if pages:
        done = 'next' not in pages[-1]['links']
        print(len(seen), 'API works in', len(pages), 'pages, complete', done, 'duplicates',len(duplicate))


def build(cache, linked, inputs, output):
    nested = {}
    needed = set()
    ids = set()
    for pid, old, new in snapshots(inputs):
        ids.add(pid)
        for row in (old,new):
            if not row:
                continue
            for item in row.get('publications', []):
                key = item['publication_id']
                nested[key] = item['publication']
                needed.add(key)
    with gzip.open(linked/'records.json.gz') as f:
        graph = {int(k):v for k,v in json.load(f).items()}
    needed.update(graph)
    # Publications observed only in an independent bibliographical reference,
    # including Civil 2011 in the BDTNS record for DAS 311.
    needed.add(1749484)
    for path in output.glob('*.jsonl.gz'):
        if path.name.startswith(('cdli','girsu','literature')):
            continue
        with gzip.open(path) as f:
            for line in f:
                if b'cdli:' not in line:
                    continue
                for item in json.loads(line).get('publications', []):
                    if m := re.fullmatch(r'cdli:(\d+)', item.get('key','')):
                        needed.add(int(m[1]))
    complete = {}
    manifest = []
    duplicate = []
    for pub in publication_pages(cache):
        if pub['id'] in needed:
            if pub['id'] in complete:
                duplicate.append(pub['id'])
                if complete[pub['id']] != pub:
                    raise ValueError(f'Inconsistent live publication {pub["id"]}')
            complete[pub['id']] = pub
    for meta in sorted(cache.glob('works-????.json')):
        manifest.append(json.loads(meta.read_bytes()))
    checks, reverse = {}, []
    for key, info, pub in details(cache):
        if "status" in info:
            checks[key] = info
        if not pub:
            continue
        if key in needed and key not in complete:
            complete[key] = pub
            manifest.append(info)
        if key in needed and "artifacts" in pub:
            reverse.append(backlinks(pub, info, ids))
    available = (nested.keys() | complete.keys() | graph.keys()) & needed
    result = []
    for number in sorted(available):
        raw = complete.get(number, nested.get(number,{'id':number}))
        work = normalize(raw, graph.get(number,{}))
        work['evidence'] = [k for k,d in [('publication_api',complete),('artifact_api',nested),('rdf',graph)]
                            if number in d]
        if number in checks and number not in complete:
            info = checks[number]
            work["unavailable_url"] = work.pop("url")
            work.setdefault("issues", []).append(compact(dict(
                kind="cdli_publication_url_unavailable", url=info["url"], http_status=info["status"],
                location=info.get("location"), date=info.get("date"),
                detail="The publication endpoint did not return this record. Keep the linked-data citation.")))
        result.append(work)
    write(output/'cdli_works.jsonl.gz', sorted(result,key=lambda r:r['key']))
    counts = dict(records=len(result), required=len(needed), missing=sorted(needed-available),
                  duplicates=duplicate, publication_api=len(complete), rdf=len(graph), embedded=len(nested))
    counts["checked_status"] = dict(Counter(x["status"] for x in checks.values()))
    (output/'cdli_works.json').write_text(json.dumps(dict(counts=counts, pages=manifest,
                                                          checks=checks, reverse=reverse),
                                                     indent=2, sort_keys=True)+'\n')
    print(counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--linked', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, default=ROOT/'inputs')
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    if args.fetch:
        client = CDLI(args.cache)
        for path, meta in client.pages('works',PUB_URL):
            print(path.name, meta['rows'], flush=True)
        client.get("work-das", ORIGIN + "/publications/16269")
    build(args.cache, args.linked, args.inputs, args.output)
    if args.fetch:
        check_residual(args.cache, args.output, fetch=True)
        build(args.cache, args.linked, args.inputs, args.output)
