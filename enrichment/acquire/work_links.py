"""Reconcile publication records and resolve page references in MCS analytically.

Build from the source evidence, the reviewed tables and a private copy of
the BDTNS bibliography. Emit only citations relevant to this collection.
The crosswalk never replaces either catalogue's work or edition numbers.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import re
import unicodedata

from ..common import ROOT, compact, read, sha, write
from ..publications import KYOTO, WORK_TABLES, page_range, work_key

HERE = Path(__file__).parent
BD_BIB = 'https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts='
MCS = re.compile(r'Manchester Cuneiform Studies (\d+) \((\d{4})\) (.+?)\.?$')
DATE = re.compile(r'(?<!\d)(?:18|19|20)\d{2}(?!\d)')


def folded(text):
    return ''.join(x for x in unicodedata.normalize('NFKD', text.casefold()) if x.isalnum())


def reviewed(path=HERE):
    for name in ('reviewed_works.tsv', 'museum_works.tsv', 'cos_works.tsv', 'work_reviews.tsv'):
        with (path/name).open(encoding='utf-8', newline='') as f:
            for a,b,relation,basis in csv.reader(list(f)[1:], delimiter='\t'):
                if name == 'reviewed_works.tsv':
                    if not a.isdigit() or not re.fullmatch('B[0-9]{6}', b):
                        raise ValueError(f'Bad publication pair {a}, {b}')
                    a, b = 'cdli:'+a, 'bdtns:'+b
                yield dict(key=a, target=b, relation=relation, basis=basis,
                           status='confirmed', method=name)


def indexed_catalogue(catalogue):
    """Match the first listed surname to any listed CDLI author or editor.

    A name in a review's title does not make the reviewer the book's author.
    Names and years are only blocking keys. Require the complete title too.
    """
    lookup = defaultdict(list)
    for code, citation in catalogue.items():
        years = DATE.findall(re.sub(r'https?://\S+', '', citation))
        surname = folded(citation.split(',', 1)[0])
        if years and surname:
            lookup[(years[-1], surname)].append((code, folded(citation), citation))
    return lookup


def exact(doc, lookup):
    title = folded(doc.get('title', ''))
    if len(title) < 15 or title in {'textsandfragments', 'textesetdocuments'}:
        return None
    authors = {folded(a.split(',',1)[0]) for a in doc.get('authors', [])}
    years = set(DATE.findall(str(doc.get('year', ''))))
    hits = {}
    for year in years:
        for name in authors:
            for code, normalized, citation in lookup.get((year,name), []):
                pos = normalized.find(title)
                if pos < 0 or pos > 70 or 'reviewof' in normalized[:pos]:
                    continue
                loc = page_range(citation)
                pages = re.fullmatch(r'(\d+)\s*[-–—]\s*(\d+)', doc.get('pages','').strip())
                if loc and pages and loc != (int(pages[1]), int(pages[2])):
                    continue
                hits[code] = loc and bool(pages)
    if len(hits) != 1:
        return None
    code, matched_pages = next(iter(hits.items()))
    return dict(key=doc['key'], target='bdtns:'+code, relation='same_work',
                method='unique_title_author_year', status='asserted',
                basis='Full normalized title in one BDTNS entry with matching lead surname and year'
                      + (' and identical pages' if matched_pages else ''))


def mcs_articles(catalogue):
    """Index the explicitly enumerated pages of Fish's articles by volume and year."""
    result = defaultdict(set)
    for key, text in catalogue.items():
        m = MCS.search(text)
        if not m or not text.startswith('Fish, T.,'):
            continue
        for item in m[3].split(', '):
            rg = re.fullmatch(r'(\d+)(?:[-–](\d+))?', item)
            if rg:
                start, end = int(rg[1]), int(rg[2] or rg[1])
                for n in range(start, end+1):
                    result[(int(m[1]), m[2], n)].add('bdtns:'+key)
    return result


def mcs_evidence(records, works, articles, catalogue):
    for row in records:
        matched = []
        for pub in row.get('publications', ()):
            doc = works.get(pub['key'], {})
            issue = re.fullmatch(r'MCS ([1-8])', pub.get('designation', ''))
            if not (issue and doc.get('authors') == ['Fish, Thomas']
                    and doc.get('journal') == 'Manchester Cuneiform Studies'):
                continue
            raw = pub.get("reference") or ""
            pages = []
            if (row["source_id"], pub["link_id"], raw) == ("P116038", 276480818, "79+106"):
                # BDTNS 024153 also gives both. The pages are in different articles.
                pages = [(79, "p. 79"), (106, "p. 106")]
            elif page := re.match(r'\s*,?\s*(?:p\.\s*)?(\d{1,3})(?:[ ,.]|$)', raw):
                pages = [(int(page[1]), raw.lstrip(", "))]
            for number, locator in pages:
                hits = articles.get((int(issue[1]), doc.get('year'), number), set())
                if len(hits) != 1 or (issue[1], number) == ("8", 83):
                    continue  # Disagreement about the start of B000345.
                key, = hits
                entry = dict(key=key, type='article_locator', status='asserted',
                             designation=pub['designation'], reference=locator, page=number,
                             via_key=pub['key'], via_link=pub['link_id'],
                             url=BD_BIB+key[6:], citation=catalogue[key[6:]])
                if raw != locator:
                    entry.update(source_reference=raw, locator_basis="MCS page within the cited article")
                matched.append(entry)
        if matched:
            yield dict(source='mcs', source_id=row['source_id'], status='asserted',
                       basis='Fish, matching MCS volume, year and unique printed page in BDTNS bibliography',
                       publications=matched)


