"""Match repository deposits to explicit identifiers or unique scoped shelfmarks."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from .deposits import pages, fetch, QUERIES
from ..common import ROOT, compact, normalize, read, write

ISF = ('https://dornsife.usc.edu/wsrp-temp/wp-content/uploads/sites/155/2023/05/'
       'Non-alphabetic-Cuneiform-Texts.pdf')
FDR = 'https://www.fdr.uni-hamburg.de/record/782'


def pdf_index(cache, fetch_pdf):
    path = cache/'isf-cuneiform.gz'
    if fetch_pdf and not path.exists():
        import requests
        from .cdli_api import AGENT
        response = requests.get(ISF, headers={'User-Agent':AGENT}, timeout=90)
        response.raise_for_status()
        if not response.content.startswith(b'%PDF'):
            raise ValueError('Expected InscriptiFact catalogue PDF')
        path.write_bytes(gzip.compress(response.content,mtime=0))
    pdf = gzip.decompress(path.read_bytes())
    text = subprocess.run(['pdftotext','-layout','-','-'], input=pdf, capture_output=True,
                          check=True).stdout.decode()
    catalogue = {}
    for number, page in enumerate(text.split('\f'), 1):
        for line in page.splitlines():
            if match := re.search(r'(ISF_TXT_[0-9]+)\s+(UT 1599-[0-9]+)\s', line):
                if match[2] in catalogue:
                    raise ValueError('Multiple InscriptiFact records for the same shelfmark')
                catalogue[match[2]] = (match[1],number)
    return catalogue, hashlib.sha256(pdf).hexdigest()


def rights(attrs):
    return [x['rightsIdentifier'] for x in attrs.get('rightsList', []) if x.get('rightsIdentifier')]


def description(attrs):
    return '\n'.join(x.get('description') or '' for x in attrs.get('descriptions', []))


def deposit_identifier(key):
    return dict(scheme='doi', value=key, url='https://doi.org/'+key)


def replica(cache, attrs, pid, fetch_html=False):
    from lxml import html
    url = attrs['url']
    if url != FDR:
        raise ValueError('Check Hamburg landing URL')
    page = fetch(cache,'hamburg',url,delay=11) if fetch_html else gzip.decompress((cache/'hamburg.gz').read_bytes())
    doc = html.fromstring(page)
    if pid not in doc.text_content() or 'AO 2728' not in doc.text_content():
        raise ValueError('Hamburg catalogue disagrees')
    urls = doc.xpath('//link[@rel="alternate"]/@href')
    kinds = {'.glb':('model_3d','GLB'), '.obj':('model_3d','OBJ'), '.gif':('model_preview','GIF'),
             '_Images.zip':('image_archive','ZIP'), '_stl_raw.zip':('model_3d','STL ZIP'),
             '_VR-20180321_164952.zip':('model_3d','VR ZIP')}
    author = attrs['creators'][0]['name']
    resources = []
    for path in urls:
        if path.startswith(FDR+'/files/'):
            kind, fmt = next((v for suffix,v in kinds.items() if path.endswith(suffix)),
                             ('deposit_file',None))
            resources.append(compact(dict(kind=kind,format=fmt,url=path,rights=rights(attrs),credit=author)))
    if not resources:
        raise ValueError('Hamburg returned no file links')
    doi = attrs['doi']
    ids = [deposit_identifier(doi)]
    for x in attrs.get('relatedIdentifiers', []):
        if x['relationType']=='IsVersionOf' and x['relatedIdentifierType']=='DOI':
            ids.append(dict(scheme='concept_doi',value=x['relatedIdentifier'],
                            url='https://doi.org/'+x['relatedIdentifier']))
    return dict(source_id=pid, source='hamburg', status='confirmed', url=url, identifiers=ids,
                basis='Explicit CDLI number and Louvre inventory in both DataCite and the repository',
                object={'museum_no':'AO 2728', 'material':'clay', 'provenience':'Girsu (mod. Tello)'},
                resources=resources, details=dict(title=attrs['titles'][0]['title'],
                institution=attrs['publisher'], date=attrs['publicationYear'], creator=author,
                rights=rights(attrs), sha256=hashlib.sha256(page).hexdigest()))


def heidicon(entry, inventory, pid, component):
    attrs = entry['attributes']
    doi = entry['id']
    details = dict(title=attrs['titles'][0]['title'], publisher=attrs['publisher'],
                   date=attrs['publicationYear'], source_type=attrs['types'].get('resourceType'),
                   rights=rights(attrs))
    if component:
        details['scope'] = 'component'
    # DataCite describes a catalogue entry, not the underlying mesh or a photo.
    return compact(dict(source='heidicon', source_id=pid, url=attrs['url'],
                        basis='Unique Hilprecht inventory' if not component else 'HS 1068b stem only',
                        status='confirmed' if not component else 'candidate',
                        object={'museum_no':inventory}, details=details,
                        identifiers=[deposit_identifier(doi),dict(scheme='heidicon',
                                     value=doi.rsplit('/',1)[1],url=attrs['url'])],
                        issues=[dict(kind='heidicon_component_unresolved',value=inventory)] if component else []))


def isf_group(entries, catalogue, inventory, pid):
    txt, pageno = catalogue[inventory]
    samples = list(entries.values())
    notes = {description(a) for a in samples}
    if len(notes)!=1:
        raise ValueError(f'Additional InscriptiFact variants require examination at {inventory}')
    note, = notes
    if '[Text or Publication Number Note:] '+inventory not in note:
        raise ValueError(f'InscriptiFact inventory not in text description for {inventory}')
    site = re.search(r'\[Excavation Description:\]\s*([^❧]+)',note)[1].strip()
    size = re.search(r'(\d+(?:\.\d+)? x \d+(?:\.\d+)?\s*cm)\.',note)
    conflict = site != 'Tello'
    page = ISF+'#page='+str(pageno)
    obj = compact(dict(museum_no=inventory, collection='Department of Classics, University of Texas at Austin',
                       material='clay' if '[Medium:] Clay' in note else None, provenience=site,
                       dimensions=size[1] if size else None,
                       preservation='fragile, chipped' if 'chipped' in note else 'fragile' if 'Fragile' in note else None))
    details = dict(title=samples[0]['titles'][0]['title'], publisher=samples[0]['publisher'],
                   deposit_records=len(entries), catalogue_page=pageno,
                   file_access='repository_landing_page', rights='not specified in DataCite')
    links = []
    if 'Same inscription as on cone [1599-4]' in note:
        links.append(dict(kind='same_inscription_as', target='UT 1599-4', target_scheme='museum_no',
                          status='asserted', evidence='InscriptiFact text description', url=page))
    resources = []
    for doi,a in sorted(entries.items()):
        if urlsplit(a['url']).netloc != 'digitallibrary.usc.edu':
            raise ValueError('Unexpected USC hostname')
        resources.append(dict(kind='image_record', doi=doi, url=a['url'],
                              credit='InscriptiFact / USC Digital Library', rights='not stated'))
    return compact(dict(source='inscriptifact', source_id=pid, status='candidate' if conflict else 'confirmed',
                       url=page, basis='University of Texas number in the InscriptiFact catalogue and DataCite',
                       identifiers=[dict(scheme='inscriptifact', value=txt, url=page)], object=obj,
                       resources=resources, relations=links, details=details,
                       publications=[dict(key='isf:nonalphabetic', title='Non-alphabetic Cuneiform Texts',
                                         url=page, type='catalogue', reference=f'p. {pageno}, {txt}')],
                       issues=[dict(kind='inscriptifact_provenience_conflict', value=site,
                                detail='Votive tablet from Warka versus Girsu administrative catalogue entry')]
                              if conflict else []))


def build(cache, output, online=False):
    catalogue, digest = pdf_index(cache, online)
    inventories = defaultdict(set)
    ids = set()
    for item in read(output/'cdli.jsonl.gz'):
        pid = item['source_id']
        ids.add(pid)
        obj = item.get('object', {})
        if obj.get('museum_no'):
            for collection in obj.get('collection_ids', []):
                if collection in (829,832,647):
                    inventories[collection, normalize(obj['museum_no'])].add(pid)

    def locate(collection, number):
        candidates = inventories.get((collection,normalize(number)),set())
        return next(iter(candidates)) if len(candidates)==1 else None

    details = {'usc_catalogue':dict(url=ISF, sha256=digest), 'pages':[]}
    results = {}
    usc = defaultdict(dict)
    statistics = {}
    for query in QUERIES:
        seen = set()
        matched = set()
        for rows, meta in pages(cache,query):
            details['pages'].append(meta)
            for x in rows:
                a = x['attributes']
                title = a['titles'][0]['title']
                doi = x['id']
                seen.add(doi)
                mentioned = set(re.findall(r'\bP\d{6,}\b',description(a)+' '+title)) & ids
                matched.update(mentioned)
                if doi.startswith('10.11588/heidicon/'):
                    if not (m := re.fullmatch(r'Cuneiform Tablet (HS [^,]+)',title)):
                        continue
                    component = bool(re.fullmatch(r'HS 1068B_[1-3]',m[1]))
                    pid = locate(829,'HS 1068a & HS 1068b' if component else m[1])
                    if pid:
                        results[doi] = heidicon(x,m[1],pid,component)
                elif doi.startswith('10.25549/inscriptifact-'):
                    if m := re.search(r'\bUT 1599-\d+\b',title):
                        inventory = m[0]
                        if locate(832,inventory) and inventory in catalogue:
                            usc[inventory][doi] = a
                elif doi == '10.25592/uhhfdm.782' and doi not in results:
                    pid = locate(647,'AO 2728')
                    if pid and mentioned == {pid}:
                        results[doi] = replica(cache,a,pid,online)
        statistics[query] = {'observed':len(seen),'explicit_p_numbers':sorted(matched)}
    for inventory, entries in usc.items():
        results[inventory] = isf_group(entries, catalogue, inventory, locate(832,inventory))
    details['statistics'] = statistics
    n = write(output/'repositories.jsonl.gz', sorted(results.values(),
              key=lambda r:(r['source_id'],r['url'])))
    (output/'repositories.json').write_text(json.dumps(details, indent=2, sort_keys=True)+'\n')
    print(n, 'repository records', Counter(o['source'] for o in results.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'evidence')
    parser.add_argument('--fetch', action='store_true', help='fetch the Hamburg record and USC catalogue if missing')
    args = parser.parse_args()
    build(args.cache, args.output, args.fetch)
