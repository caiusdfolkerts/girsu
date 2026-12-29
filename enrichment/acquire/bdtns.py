"""Public BDTNS record metadata for non-profit research. See bdtns.md."""
import argparse
from collections import defaultdict
from lxml import html
import datetime
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import time
import zlib

if __package__:
    from . import bdtns_matches, bdtns_text
    from .checkpoint import save
    from .cdli_gaps import verified_redirects
    from .bdtns_citations import ABBREV, BASE, BIB, BROWSE, Works, author_matches, clean
    from .bdtns_locators import Checks, work_pairs
    from .bdtns_media import component_media, media, resource_identifier
    from .bdtns_remarks import inventory_disputes
    from .bdtns_verified import verify_numbered_work
    from .robots import parse_robots
else:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from enrichment.acquire import bdtns_matches
    from enrichment.acquire.bdtns_remarks import inventory_disputes
    import bdtns_text
    from checkpoint import save
    from cdli_gaps import verified_redirects
    from bdtns_citations import ABBREV, BASE, BIB, BROWSE, Works, author_matches, clean
    from bdtns_locators import Checks, work_pairs
    from bdtns_media import component_media, media, resource_identifier
    from bdtns_verified import verify_numbered_work
    from robots import parse_robots


RECORD = BASE + 'catalogo_directo_new.php?numBDTS='
UA = 'Girsu-catalogue/1.0 (nonprofit research; https://github.com/caiusdfolkerts/girsu)'


try:
    from orjson import loads
except ImportError:
    from json import loads


def mapping(path, checks=None):
    ids = {}
    links = {}
    with gzip.open(path) as f:
        for record in map(loads, f):
            pid = 'P%06d' % record['id']
            ids[pid] = record.get('museum_no', '') or ''
            if checks is not None:
                checks.add_cdli(pid, record.get('publications', ()))
            for external in record.get('external_resources', []):
                if external['external_resource']['abbrev'] == 'BDTNS':
                    bid = external['external_resource_key']
                    match = re.fullmatch(r'([0-9]{1,6})(?: dup\?)?', bid.strip())
                    if match:
                        links.setdefault(match[1].zfill(6), {})[pid] = bid
    return ids, links


def reduce_page(body):
    """Keep catalogue metadata, image credits and counts, never tablet readings."""
    head, found, text = body.partition(b'<!--Textos y la imagen')
    if not found or b'BDTNS ' not in head:
        raise ValueError('unexpected catalogue format')
    header = head[head.index(b'BDTNS '):]
    imgs = re.findall(rb'<img\s+[^>]*onmouseover="hiLite[^>]+>', body, re.I)
    return zlib.compress(header + b'\n' + b'\n'.join(imgs) + bdtns_text.encode(text))


def session():
    import requests

    class CatalogueSession(requests.Session):
        policy = None

        def send(self, request, **kwargs):
            # Check every complete URL, including bibliography queries and
            # redirect targets. The policy belongs only to the BDTNS origin.
            if not request.url.startswith(BASE):
                raise RuntimeError('Review BDTNS redirect to a different origin')
            if self.policy and not self.policy.can_fetch(UA, request.url):
                raise RuntimeError('Review BDTNS robots policy for the requested URL')
            return super().send(request, **kwargs)

    s = CatalogueSession()
    s.headers['User-Agent'] = UA
    robots = s.get(BASE + 'robots.txt', timeout=30, allow_redirects=False)
    if robots.status_code != 404:
        robots.raise_for_status()
        if robots.status_code!=200:
            raise RuntimeError('Review BDTNS robots response')
        s.policy = parse_robots(robots.content)
        if not s.policy.can_fetch(UA, RECORD) or s.policy.crawl_delay(UA):
            raise RuntimeError('Review current robots instructions')
    return s