def kyoto_parts(records, works):
    """Keep the CDLI numbers for the individual Kyoto references."""
    for row in records:
        for pub in row.get("publications", ()):
            if not (pub.get("key_scope") == "individual entry" and pub.get("abbreviation") == "Kyoto 2000"
                    and pub.get("key_status") == "confirmed" and pub.get("authors") == "Maekawa, K."):
                continue
            doc = works.get(pub["key"], {})
            linked = pub.get("key_evidence", {})
            if (doc.get("designation") == linked.get("reference") and doc.get("year") == "2000"
                    and doc.get("authors") == ["Maekawa, Kazuya"] and linked.get("source_id") == row["source_id"]):
                yield dict(key=KYOTO, target=pub["key"], relation="has_part", status="asserted",
                           method="kyoto_entries", basis=f'{row["source_id"]}, {doc["designation"]}. '
                           'Same author, venue, year and item in BDTNS and CDLI.')


def wanted_keys(folder):
    keys = set()
    for path in sorted(folder.glob('*.jsonl.gz')):
        label = path.name[:-len('.jsonl.gz')]
        if label in WORK_TABLES - {'bibliography','cdli_works'}:
            continue
        with gzip.open(path) as f:
            for line in f:
                if label in ('cdli_works','bibliography'):
                    keys.add(json.loads(line)['key'])
                elif b'"publications"' in line:
                    for pub in json.loads(line).get('publications', []):
                        if key := work_key(pub):
                            keys.add(key)
                        for item in pub.get('components', []):
                            if key := work_key(item):
                                keys.add(key)
    return keys


def check_firth(folder, work):
    """Recheck the conflicting CDLI heading against both sets of tablet links."""
    from .relations_casts import FIRTH, FIRTH_TITLE, TABLE
    article = {row['source_id'] for row in read(folder/'relations_firth.jsonl.gz')
               for pub in row['publications'] if pub['key'] == 'cdln:2015:10'
               and pub['title'] == FIRTH_TITLE and pub['url'] == FIRTH
               and pub['reference'] == 'Table 1, ' + row['source_id']}
    catalogue = {(row['source_id'], pub.get('source_title')) for row in read(folder/'cdli.jsonl.gz')
                 for pub in row.get('publications', ()) if pub['key'] == work['key']}
    if (work.get('authors') != ['Firth, Richard'] or not work.get('source_title')
            or article != TABLE.keys() or catalogue != {(pid, work['source_title']) for pid in TABLE}):
        raise ValueError('Recheck CDLI 1653404 against CDLN 2015:10 Table 1 and CDLN 2015:14')


def build(cache, folder):
    from .bdtns import Works
    b = Works(cache).catalogue
    index = indexed_catalogue(b)
    cdli = {r['key']:r for r in read(folder/'cdli_works.jsonl.gz')}
    rows = list(mcs_evidence(read(folder/'cdli.jsonl.gz'), cdli, mcs_articles(b), b))
    write(folder/'mcs.jsonl.gz', rows)
    keys = wanted_keys(folder)
    manual, skipped = [], []
    for link in reviewed():
        if link['key'] in keys and (link['target'] in keys or link['target'][6:] in b):
            if link['key'] == 'cdln:2015:10' and link['target'] == 'cdli:1653404':
                check_firth(folder, cdli[link['target']])
            manual.append(link)
        else:
            skipped.append([link['key'], link['target']])
    links = manual.copy()
    links.extend(kyoto_parts(read(folder / "bdtns.jsonl.gz"), cdli))
    reviewed_ids = {row['key'] for row in manual if row['relation'] != 'reviews'}
    for key, doc in cdli.items():
        if key not in reviewed_ids and (hit := exact(doc, index)):
            links.append(hit)
    for target, issue in sorted({(p['key'],p['via_key']) for row in rows
                                  for p in row['publications']}):
        links.append(dict(key=issue, target=target, relation='has_part', status='asserted',
                          basis='Fish, matching Manchester Cuneiform Studies issue and year',
                          method='article_index'))
    pairs = [(r['key'],r['target']) for r in links]
    if len(pairs) != len(set(pairs)):
        raise ValueError('Two methods assigned the same pair')
    keys.update(x['target'] for x in links)
    needed = {x[6:] for x in keys if x.startswith('bdtns:B')}
    write(folder/'work_links.jsonl.gz', sorted(links, key=lambda x:(x['key'],x['target'])))
    n = write(folder/'bdtns_works.jsonl.gz', (
        dict(key='bdtns:'+code, source='bdtns', status='asserted',
             url=BD_BIB+code, citation=b[code]) for code in sorted(needed & b.keys())))
    summary = dict(bdtns_works=n, missing=sorted(needed-b.keys()), reviewed_unseen=skipped,
                   methods=dict(Counter(r['method'] for r in links)),
                   mcs_tablets=len(rows), mcs_locators=sum(len(r['publications']) for r in rows),
                   bdt_entries=len(b), bdt_bibliography_sha256=sha(cache/'allbib'))
    (folder/'work_links.json').write_text(json.dumps(summary, indent=2, sort_keys=True)+'\n')
    print(summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True, help='BDTNS metadata cache')
    parser.add_argument('--evidence', type=Path, default=ROOT/'evidence')
    args = parser.parse_args()
    build(args.cache, args.evidence)
