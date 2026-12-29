"""Reconcile individual tablet locators after assigning the BDTNS record."""
from __future__ import annotations

from collections import defaultdict
import csv
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import re


CHAPTER = Path(__file__).with_name('relations_molina.tsv')
DOI = '10.13173/9783447124522.265'
OIP = Path(__file__).resolve().parents[1]/'evidence'/'edition_oip104.jsonl.gz'
OIP_AUTHORITY = 'dad4257ec3ce7b579614aff3fa2bd81fe32da898487babe32c98d4a9e4e2d895'

# Only these exact tablet references are checked against CDLI's individual
# entries. A catalogue designation without a title may describe a work entry
# or a particular volume. Preserve that distinction.
CDLI_ENTRIES = {
    'P283838': ('Wilcke, C.', '2006', 'NABU 2006: 21', 'cdli:1693029', 276907067),
    'P283847': ('Wilcke, C.', '2006', 'NABU 2006: 21', 'cdli:1693029', 276907069),
    'P332496': ('Verderame, L.', '2005', 'James Madison University 01 (unpubl.)', 'cdli:117657', 275171242),
    'P332525': ('Dolan, C.', '2013', 'NABU 2013: 62', 'cdli:1718448', 276547063),
    'P332529': ('Sigrist, M.', '2003', 'NM 31.461 (unpubl.)', 'cdli:117688', 275171273),
    'P377065': ('Alivernini, S., Greco, A.', '2019', 'Nisaba 31-2 141', 'cdli:153809', 275205388),
}