def acquire(db, bids, interval=2.2):
    import requests
    seen = {r[0] for r in db.execute('select bid from pages')}
    todo = sorted(set(bids)-seen, key=lambda x: (x!='028614', x))
    if not todo:
        print("All requested BDTNS numbers cached", flush=True)
        return
    s = session()
    start = time.monotonic()
    next_time = start + interval
    consecutive = 0
    print(len(todo), 'to fetch', len(seen), 'cached', flush=True)
    folder = Path(db.execute('pragma database_list').fetchone()[2]).parent
    for i, bid in enumerate(todo):
        while shutil.disk_usage(folder).free < 450 * 1024**2:
            print('waiting for free disk space', flush=True)
            time.sleep(120)
        if not re.fullmatch('[0-9]{6}', bid):
            raise ValueError(bid)
        time.sleep(max(0, next_time-time.monotonic()))
        next_time = time.monotonic() + interval
        try:
            r = s.get(RECORD + bid, timeout=30)
            if r.status_code in (401, 403, 429, 451):
                raise SystemExit('Access limited. Stop and review before proceeding.')
            r.raise_for_status()
            if r.status_code != 200 or b'</html>' not in r.content[-2000:].lower():
                raise ValueError('incomplete catalogue response')
            body = reduce_page(r.content)
            with db:
                db.execute('insert into pages values(?,?,?,?)',
                           (bid, datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
                            hashlib.sha256(r.content).hexdigest(), body))
        except (requests.RequestException, ValueError) as e:
            consecutive += 1
            print(bid, str(e), flush=True)
            if consecutive > 4:
                raise
            time.sleep(10*consecutive)
            continue
        consecutive = 0
        if i % 100 == 0:
            print(i+1, bid, round(time.monotonic()-start), 'seconds', flush=True)


# Additional public leads beyond CDLI, ORACC and the searchable index.
# These are lookup targets only. Each still needs evidence on the fetched page.
LEADS = {
    # FactGrid Q2045231 and Q2063774
    '191479', '203357',
    # CDLI catalogue of August 2022, external_id
    '039257', '056540', '166271', '205252', '209175',
}

KINDS = {'Handcopy': 'hand_copy', 'Transliteration': 'transliteration',
         'Translation': 'translation', 'Photo': 'photo'}


def compact(d):
    return {k: v for k, v in d.items() if v and v != '–––'}


def inventory(s):
    return re.sub(r'\b0+(?=[0-9])', '', clean(s)).casefold()


def reference_checks(bid, obj, pubs):
    """Compare only recognisable, single collection marks in the same record."""
    mark = obj.get('museum_no', '')
    stem = re.fullmatch(r'(AO|BM|VAT|NBC|YBC|MLC|EAH|MAH|LB|HSM|MIO) 0*([1-9][0-9]*)',mark)
    for position, ref in enumerate(pubs):
        label = ref['designation']
        if stem:
            numbers = re.findall(r'(?<!\w)'+stem[1]+r'[. ]+0*([1-9][0-9]*)(?!\w)',label)
            if len(numbers)==1 and numbers[0]!=stem[2]:
                yield dict(kind='reference_inventory_conflict',scheme='bdtns',value=bid,
                           publication_position=position,museum_no=mark,designation=label,
                           detail='The inventory embedded in the citation differs from the catalogue mark.')
        if re.search(r'\b(?:pp?\.|pl\.|no\.)\s*0+(?!\w)',label):
            yield dict(kind='zero_locator',scheme='bdtns',value=bid,publication_position=position,
                       designation=label,detail='All-zero locator in the source citation.')


