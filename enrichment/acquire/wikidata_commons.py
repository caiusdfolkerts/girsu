"""Read Wikimedia Commons description pages only. Never fetch the media."""
from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import quote, urlsplit

from lxml import html

from ..common import compact

BASE = 'https://commons.wikimedia.org/wiki/'


def commons_url(kind, name):
    return BASE + kind + ':' + quote(name.replace(' ', '_'), safe='(),')


def page(cache, url):
    if not url.startswith((BASE+'File:', BASE+'Category:')):
        raise ValueError(f'Unexpected Commons endpoint {url}')
    name = url.split('/wiki/')[1].split(':')[0].lower()
    key = name + '-' + hashlib.sha256(url.encode()).hexdigest()[:16]
    body, info = cache.get(key, url, 'text/html')
    doc = html.fromstring(body.decode('utf-8'))
    if doc.xpath('//link[@rel="canonical"]/@href') != [url]:
        raise ValueError(f'Check Commons canonical URL for {url}')
    return doc, info


def values(doc, prop):
    """Commons MediaInfo statements, excluding deprecated and unknown values."""
    out = []
    for raw in doc.xpath('//*[@data-mw-property=$p]/@data-mw-statements', p=prop):
        for claim in json.loads(raw):
            snak = claim['mainsnak']
            if claim['rank'] == 'deprecated' or snak['snaktype'] != 'value':
                continue
            value = snak['datavalue']['value']
            if prop == 'P4092':
                methods = claim.get('qualifiers', {}).get('P459', [])
                if not any(t.get('datavalue', {}).get('value', {}).get('id') == 'Q13414952'
                           for t in methods):
                    continue
            out.append(value.get('id') if isinstance(value, dict) else value)
    return out


def rendering(doc, number):
    """Source view names are literal. A front view need not be the obverse."""
    captions = doc.xpath('//*[@class="wbmi-caption-value" and @lang="en"]/text()')
    meta = ' '.join(doc.xpath('//*[@id="mw_metadata"]//text()'))
    pattern = r'Hilprecht Collection Cuneiform Tablet (HS [0-9]+) (Top|Left|Front|Right|Bottom|Back) Side'
    match = re.fullmatch(pattern, captions[0]) if len(captions) == 1 else None
    if not match or match[1] != number or not re.search(r'\b' + re.escape(number) + r'\b', meta):
        raise ValueError(f'Check the Commons HS caption and PNG metadata for {number}')
    creators = values(doc, 'P170')
    contributors = values(doc, 'P767')
    if (creators != ['Q97924674'] or set(contributors) != {'Q102869220', 'Q119844948'}
            or not all(v in meta for v in ('GigaMesh', 'Heidelberg University', 'Hilprecht-Sammlung'))):
        raise ValueError(f'Unreviewed HS credits for {number}')
    if (set(values(doc, 'P275')) != {'Q18199165', 'Q20007257'}
            or doc.xpath('//*[@class="licensetpl_link"]/text()') != ['https://creativecommons.org/licenses/by/4.0']):
        raise ValueError(f'Check Commons licence statements for {number}')
    return dict(kind='rendering', face=match[2].lower(),
                credit='Hubert Mara (creator), Bartosz Ryszard Bogacz and Paul Victor Bayer '
                       '(contributors). GigaMesh, Heidelberg University. 3D source Hilprecht-Sammlung.',
                rights='Commons template lists CC BY 4.0. Commons P275 lists both CC BY-SA 4.0 and CC BY 4.0.',
                reference_urls=values(doc, 'P854'))


