"""Adam Falkenstein's court tablets and their concordances in NSGU I–III."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re

from ..common import ROOT, compact, normalize, read, sha, write
from .reported_works import legal_article


TABLE = Path(__file__).with_suffix('.tsv')
HASH = {
    1:'7b15115d11d66d73fce369348b754a79b484b0f888062782a8fad41f5169d526',
    2:'db03d50baac14f7eaa8329ad0958f708c5de5e6036572f363de82a8ada127367',
    3:'7e04acfd45ceb1620b26ed70c3b6d3626f9023ab99a71f20814a3395dc163b03',
}
VOLUMES = {
    1:('I','bdtns:B007653','009605840','Einleitung und systematische Darstellung','39','1956',12),
    2:('II','bdtns:B000332','009605841','Umschrift, Übersetzung und Kommentar','40','1956',6),
    3:('III','badw:009605842','009605842','Nachträge und Berichtigungen, Indizes und Kopien','44','1957',-1),
}
AUTHOR = 'Adam Falkenstein'
RIGHTS = 'CC BY 4.0'
LICENSE_URL = 'https://creativecommons.org/licenses/by/4.0/legalcode.de'
SERIES = 'Abhandlungen der Bayerischen Akademie der Wissenschaften, Philosophisch-historische Klasse, Neue Folge'
CASES = (
    (13,'I','judicial certification'),(29,'II','family law'),(42,'III','challenges to enslaved status'),
    (62,'IV','contested contracts'),(115,'V','claims to recover property or persons'),
    (119,'VI','forfeited pledges'),(147,'VII','miscellaneous'),(165,'VIII','undetermined'),
    (215,'IX','multi-case records'),(224,'X','tablet container labels'),
)
QUESTIONED = {3,4,5,8,57,59,61,92,93,94,95,119,128,133}
# The two displaced NG 2 links are evidence about cataloguing, not alternative
# permission to assign a translation, a date or a copy to the competing tablet.
DISPLACED = {
    46:('P111307','P111305','ITT III² 6416. The other tablet is ITT III² 6410.'),
    200:('P110250','P110019','HLC III pl. 143, HLb 381. HLC no. 143 is on pl. 18.'),
}
FRAGMENTS = {
    18:('ITT 2 960','ITT 3 6519'),63:('ITT 3 6560','ITT 5 6731'),67:('ITT 3 6541','ITT 5 6829'),
    82:('ITT 3 5246','ITT 3 6513'),86:('ITT 3 6593','ITT 3 6615'),101:('ITT 5 6724','ITT 5 6730'),
    108:('ITT 3 5262','ITT 5 6729'),113:('ITT 2 1010','ITT 5 6848'),191:('ITT 5 6838','ITT 5 6839'),
    204:('ITT 3 5276','ITT 3 6570'),211:('ITT 3 6518','ITT 3 6543'),
}
# Printed page of volume III and the corrected or discussed passage.
ADDENDA = {
    6:(7,'II p. 8 l. 2'),11:(7,'II p. 17 commentary on l. 14'),12:(7,'II p. 19 commentary on l. 3'),
    13:(7,'II p. 21 commentary on l. 8'),24:(7,'II p. 40 commentary on l. 11'),
    26:(7,'II p. 43 l. 7'),34:(7,'II p. 58 commentary on l. 17'),35:(7,'l. 31, under II p. 58 on no. 34'),
    37:(7,'II p. 63 commentary on l. 2'),38:(7,'II p. 64 commentary on l. 8'),
    43:(8,'II p. 73 commentary on l. 2'),67:(8,'II p. 110 commentary on l. 5'),
    68:(8,'II p. 112 commentary on l. 8'),70:(8,'II p. 114 ll. 9, 15, 16, 18'),
    76:(8,'II p. 125 l. 6'),84:(8,'II p. 139 translation of ll. 13, 15'),
    88:(8,'II p. 145 commentary l. 3'),90:(8,'II p. 149 commentary on l. 4'),
    101:(8,'II p. 166 commentary on l. 13'),104:(8,'II p. 171 commentary l. 7'),
    115:(8,'II p. 194 l. 9'),118:(8,'II p. 200 l. 4, recollation'),
    123:(9,'II p. 211 l. 12, see also III p. 5 on I p. 43 no. 31'),131:(9,'II p. 222 l. 2'),
    134:(9,'II p. 227 l. 18'),150:(9,'II p. 248 translation of l. 3'),161:(9,'II p. 258 l. 20'),
    167:(9,'II p. 265 commentary on ll. 10–11'),183:(9,'II p. 293 commentary on l. 10'),
    188:(9,'II p. 299 l. 13'),190:(9,'II p. 302 l. 14'),204:(9,'II p. 336 l. 15'),
    205:(9,'II p. 341 ll. 20, 34 and p. 342 l. 63'),208:(9,'II p. 355 l. 6'),
    209:(9,'II p. 355, pp. 9–10 on variants of L 11061, also correction to II p. 362 on III p. 10'),
    213:(10,'II p. 377 l. 11'),
}
PHYSICAL = {
    61:(98,'obverse, column I of a probably four-column tablet'),
    66:(107,'width 3.8 cm, obverse and reverse to be interchanged relative to the prior edition'),
    126:(216,'14.2 × 6.4 cm, unusually large script'),
    150:(249,'large tablet fragment, possibly four columns'),
    160:(256,'lower part of the tablet, obverse'),
    181:(288,'four-column tablet, reverse near the lower edge'),
    199:(325,'reverse near the lower edge'),
    206:(348,'full width 8.4 cm, surviving length 6.6 cm, at most three lines missing at the upper edge'),
}
COLLATION = {
    14:(21,'E. Sollberger checked the plaster cast in Lyon'),
    89:(146,'not collated'),106:(173,'not collated'),139:(235,'not collated'),149:(247,'not collated'),
    172:(274,'recollated by M. Çığ and H. Kızılyay'),
}
PAGES = {1:(1,153),2:(1,399),3:(5,27)}


def table(name=''):
    with TABLE.with_name(TABLE.stem+name+'.tsv').open(encoding='utf-8') as f:
        return list(csv.DictReader(f,delimiter='\t'))


def landing(v):
    return 'https://publikationen.badw.de/de/'+VOLUMES[v][2]


def leaf(v,no):
    return landing(v)+'/'+VOLUMES[v][2]+'.pdf#page='+str(no)


def scan(v,page):
    a,b = PAGES[v]
    if not a<=page<=b:
        raise ValueError(f'Unreviewed NSGU page {v} {page}')
    return leaf(v,page+VOLUMES[v][-1])


def pub(v,url,ref,category,**extra):
    roman,key,badw,subtitle,number,year,_ = VOLUMES[v]
    part = ('Erster','Zweiter','Dritter')[v-1]
    return compact(dict(key=key,key_status='confirmed',key_basis='BAdW title page, part, series and volume',
                        designation='NSGU '+roman+', '+ref,reference=ref,type=category,authors=AUTHOR,
                        title=f'Die neusumerischen Gerichtsurkunden. {part} Teil: {subtitle}',year=year,
                        publisher='Verlag der Bayerischen Akademie der Wissenschaften',address='München',
                        series=SERIES,number=number,badw_id=badw,url=url,work_url=landing(v),
                        scan_sha256=HASH[v],rights=RIGHTS,license_url=LICENSE_URL,**extra))


def resource(kind,url,label,**extra):
    return dict(kind=kind,url=url,label=label,credit=AUTHOR+', Bayerische Akademie der Wissenschaften',
                rights=RIGHTS,license_url=LICENSE_URL,**extra)


# Obverse and reverse numbers refer to the registered ATF. Quotations in
# the commentary can cover an entire short document.
QUOTATIONS = {
    'P111261': ('quotation', 'Letter corresponding to registered obv. 1–4 and rev. 1–3'),
    'P142180': ('quotation', 'Letter corresponding to registered obv. 1–4 and rev. 1–8'),
    'P142552': ('quotation', 'Marriage document corresponding to registered obv. 1–6 and rev. 1–6'),
    'P113301': ('excerpt', 'Lines 1–5, passage communicated by E. Sollberger'),
    'P332629': ('excerpt', 'Selected variants of L 11061 in the addenda to NSGU II no. 209'),
}
PLATE_NOTES = {
    81: 'The plate prints 5 and 6. The text in II p. 133 numbers them 5′ and 6′.',
    199: 'The plate prints III 14. The text in II p. 326 numbers it III 14′.',
}


def text_links(url,label,form,pid=None):
    results = []
    details, suffix = {}, ''
    if pid and form:
        scope, coverage = QUOTATIONS[pid]
        details = dict(scope=scope,coverage=coverage)
        if scope == 'excerpt':
            suffix = '_excerpt'
    if form in ('both','translation'):
        results.append(resource('translation'+suffix,url,label,language='German',**details))
    if form=='both':
        results.append(resource('transliteration'+suffix,url,label,language='Sumerian',**details))
    return results


def index_location(token):
    m = re.fullmatch(r'(\d+)(f{1,2}|[an]\d+(?:,\d+)?)?',token)
    if not m:
        raise ValueError(token)
    page,tail = m.groups()
    if tail and tail.startswith('f'):
        tail = ' '+tail+'.'
    elif tail:
        tail = (' with ' if tail.startswith('a') else ' ')+('nn. ' if ',' in tail else 'n. ')+tail[1:].replace(',',', ')
    return dict(reference='p. '+page+(tail or ''),url=scan(1,int(page)))


def anchor(line,record):
    pid = line['source_id']
    if record.get('object',{}).get('museum_no')!=line['museum_no']:
        raise ValueError('Inventory changed at '+pid)
    if line['anchor']=='museum_no':
        label = (line['index_b'].split(' ',1)[1] if 'index_b' in line
                 else line['printed_as'].split(',')[0])
        if normalize(line['museum_no'].removeprefix('Ist '))!=normalize(label):
            raise ValueError('Inventory disagreement at '+pid)
        return {'museum_no':line['museum_no']}
    expected = (line['anchor'],line['cdli_reference'],int(line['link_id']))
    if sum((p.get('key'),p.get('reference',''),p.get('link_id'))==expected
           for p in record.get('publications',()))!=1:
        raise ValueError('Missing or duplicated NSGU anchor at '+pid)
    return compact(dict(key=expected[0],reference=expected[1],link_id=expected[2],museum_no=line['museum_no']))


def citation(c,work,n):
    at = f"NSGU II p. {c['page']} no. {n}, {c['heading']}"
    target = c['reference']
    fields = {k:v for k,v in work.items() if k in ('authors','title','year','container','extent','url','key','key_status')}
    if work['id'] in ('dos', 'rad'):
        fields.update(legal_article(work['abbreviation'], target, work['year']))
    notice = fields.pop('key_basis', work.get('basis',''))
    if work['id']=='ra7':
        fields['key_issues'] = [notice]
    if work['key'].startswith('doi:'):
        fields['doi'] = work['key'][4:]
    if work['id']=='zaf':
        fields['doi'] = '10.1515/zava.1939.45.2-3.169'
    return compact(dict(**fields,designation=work['abbreviation']+', '+target,
                        reference=target,status='asserted',type='citation',scope=c['scope'],
                        key_basis=notice,cited_by=VOLUMES[2][1],cited_at=at,
                        citation_url=scan(2,int(c['page']))))


def issues(n):
    if n in DISPLACED:
        _,wrong,label = DISPLACED[n]
        yield dict(kind='publication_locator_conflict',target=wrong,work='cdli:52942',
                   detail=f'Printed NSGU II and III identify no. {n} with '+label+
                          ' CDLI attaches this number to '+wrong+'.')
    for index,key,detail in [
        (20,'inventory_conflict','NSGU II p. 32 equates RTC 289 with ITT II 759. CDLI gives a placeholder AO number.'),
        (23,'publication_locator_conflict','NSGU II p. 37 prints Bab III pl. IV no. 10. CDLI reference 4 23 differs.'),
        (24,'publication_locator_conflict','NSGU II pairs ITT V 6948 with a summary under no. 6951.'),
        (34,'publication_locator_conflict','Index C points to addenda for I p. 58. The correction on III p. 7 names II p. 58.'),
        (43,'publication_locator_conflict','NSGU II p. 72 prints RA VII, pp. 6 f. no. 5. Pratt indexes Genouillac in RA VIII.'),
        (53,'publication_locator_conflict','NSGU II assigns Di-tilla no. 4 to both nos. 53 and 86 at different pages.'),
        (66,'orientation_correction','NSGU II p. 107 n. 1 reverses the faces given by the prior edition.'),
        (86,'publication_locator_conflict','NSGU II assigns Di-tilla no. 4 to both nos. 53 and 86 at different pages.'),
        (100,'component_scope','The CDLI reference has a further unidentified component. NSGU names ITT V 6837.'),
        (126,'publication_locator_conflict','NSGU II p. 215 gives RTC 295 and ITT II 733. Compare Culbertson 2009, Appendix 1 p. 178, RTC 307 and L 734.'),
        (145,'publication_locator_conflict','NSGU II p. 242 gives Bab III pl. III no. 18. CDLI reference 2 7 also occurs for no. 171.'),
        (153,'publication_locator_conflict','II p. 251 points to pl. 15. The copies of lines 1′ and 2′ are on III pl. 14.'),
        (159,'publication_locator_conflict','NSGU II pairs ITT V 6947 with a summary under no. 6950.'),
        (211,'component_scope','The CDLI ITT 3 citation names 6518. NSGU and the CDLI inventory include 6543 too.'),
    ]:
        if index==n:
            yield dict(kind=key,detail=detail)


def main_entry(r,rec,earlier):
    n = int(r['number'])
    first,last = int(r['first']),int(r['last'])
    url = scan(2,first)
    ref = f'no. {n}, '+(f'pp. {first}–{last}' if first!=last else f'p. {first}')
    index_a = int(r['index_a'])
    index_b = []
    for item in r['index_b'].split('|'):
        page,label = item.split(' ',1)
        index_b.append(dict(page=int(page),label=label,url=scan(3,int(page))))
    section,category = next((s,c) for upto,s,c in CASES if n<=upto)
    detail = dict(number=n,cdli_anchor=anchor(r,rec),
                  ng2_link=dict(source_id=r['ng2_id'],link_id=int(r['ng2_link_id'])),
                  index_a=dict(page=index_a,url=scan(3,index_a)),index_b=index_b,
                  first_page=first,last_page=last,
                  subject=dict(section=section,category=category,topic=r['subject'],
                               status='candidate' if n in QUESTIONED else 'asserted'),
                  historical_date=dict(value=r['date'],url=url,
                     status='candidate' if re.search(r'[?\[]|oder',r['date']) else 'asserted'))
    obj,relations = {},[]
    pubs = [pub(2,url,ref,'edition')]
    resources = [resource('annotated_edition',url,'NSGU II '+ref)]
    resources.extend(text_links(url,'NSGU II '+ref,'both'))
    index_refs = ['A p. '+str(index_a),'B '+', '.join('p. '+str(i['page'])+' ('+i['label']+')' for i in index_b)]
    if r['index_c']:
        page = int(r['index_c'])
        locations = [index_location(t) for t in r['volume_i'].split()]
        index_refs.append('C p. '+str(page))
        detail['index_c'] = compact(dict(page=page,url=scan(3,page),volume_i=locations,
                                         additional_locator=r['other']))
        pubs.append(pub(1,locations[0]['url'],', '.join(x['reference'] for x in locations),'study',
                        status='asserted',cited_by=VOLUMES[3][1],cited_at=f'index C p. {page} no. {n}',
                        citation_url=scan(3,page)))
    pubs.append(pub(3,scan(3,index_a),f'no. {n}, '+', '.join(index_refs),'concordance'))
    for item in filter(None,r['plates'].split('|')):
        number,label = item.split(' ',1)
        plate = int(number)
        if not 1<=plate<=21:
            raise ValueError(item)
        link = leaf(3,178+plate)
        if label.startswith('see pl.'):
            detail.setdefault('plate_pointers',[]).append(dict(plate=plate,url=link,target=label))
            continue
        printed = f'pl. {plate}, no. {n}, '+label
        resources.append(compact(resource('hand_copy',link,'NSGU III '+printed,plate=plate,
                                          scope=label,coverage=PLATE_NOTES.get(n))))
        pubs.append(pub(3,link,printed,'hand_copy'))
    if n in ADDENDA:
        page,label = ADDENDA[n]
        pubs.append(pub(3,scan(3,page),f'addenda p. {page}, no. {n}, '+label,'correction'))
    if n in FRAGMENTS:
        left,right = FRAGMENTS[n]
        if '+' not in r['index_b'] or '+' not in r['museum_no']:
            raise ValueError('Fragment reference changed for '+str(n))
        detail['joined_fragments'] = dict(parts=[left,right],url=url,identity_merge=False)
        if n in (18,204):
            p,by = (30,'P. Koschaker') if n==18 else (339,'J. Klíma, drawing on P. Koschaker')
            detail['joined_fragments'].update(attribution=by,commentary_url=scan(2,p))
        relations.append(dict(kind='join',target=right,target_scheme='edition',from_component=left,
                              evidence='joined in the NSGU II text heading',status='asserted',url=url))
    if n in PHYSICAL:
        page,description = PHYSICAL[n]
        detail['physical_observation'] = dict(description=description,page=page,url=scan(2,page))
    if n in COLLATION:
        page,description = COLLATION[n]
        detail['collation'] = dict(description=description,page=page,url=scan(2,page))
    if n==66:
        obj['dimensions'] = 'width 3.8 cm'
    if n==126:
        obj['dimensions'] = '14.2 × 6.4 cm'
    if n==206:
        obj['dimensions'] = 'surviving length 6.6 cm, width 8.4 cm'
        detail['physical_observation']['reconstruction'] = dict(value='8.2 × 8.4 cm',status='candidate')
    if n in (14,208,210):
        detail['reported_in_1956'] = dict(original='missing',source='NSGU II preface p. III',url=leaf(2,3))
        if n==14:
            detail['reported_in_1956']['cast'] = 'plaster, Musée de la Faculté des Lettres de Lyon'
        pubs.append(pub(2,leaf(2,3),f'preface p. III, no. {n}','collection history'))
    if n in (169,204):
        relates = {'kind':'text_parallel','target_scheme':'cdli','status':'asserted','identity_merge':False,
                   'target':'P111161' if n==169 else 'P110964','url':scan(2,269),
                   'evidence':'NSGU II pp. 269, 339. No. 169 ll. 17–24 recur with variants in no. 204 ll. 14–21.'}
        relations.append(relates)
    if n==109:
        detail['historical_museum_no'] = dict(value='L 9009',url=url,source='II p. 179 and III p. 21')
    pubs.extend(earlier)
    return compact(dict(source='edition_nsgu',source_id=r['source_id'],url=url,status='confirmed',
                        basis='NSGU II heading, III concordance and CDLI inventory or earlier edition',
                        object=obj,publications=pubs,resources=resources,relations=relations,
                        details=detail,issues=list(issues(n))))


def mentions_entry(lines,rec):
    pid = lines[0]['source_id']
    pubs,links,items = [],[],[]
    indexed = set()
    for r in lines:
        v = int(r['volume'])
        page = int(re.match(r'\d+',r['page'])[0])
        url = scan(v,page)
        label = r['printed_as']
        ref = ('pp. ' if '–' in r['page'] or ' f.' in r['page'] else 'p. ')+r['page']+' ('+label+')'
        form = r['form']
        if form not in ('both','translation','') or r['status']!='confirmed':
            raise ValueError('Unreviewed mention '+pid)
        entry = compact(dict(volume=v,page=r['page'],printed_as=label,url=url,scope=r['scope'],
                             cdli_anchor=anchor(r,rec)))
        pubs.append(pub(v,url,ref,'excerpt' if form else 'citation',scope=r['scope']))
        links.extend(text_links(url,'NSGU '+VOLUMES[v][0]+' '+ref,form,pid))
        if r['index_c']:
            ix = int(r['index_c'])
            entry['index_c'] = dict(page=ix,url=scan(3,ix))
            if ix not in indexed:
                pubs.append(pub(3,scan(3,ix),f'index C p. {ix} ({label})','concordance'))
                indexed.add(ix)
        items.append(entry)
    detail = dict(mentions=items)
    if pid=='P142552':
        detail['duplicate_report'] = dict(url=scan(3,6),attribution='M. Çığ',
                                          description='Duplicate of L 11004 reported without an inventory number.')
    return compact(dict(source='edition_nsgu',source_id=pid,url=items[0]['url'],status='confirmed',
                        basis='Printed inventory or earlier edition with CDLI anchor',
                        details=detail,publications=pubs,resources=links))


def relation(rows,a,b,kind,status,detail,url):
    for source,target in ((a,b),(b,a)):
        rows[source].setdefault('relations',[]).append(dict(
            kind=kind,status=status,target=target,target_scheme='cdli',url=url,
            evidence=detail,identity_merge=False))


def build(records,scans=None):
    if scans is not None:
        for v in VOLUMES:
            if sha(Path(scans)/f'nsgu{v}.pdf')!=HASH[v]:
                raise ValueError('Unexpected BAdW scan, volume '+str(v))
    base,mentions,citations,authority = (table(t) for t in ('','_mentions','_citations','_works'))
    works = {w['id']:w for w in authority}
    numbered = {int(r['number']):r for r in base}
    groups = defaultdict(list)
    for r in mentions:
        groups[r['source_id']].append(r)
    wanted = {r['source_id'] for r in base}|set(groups)|{'P111305','P110019','P502343'}
    if (len(base),len(numbered),len(mentions),len(groups),len(citations),len(authority),
            len(works),len(wanted))!=(192,192,228,154,198,28,28,349):
        raise ValueError('NSGU coverage changed')
    anchors,ng2,inventories = {},[],defaultdict(list)
    labels = {normalize(r['museum_no']) for r in base+mentions if r['anchor']=='museum_no'}
    for rec in records:
        pid = rec['source_id']
        if pid in wanted:
            if pid in anchors:
                raise ValueError('Duplicate record '+pid)
            anchors[pid] = rec
        label = normalize(rec.get('object',{}).get('museum_no',''))
        if label in labels:
            inventories[label].append(pid)
        for p in rec.get('publications',()):
            if p.get('key')=='cdli:52942':
                ng2.append((int(p['reference'].split()[0]),pid,p['link_id']))
    if set(anchors)!=wanted or any(len(inventories[x])!=1 for x in labels):
        raise ValueError('Missing record or repeated museum mark')
    expected = [(n,r['ng2_id'],int(r['ng2_link_id'])) for n,r in numbered.items()]
    if sorted(ng2)!=sorted(expected):
        raise ValueError('CDLI NG 2 links changed')
    for n,r in numbered.items():
        pid,via = r['source_id'],r['ng2_id']
        if (pid,via)!=DISPLACED.get(n,(pid,pid,'',))[:2]:
            raise ValueError('NG 2 assignment changed at '+str(n))
    earlier = defaultdict(list)
    for c in citations:
        n = int(c['number'])
        r = numbered[n]
        if (r['source_id'],r['first'])!=(c['source_id'],c['page']):
            raise ValueError('Citation moved at '+str(n))
        earlier[n].append(citation(c,works[c['work']],n))
    if len(earlier)!=86:
        raise ValueError('Citation coverage changed')
    rows = {r['source_id']:main_entry(r,anchors[r['source_id']],earlier.get(n,[]))
            for n,r in numbered.items()}
    for pid,lines in groups.items():
        rows[pid] = mentions_entry(lines,anchors[pid])
    for n,(correct,wrong,label) in DISPLACED.items():
        r = numbered[n]
        rows[wrong] = dict(source='edition_nsgu',source_id=wrong,url=scan(2,int(r['first'])),
                           status='candidate',basis='Displaced CDLI NG 2 link only',
                           details=dict(ng2_link_id=int(r['ng2_link_id']),number=n),
                           issues=[dict(kind='publication_locator_conflict',target=correct,
                                       work='cdli:52942',detail=f'NSGU II no. {n} identifies '+correct+'. '+label)])
    alt = 'P502343'
    check = anchor(dict(source_id=alt,museum_no='Ist L 09009',anchor='cdli:223528',
                        cdli_reference='09009',link_id='277009076'),anchors[alt])
    rows[alt] = dict(source='edition_nsgu',source_id=alt,url=scan(3,21),status='candidate',
                     basis='Historical number also assigned to a separate CDLI record',
                     details=dict(cdli_anchor=check))
    pair = ('P133621',alt)
    note = 'NSGU II p. 179 and III pp. 19, 21 identify Bab III pl. VII no. 19 with L 9009. CDLI indexes the two separately.'
    relation(rows,*pair,'possible_identity','candidate',note,scan(3,21))
    for pid,target in (pair,pair[::-1]):
        rows[pid].setdefault('issues',[]).append(dict(kind='inventory_conflict',detail=note,target=target))
    relation(rows,'P332629','P134582','text_parallel','asserted',
             'NSGU III pp. 5, 6, 9–10 credits M. Çığ with the duplicate L 11061 of no. 209 (HS 1271). '
             'Variants include the month. See NSGU II pp. 355–362.',scan(3,9))
    return [rows[pid] for pid in sorted(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,default=ROOT/'evidence'/'cdli.jsonl.gz')
    parser.add_argument('--scans',type=Path,help='Optional directory with nsgu1.pdf, nsgu2.pdf, nsgu3.pdf for hash verification')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'edition_nsgu.jsonl.gz')
    args = parser.parse_args()
    rows = build(read(args.cdli),args.scans)
    print(write(args.output,rows),'records,',sum(len(r.get('publications',())) for r in rows),
          'publication references,',sum(len(r.get('resources',())) for r in rows),'resource links')


if __name__=='__main__':
    main()