def parse(bid, raw, works=None):
    raw, counts = bdtns_text.take(raw)
    if not raw.startswith(('BDTNS '+bid+' ').encode()):
        raise ValueError('record identifier mismatch: '+bid)
    doc = html.fromstring(raw.decode('utf-8', 'replace'))
    for tag in doc.xpath('//script|//style'):
        tag.drop_tree()
    url = RECORD+bid
    resources, image_keys, issues = media(doc, url, bid, works.catalogue if works else None)
    identifiers = [dict(scheme='bdtns', value=bid, url=url)]
    collections = []
    info, obj, contributors, pubs, outbound = {}, {}, [], [], set()
    for tr in doc.xpath('//tr[td[@class="azul"]]'):
        title = tr.xpath('preceding-sibling::tr[td[@class="pblanco"]][1]/td')
        if not title:
            continue
        head = clean(title[0].text_content())
        cells = tr.xpath('td')
        values = [clean(cell.text_content()) for cell in cells]
        if head == 'Period':
            info.update(zip(['period','language','provenience','object_type','genre'],values))
            obj['provenience'] = info.pop('provenience','')
        elif head == 'Date':
            info.update(zip(['date','dates_referenced','dimensions','seal'],values))
            obj['dimensions'] = info.pop('dimensions','')
        elif head == 'Collection':
            collection = compact(dict(zip(['collection','museum_no','accession_no','excavation_no'],values)))
            if collection and collection not in collections:
                collections.append(collection)
        elif head == 'Record Contributors':
            contributors.append(compact(dict(zip(['role','year','credit'],values))))
        elif head == 'Remarks':
            if any(values):
                info['remarks_available'] = True
                related = sorted(set(re.findall(r'\bBDTNS\s+(\d{6})\b',values[0]))-{bid})
                if related:
                    info['bdtns_mentions_in_remarks'] = related
                pids = sorted(set(re.findall(r'\bP\d{6}\b',values[0])))
                if pids:
                    info['p_mentions_in_remarks'] = pids
        elif head == 'References and External Resources':
            authors, year, name, kind = values
            if not name:
                continue
            formats = [KINDS.get(t,t) for t in cells[3].xpath('.//a/@title')]
            relation = kind.split(' (')[0].lower()
            href = next((h for h in cells[2].xpath('.//a/@href')
                         if h.startswith(('http://','https://'))),None)
            if relation == 'resource':
                pids = re.findall(r'\b(?:CDLI|ePSD2)\s+(P[0-9]{6})\b',name)
                shared = re.fullmatch(r'CDLI (P[0-9]{6})//(P[0-9]{6})', name)
                if shared:
                    pids = list(shared.groups())
                outbound.update(pids)
                identifier, discrepancy = resource_identifier(name, href)
                if identifier and identifier not in identifiers:
                    identifiers.append(identifier)
                target = re.search(r'/(P[0-9]{6})(?:[/?#]|$)', href or '')
                if pids and target and target[1] not in pids:
                    discrepancy = dict(label=name, url=href, label_p_ids=pids, target_p_id=target[1])
                invalid_path = shared or re.search(r'\s', href or '')
                if invalid_path:
                    issues.append(dict(kind='resource_url_problem', scheme='bdtns', value=bid,
                                       detail='Multiple P numbers in one path' if shared else 'Whitespace in URL',
                                       label=name, url=href))
                if discrepancy:
                    info.setdefault('resource_label_conflicts', []).append(discrepancy)
                for fmt in formats or ['external_record']:
                    resources.append(compact(dict(kind=fmt, url=href or url, label=name, year=year,
                                                  credit=authors, status='candidate' if discrepancy or invalid_path else None,
                                                  url_basis=None if href else 'record has no external URL')))
            else:
                ref = compact(dict(authors=authors, year=year, designation=name, type=relation,
                                   formats=formats, url=href or BIB+bid))
                pubs.append(ref)
    if works:
        works.resolve_rows(bid, pubs, image_keys)
    if collections:
        obj.update(collections[0])
        info['additional_collections'] = collections[1:]
    issues.extend(reference_checks(bid,obj,pubs))
    if not info:
        raise ValueError('missing catalogue structure '+bid)
    if not (compact(info) or compact(obj) or resources or pubs or any(contributors) or counts):
        # A page can reproduce the requested identifier while leaving every
        # catalogue cell blank. Keep the dated response and incoming links.
        info['empty_catalogue_record'] = True
    if counts:
        info['display_counts'] = counts
    resources.extend(bdtns_text.resources(bid, url, contributors, counts))
    info.update(contributors=contributors, linked_p_ids=sorted(outbound), bibliography_url=BIB+bid)
    return compact(dict(source='bdtns', url=url, identifiers=identifiers,
                        object=compact(obj), resources=resources, publications=pubs,
                        details=compact(info), issues=issues))


def museum_index(ids):
    result = defaultdict(list)
    for pid, museum in ids.items():
        key = inventory(museum)
        if re.search('[a-z]', key) and re.search('[0-9]', key):
            result[key].append(pid)
    return result


def oracc_mapping(path, ids):
    result = defaultdict(set)
    if path:
        with gzip.open(path) as src:
            for record in map(loads, src):
                pid = record['source_id']
                if pid in ids:
                    for item in record.get('identifiers', []):
                        if item['scheme']=='bdtns' and re.fullmatch('[0-9]{6}',item['value']):
                            result[item['value']].add(pid)
    return result