def photograph(doc, qid, inventory, met_id):
    """Check depicted object and distinguish artist of the artefact from photographer."""
    table = doc.xpath('//table[contains(@class,"fileinfotpl")]')
    ids = doc.xpath('//*[@id="fileinfotpl_art_id"]/following-sibling::td[1]')
    if len(ids) != 1 or ids[0].text_content().split(' (')[0].strip() != inventory:
        raise ValueError(f'Commons inventory mismatch at {qid}')
    if met_id:
        if values(doc, 'P3634') != [met_id] or 'Q160236' not in values(doc, 'P195'):
            raise ValueError('Check Commons Met object and collection')
        line, = doc.xpath('//*[@id="fileinfotpl_art_credit_line"]/following-sibling::td[1]')
        credit = 'The Metropolitan Museum of Art, ' + ' '.join(line.text_content().split())
    else:
        if values(doc, 'P180') != [qid]:
            raise ValueError(f'Check Commons depicts statement for {qid}')
        people = {s.strip().removeprefix('User:') for t in table
                  for s in t.xpath('.//a[starts-with(@href,"/wiki/User:")]/text()') if s.strip()}
        credit, = people
        if credit == 'Jastrow' and any('Marie-Lan Nguyen' in t.text_content() for t in table):
            credit = 'Marie-Lan Nguyen (Jastrow)'
    labels = [s.strip() for s in doc.xpath('//*[@class="licensetpl_short"]/text()') if s.strip()]
    if not labels:
        raise ValueError(f'No Commons licence template for {qid}')
    return dict(kind='photo', credit=credit, rights=' / '.join(labels))


def resource(doc, url, info, item, prop):
    """The SHA-256 digest describes HTML. P4092 is a reported checksum of the file."""
    media = doc.xpath('//div[@id="file"]//a[starts-with(@href,"https://upload.wikimedia.org/")]/@href')
    if not media:
        raise ValueError(f'No full-size file link at {url}')
    link = media[0].split('?')[0]
    if urlsplit(link).path.split('/')[-1] != url.split('/wiki/File:')[-1]:
        raise ValueError(f'Unexpected media filename at {url}')
    revision = doc.xpath('//*[contains(@class,"printfooter")]//a[contains(@href,"oldid=")]/@href')
    if item['collection_id'] == 829:
        desc = rendering(doc, item['number'])
    else:
        desc = photograph(doc, item['qid'], item['number'], item.get('met_id'))
        if variant := re.search(r'-(IMG_[0-9]+)-(black|white)\.jpg$', url):
            desc['label'] = variant[1].replace('_', ' ') + ', ' + variant[2] + ' variant'
    return compact(dict(**desc, url=link, file_page=url, status='asserted', property=prop,
                        file_page_sha256=info['sha256'], retrieved=info['retrieved'],
                        file_page_revision=revision[0].split('oldid=')[-1] if revision else None,
                        template_licenses=doc.xpath('//*[@class="licensetpl_link"]/text()'),
                        commons_P275=values(doc, 'P275'),
                        reported_file_sha1=next(iter(values(doc, 'P4092')), None)))


def images(cache, item, image_names, categories, existing):
    """Keep P18 sources even for files emitted by the separate Commons index."""
    urls = {commons_url('File', n): 'P18' for n in image_names}
    for category in categories:
        cat = commons_url('Category', category)
        doc, _ = page(cache, cat)
        paths = doc.xpath('//*[@id="mw-category-media"]//a[starts-with(@href,"/wiki/File:")]/@href')
        if doc.xpath('//*[@id="mw-category-media"]//a[contains(@href,"filefrom=")]'):
            raise ValueError(f'Check pagination in Commons category {cat}')
        for path in sorted(set(paths)):
            urls.setdefault(BASE+path.removeprefix('/wiki/'), 'P373')
    resources, shared = [], []
    for url, prop in sorted(urls.items()):
        if prop == 'P373' and url in existing:
            continue
        doc, info = page(cache, url)
        entry = resource(doc, url, info, item, prop)
        if url in existing:
            if existing[url] != entry['url']:
                raise ValueError(f'Commons media URL changed at {url}')
            shared.append(dict(file_page=url, property=prop,
                               template_licenses=entry['template_licenses'],
                               commons_P275=entry.get('commons_P275', [])))
        else:
            resources.append(entry)
    return resources, shared