@lru_cache(maxsize=1)
def tablet_checks():
    """Only these exact BDTNS readings have independent tablet-level support."""
    with Path(__file__).with_name('bdtns_tablet_checks.tsv').open(encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    by_id = {r['source_id']: r for r in rows}
    if len(by_id) != len(rows) or by_id.keys() & CDLI_ENTRIES.keys():
        raise ValueError('Ambiguous BDTNS tablet review')
    return by_id


@lru_cache(maxsize=1)
def cdli_entries():
    """Verify the exact CDLI publication and link on the corresponding tablet."""
    folder = OIP.parent
    records = folder/'cdli.jsonl.gz'
    works = folder/'cdli_works.jsonl.gz'
    if not records.is_file() or not works.is_file():
        return {}
    reviewed = tablet_checks()
    keys = {entry[3] for entry in CDLI_ENTRIES.values()} | {r['cdli'] for r in reviewed.values()}
    with gzip.open(works, 'rt', encoding='utf-8') as stream:
        by_key = {r['key']:r for r in map(json.loads, stream) if r['key'] in keys}
    result = {}
    with gzip.open(records, 'rt', encoding='utf-8') as stream:
        for row in map(json.loads, stream):
            pid = row['source_id']
            if pid in reviewed:
                rule = reviewed[pid]
                key, link = rule['cdli'], int(rule['link_id'])
                if (row.get('status') != 'confirmed' or str(by_key.get(key, {}).get('year')) != rule['cdli_year']
                        or not any(i['scheme'] == 'bdtns' and i['value'] == rule['bdtns']
                                   for i in row.get('identifiers', ()))):
                    continue
            elif pid in CDLI_ENTRIES:
                _, _, _, key, link = CDLI_ENTRIES[pid]
            else:
                continue
            for pub in row.get('publications', ()):
                if (pub.get('key'), pub.get('link_id')) == (key, link) and key in by_key:
                    if by_key[key].get('status') == 'confirmed':
                        result[pid] = pub, by_key[key]
    return result


def checked_reference(pid, ref, record, rule):
    """Identify a work without rewriting its source locator, author or date."""
    if (record.get('source_id') != pid or record.get('status') != 'confirmed'
            or record.get('object', {}).get('museum_no') != rule['museum_no']
            or not any(i['scheme'] == 'bdtns' and i['value'] == rule['bdtns']
                       for i in record.get('identifiers', ()))
            or any(ref.get(k) != rule[k] for k in ('key', 'year', 'authors', 'designation', 'reference', 'type'))
            or ref.get('key_issues') != rule['key_issues'].split('|')
            or hashlib.sha256(ref.get('citation', '').encode()).hexdigest() != rule['sha256']):
        return ref
    pub, work = cdli_entries().get(pid, ({}, {}))
    if (pub.get('status') not in ('asserted', 'confirmed') or pub.get('reference') != rule['cdli_reference']
            or pub.get('designation') != work.get('designation')):
        return ref
    # Fig. 7.1 points to the UNT edition of this text, not to an article
    # entry for the study in CDLI. Require the companion BDTNS edition too.
    if pid == 'P111747' and not any(
            p.get('key') == 'bdtns:B000453' and p.get('reference') == 'no. 32'
            and p.get('key_status') in ('asserted', 'confirmed') for p in record.get('publications', ())):
        return ref
    evidence = dict(source_id=pid, url=rule['source_url'], note=rule['basis'],
                    cdli_key=pub['key'], link_id=pub['link_id'], cdli_url=work['url'],
                    cdli_reference=pub['reference'], source_differences=ref['key_issues'])
    result = dict(ref, key_evidence=evidence, key_status='asserted', key_basis=rule['basis'])
    result.pop('key_issues')
    return result


def verify_cdli_entry(pid, ref):
    author, year, designation, key, link = CDLI_ENTRIES[pid]
    if (ref.get('authors'), ref.get('year'), ref.get('designation')) != (author, year, designation):
        return ref
    entry = cdli_entries().get(pid)
    if not entry:
        return ref
    pub, work = entry
    label = pub['designation']
    if label != work['designation']:
        return ref
    evidence = dict(source_id=pid, link_id=link, url=work['url'], reference=label)
    result = dict(ref, key=key, key_status='confirmed', key_evidence=evidence, url=work['url'])
    if key == 'cdli:153809':
        if (label, pub.get('reference'), work.get('year'), ref.get('key'), work.get('authors')) != (
                'Nisaba 31/2', '141', '2019', 'bdtns:B006832', ['Alivernini, Sergio', 'Greco, Angela']):
            return ref
        result['container'] = {field:ref[field] for field in ('key','key_status','key_basis','citation','url')}
        for field in ('key_issues', 'key_scope', 'citation'):
            result.pop(field, None)
        evidence.update(reference=label+' 141')
        if 'Greco, Piero' in work.get('details', {}).get('rdf', {}).get('Author', []):
            evidence['source_differences'] = ['CDLI API names Angela Greco and the RDF record names Piero Greco']
        result.update(key_basis='authors, year, part and exact item in CDLI', title=work['title'])
    else:
        if ref.get('key'):
            return ref
        result['key_scope'] = 'individual entry'
        result['source_url'] = ref['url']
        if key == 'cdli:1693029' and (label, work.get('year'), work.get('authors')) == (
                'NABU 2006/21', '2006', ['Wilcke, Claus']):
            result.update(key_basis='author, year and NABU note number in CDLI', title=work['title'])
        elif key == 'cdli:1718448' and label == 'Conlan, Christopher, NABU 2013/062':
            result.update(key_status='candidate', key_basis='year and NABU note number in CDLI',
                          key_issues=['BDTNS credits C. Dolan and CDLI names Christopher Conlan'])
        elif (label == designation.removesuffix(' (unpubl.)') and work.get('year') == 'nd'
              and work.get('authors', [''])[0].startswith(author.split(',')[0]+', ')):
            result.update(key_basis='author and exact inventory designation in CDLI',
                          key_status='asserted', key_year='nd')
        else:
            return ref
    return result


@lru_cache(maxsize=1)
def oip_sales():
    """Use only the edition's numbered §5.2 entries, excluding other mentions."""
    entries = {}
    if not OIP.is_file():
        return entries
    with gzip.open(OIP,'rt',encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            info = row['details']
            if 'number' not in info:
                continue
            number,page = info['number'],info['catalogue_page']
            work = row['publications'][0]
            loc = f'p. {page} no. {number}'
            if (loc in entries or row['source']!='edition_oip104' or row['status']!='confirmed'
                    or work['key']!='bdtns:B001115' or work['year']!='1991'
                    or not work['reference'].startswith('§5.2 '+loc+', ')
                    or not row['url'].endswith('#page='+str(page+18))):
                raise ValueError(f'Check OIP 104 sale document {number}')
            entries[loc] = dict(source_id=row['source_id'],locator_source=row['source'],url=row['url'],
                imprint=work['imprint_url'],volume=work['volume'],printed_designation=info['printed_designation'],
                page=page,number=number,cdli_anchor=info['cdli_anchor'])
    return entries


def verify_oip(pid,ref):
    if (ref.get('authors')!='Gelb, I.J., Steinkeller, P., Whiting, R.'
            or ref.get('key_issues')!=['year differs from bibliography']
            or (ref.get('year'),ref.get('key_year'))!=('1989','1991')
            or ref.get('designation')!='OIP 104, '+ref.get('reference','')
            or hashlib.sha256(ref.get('citation','').encode()).hexdigest()!=OIP_AUTHORITY):
        return ref
    match = oip_sales().get(ref['reference'])
    if not match or match['source_id']!=pid:
        return ref
    result = dict(ref,key_status='confirmed')
    result['key_evidence'] = dict(match,source_differences=result.pop('key_issues'))
    result['key_basis'] += ', 1991 text volume imprint, identical tablet, catalogue page and sale document number'
    return result


@lru_cache(maxsize=1)
def chapter_paragraphs():
    """Keep only unique reviewed entries that explicitly identify a P number."""
    entries = defaultdict(list)
    if not CHAPTER.is_file():
        return {}
    with CHAPTER.open(encoding='utf-8') as stream:
        for line,r in enumerate(csv.DictReader(stream,delimiter='\t'),2):
            para = re.fullmatch(r'¶([1-9][0-9]*)',r['locator'])
            if not para or not r['p_id']:
                continue
            pages = re.fullmatch(r'(\d{3})(?:–(\d{3}))?',r['pages'])
            if (not pages or not 265<=int(pages[1])<=int(pages[2] or pages[1])<=339
                    or not re.fullmatch(r'P\d{6}',r['p_id']) or not r['cited_as']):
                raise ValueError(f'Check {CHAPTER.name} line {line}')
            entries[(pages[1],para[1])].append(dict(
                source_id=r['p_id'],pages=r['pages'],paragraph=para[1],cited_as=r['cited_as'],
                index_line=line))
    return {k:v[0] for k,v in entries.items() if len(v)==1}


def verify_numbered_work(pid,ref,record=None):
    """Independent work identification requires agreement on every location."""
    if (record and ref.get('key_status') == 'candidate' and ref.get('status') not in ('candidate', 'unresolved')
            and (rule := tablet_checks().get(pid))):
        return checked_reference(pid, ref, record, rule)
    if pid in CDLI_ENTRIES:
        return verify_cdli_entry(pid, ref)
    if ref.get('key')=='bdtns:B001115' and ref.get('key_status')=='candidate':
        return verify_oip(pid,ref)
    if (ref.get('key')!='bdtns:B007499' or ref.get('key_status')!='candidate'
            or ref.get('key_evidence',{}).get('key')!='crossref:'+DOI
            or ref.get('key_issues')!=['year differs from bibliography']
            or (ref.get('year'),ref.get('key_year'))!=('2025','2026')):
        return ref
    hits = []
    if record and ref.get('reference') == 'p. 312 App. Text 2':
        return verify_appendix(pid, ref, record)
    for location in ref.get('reference','').split(', '):
        match = re.fullmatch(r'p\. (\d{3}) no\. ([1-9][0-9]*)',location)
        if not match:
            return ref
        entry = chapter_paragraphs().get((match[1],match[2]))
        if not entry or entry['source_id']!=pid or entry in hits:
            return ref
        hits.append(entry)
    # One physical record can have competing assignments. The caller passes
    # each assignment separately. Never mutate the shared source citation.
    result = dict(ref,key_status='confirmed',doi=DOI)
    result['key_evidence'] = dict(ref['key_evidence'],source_differences=result.pop('key_issues'),
                                  locator_source='relations_molina',paragraphs=hits)
    result['key_basis'] += ', matching tablet, starting page and paragraph in the published chapter'
    return result


def verify_appendix(pid, ref, record):
    """A numbered Appendix text has its own sequence, separate from paragraphs."""
    inventory = record.get('object', {}).get('museum_no')
    if (inventory != 'BM 095539' or not CHAPTER.is_file() or
            not any(i['scheme'] == 'bdtns' and i['value'] == '067371'
                    for i in record.get('identifiers', ()))):
        return ref
    with CHAPTER.open(encoding='utf-8') as stream:
        rows = [r for r in csv.DictReader(stream, delimiter='\t')
                if r['locator'] == 'Appendix, Text 2']
    if len(rows) != 1 or (rows[0]['p_id'], rows[0]['cdli_designation'], rows[0]['pages'],
                         rows[0]['cited_as']) != (pid, inventory, '312–313',
                         'BDTNS 067371 = BM 95539 = 1901-10-12-1192'):
        return ref
    result = dict(ref, key_status='confirmed', doi=DOI)
    result['key_evidence'] = dict(ref['key_evidence'], source_differences=result.pop('key_issues'),
                                  locator_source='relations_molina', appendix=rows[0])
    result['key_basis'] += ', appendix entry with matching P, BDTNS, inventory and page'
    return result