def additional_links(folder, ids, links, oracc):
    """Non-primary leads, e.g. eBL, a redirected P number or an earlier edition.

    Record the source of each hint. A hint is sufficient to request a page,
    never by itself sufficient to attach that page to a tablet.
    """
    pairs = defaultdict(lambda: defaultdict(set))
    if not folder:
        return pairs
    for path in sorted(folder.glob('*.jsonl.gz')):
        if path.name in ('bdtns.jsonl.gz', 'bdtns_remarks.jsonl.gz', 'oracc.jsonl.gz',
                         'cdli.jsonl.gz', 'bdtns_index.jsonl.gz'):
            continue
        with gzip.open(path) as stream:
            for line in stream:
                if b'"bdtns"' not in line or b'"identifiers"' not in line:
                    continue
                row = loads(line)
                pid = row.get('source_id')
                if pid not in ids:
                    continue
                for item in row.get('identifiers', []):
                    bid = item.get('value', '')
                    if (item['scheme'] == 'bdtns' and re.fullmatch('[0-9]{6}', bid)
                            and pid not in links.get(bid, ()) and pid not in oracc.get(bid, ())):
                        pairs[bid][pid].add(row['source'])
    return pairs


def assignments(row, ids, direct, museums, oracc=frozenset(), additional=None, redirects=None):
    """Treat co-citations as evidence for review, never a merger of objects."""
    redirects = redirects or {}
    labels = set(row['details'].get('linked_p_ids', []))
    changed = {p:redirects[p] for p in sorted(labels) if p in redirects}
    outbound = {changed.get(p, p) for p in labels}
    conflicts = row['details'].get('resource_label_conflicts', [])
    disputed = set()
    for item in conflicts:
        if 'label_p_ids' in item:
            values = {redirects.get(p, p) for p in item['label_p_ids']+[item['target_p_id']]}
            if len(values) > 1:
                disputed.update(values)
    num = inventory(row.get('object',{}).get('museum_no', ''))
    possible = museums.get(num, [])
    matched = set(direct) | set(oracc) | (outbound & ids.keys())
    if not matched and not outbound and len(possible)==1:
        matched.update(possible)
    hints = additional or {}
    for pid in sorted(matched | hints.keys()):
        raw = direct.get(pid)
        reciprocal = pid in outbound
        same_museum = possible == [pid]
        issues = []
        if raw and 'dup?' in raw:
            status, basis = 'candidate', 'CDLI flags a possible duplicate'
            issues.append(dict(kind='possible_duplicate', detail=raw))
        elif raw and reciprocal:
            status, basis = 'confirmed', 'reciprocal catalogue links'
        elif raw and outbound:
            status, basis = 'candidate', 'CDLI links here but BDTNS names other P identifiers'
            issues.append(dict(kind='cross_reference_conflict', detail=', '.join(sorted(outbound))))
        elif raw and same_museum:
            status, basis = 'confirmed', 'CDLI link and matching inventory number'
        elif raw:
            status, basis = 'asserted', 'CDLI external link'
        elif pid in oracc and reciprocal:
            status, basis = 'confirmed', 'reciprocal ePSD2 and BDTNS links'
        elif pid in oracc and outbound:
            status, basis = 'candidate', 'ePSD2 links here but BDTNS names other P identifiers'
            issues.append(dict(kind='cross_reference_conflict', detail=', '.join(sorted(outbound))))
        elif pid in oracc and same_museum:
            status, basis = 'confirmed', 'ePSD2 link and matching inventory number'
        elif pid in oracc:
            status, basis = 'candidate', 'ePSD2 link without corroborating BDTNS P identifier'
        elif pid in hints and not reciprocal:
            status, basis = 'candidate', 'Additional identifier without a reciprocal BDTNS link'
            if outbound:
                issues.append(dict(kind='cross_reference_conflict', detail=', '.join(sorted(outbound))))
            else:
                issues.append(dict(kind='bdtns_unconfirmed_lead', detail=', '.join(sorted(hints[pid]))))
        elif reciprocal and same_museum:
            status, basis = 'confirmed', 'BDTNS resource link and matching inventory number'
        elif len(outbound)==1:
            status, basis = 'asserted', 'BDTNS resource link'
        elif reciprocal:
            status, basis = 'candidate', 'one of several P identifiers in BDTNS resources'
        else:
            status, basis = 'candidate', 'inventory number only, unique within this corpus'
        if pid in changed.values():
            basis += ' (verified CDLI redirect from ' + ', '.join(
                p for p in changed if changed[p] == pid) + ')'
        # Compare simple marks within the same prefix. Fragment joins,
        # multipart accessions, qualifiers and blank numbers need review.
        source_mark = re.fullmatch(r'([a-z]+) ([1-9]\d*)', num)
        cdli_mark = re.fullmatch(r'([a-z]+) ([1-9]\d*)', inventory(ids[pid]))
        if source_mark and cdli_mark and source_mark[1] == cdli_mark[1] and source_mark[2] != cdli_mark[2]:
            issues.append(dict(kind='inventory_number_conflict',
                               detail='BDTNS '+row['object']['museum_no']+' differs from CDLI '+ids[pid]))
        if len(outbound)>1:
            issues.append(dict(kind='multiple_p_identifiers', detail=', '.join(sorted(outbound))))
        if pid in disputed:
            status, basis = 'candidate', 'BDTNS resource label and target disagree'
            issues.append(dict(kind='resource_label_conflict', detail=', '.join(sorted(disputed))))
        if row['details'].get('empty_catalogue_record'):
            status, basis = 'candidate', basis+', empty BDTNS catalogue'
            issues.append(dict(kind='empty_catalogue_record',
                               detail='BDTNS returns the identifier but no catalogue data'))
        bid = next((i['value'] for i in row.get('identifiers',()) if i['scheme']=='bdtns'), None)
        if bid:
            for issue in issues:
                issue.update(scheme='bdtns', value=bid)
        issues.extend(row.get('issues', ()))
        for item in conflicts:
            if item.get('scheme') == 'bdtns':
                issues.append(dict(kind='resource_label_conflict', scheme='bdtns', value=bid,
                                   url=item['url'], label=item['label'], target=item['target'],
                                   detail=item['label']+' links to BDTNS '+item['target']))
            elif 'scheme' in item:
                issues.append(dict(kind='resource_label_conflict', scheme=item['scheme'],
                                   detail=item['label']+' links to '+item['target']))
        details = compact(dict(row['details'], cdli_external_key=raw, oracc_link=pid in oracc,
                               redirected_p_ids=changed,
                               additional_sources=sorted(hints.get(pid, ()))))
        record = compact(dict(row, source_id=pid, status=status, basis=basis, details=details, issues=issues))
        component_media(record, ids[pid])
        if status=='confirmed' and record.get('publications'):
            record['publications'] = [
                bdtns_matches.match(record, verify_numbered_work(pid, ref, record))
                for ref in record['publications']]
        yield record


def reconcile_disputes(records, disputes):
    """Keep both catalogue claims but qualify assignments based on disputed marks."""
    numbers = {bid for pair in disputes for bid in pair}
    by_id = {(pid, bid): i for i, (pid, bid, _) in enumerate(records) if bid in numbers}
    for (pid, bid), i in by_id.items():
        conflicts = []
        for (source, target), dispute in disputes.items():
            if bid not in (source, target):
                continue
            other = target if bid == source else source
            if (pid, other) in by_id:
                conflicts.append(dict(dispute, other_bid=other))
        if not conflicts:
            continue
        row = json.loads(zlib.decompress(records[i][2]))
        row.setdefault('issues', []).append(dict(
            kind='bdtns_assignment_conflict', scheme='bdtns', value=bid, conflicts=conflicts,
            detail='BDTNS remarks dispute the shared inventory or identification.'))
        if 'matching inventory number' in row['basis']:
            row['status'] = 'candidate'
            row['basis'] += ' (disputed in BDTNS remarks)'
        records[i] = (pid, bid, zlib.compress(json.dumps(
            row, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode(), 1))


def export(db, ids, links, cache, output, oracc, checks=None, additional=None, redirects=None):
    output.parent.mkdir(exist_ok=True, parents=True)
    works = Works(cache)
    museums = museum_index(ids)
    records = []
    skipped = {}
    additional = additional or {}
    bids = list(db.execute('select bid from pages order by bid'))
    for (bid,) in bids:
        fetched, digest, body = db.execute(
            'select fetched,digest,body from pages where bid=?', (bid,)).fetchone()
        # Two complete layout samples from the pilot predate the row counter.
        # Reuse only if the entire response has the same checksum.
        sample = {'028614':'sample', '000088':'sealed'}.get(bid)
        if sample and (cache/sample).is_file():
            saved = (cache/sample).read_bytes()
            if hashlib.sha256(saved).hexdigest() == digest:
                body = reduce_page(saved)
        try:
            row = parse(bid, zlib.decompress(body), works)
        except ValueError as exc:
            print('not exported', bid, str(exc))
            skipped[bid] = dict(fetched=fetched, sha256=digest, error=str(exc))
            continue
        row['details'].update(fetched=fetched, sha256=digest)
        for record in assignments(row, ids, links.get(bid,{}), museums, oracc.get(bid,set()),
                                  additional.get(bid), redirects):
            if checks is not None:
                for issue in checks.issues(record['source_id'], record.get('publications', ())):
                    record.setdefault('issues', []).append(issue)
            line = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(',',':')).encode()
            records.append((record['source_id'], bid, zlib.compress(line,1)))
    reconcile_disputes(records, inventory_disputes(db))
    tmp = output.with_name(output.name+'.tmp')
    with tmp.open('wb') as f, gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0) as writer:
        for _, _, line in sorted(records):
            writer.write(zlib.decompress(line)+b'\n')
    tmp.replace(output)
    desired = set(links) | index_targets(cache, ids) | LEADS | set(oracc) | set(additional)
    cached = {bid for bid, in bids}
    assigned = {bid for _,bid,_ in records}
    manifest = dict(targets=len(desired), cached_targets=len(cached & desired), used=len(assigned),
                    auxiliary_ids=len(additional), not_cached=sorted(desired - cached),
                    parse_errors=skipped, no_assignment=sorted((cached & desired) - assigned - skipped.keys()))
    output.with_name(output.name.removesuffix('.jsonl.gz') + '_details.json').write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    print('rows',len(records),'P ids',len({p for p,_,_ in records}),'skipped pages',len(skipped))


def fetch_metadata(cache):
    s = session()
    (cache/'bib').mkdir(exist_ok=True)
    for path, url in [('allbib', BROWSE), ('abbrevbib', ABBREV), ('bib/028614.html.gz', BIB+'028614')]:
        if not (cache/path).exists():
            time.sleep(3)
            r = s.get(url, timeout=90)
            r.raise_for_status()
            save(cache/path, gzip.compress(r.content,mtime=0) if path.endswith('.gz') else r.content)


def index_targets(cache, ids):
    targets = set()
    museums = museum_index(ids)
    for file in sorted(list((cache/'index').glob('page-*.json.gz')) + list((cache/'reverse').glob('page-*.json.gz'))):
        for bid, pids, museum in json.loads(gzip.decompress(file.read_bytes()))[-1]:
            if any(p in ids for p in pids) or (not pids and len(museums.get(inventory(museum), []))==1):
                targets.add(bid)
    return targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--cdli', type=Path, required=True)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--oracc', type=Path)
    parser.add_argument('--evidence', type=Path, help='include auxiliary BDTNS leads from other providers')
    parser.add_argument('--work-links', type=Path, help='optional same-work evidence for locator comparisons')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.fetch:
        args.cache.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(args.cache/'bdtns.sqlite')
        db.execute('create table if not exists pages (bid text primary key, fetched text, digest text, body blob)')
    else:
        db = sqlite3.connect((args.cache/'bdtns.sqlite').resolve().as_uri()+'?mode=ro', uri=True)
    checks = Checks(work_pairs(args.work_links)) if args.output else None
    ids, links = mapping(args.cdli, checks)
    oracc = oracc_mapping(args.oracc, ids)
    additional = additional_links(args.evidence, ids, links, oracc)
    if args.fetch:
        fetch_metadata(args.cache)
        bids = set(links) | index_targets(args.cache, ids)
        bids.update(oracc)
        bids.update(LEADS)
        bids.update(additional)
        acquire(db, bids)
    if args.output:
        redirects = {old:new for old, new, _ in verified_redirects(args.evidence, ids)}
        export(db, ids, links, args.cache, args.output, oracc, checks, additional, redirects)


if __name__ == '__main__':
    main()
