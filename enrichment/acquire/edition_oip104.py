"""Printed OIP 104 sale document concordances and additional line citations."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from ..common import ROOT, compact, normalize, read, sha, write


TABLE = Path(__file__).with_suffix('.tsv')
KEY = 'bdtns:B001115'
PDF = ('https://isac-assets.s3.amazonaws.com/isac-publications/oip104_text.pdf'
       '?VersionId=GjXcNjK8AIiZYvc3lC7Kjk1sokiIHptg')
LANDING = 'https://isac.uchicago.edu/publications/earliest-land-tenure-systems-ancient-kudurrus'
HASH = '6b3428cd492a52362d24d78ce6a613d29d37388696ee758942ccdc2ca93177a6'
CREDIT = 'Ignace J. Gelb, Piotr Steinkeller and Robert M. Whiting, Jr.'
RIGHTS = '© 1991 The University of Chicago. All rights reserved.'
TITLE = 'Earliest Land Tenure Systems in the Near East: Ancient Kudurrus'
# Page references concern sale document numbers. In the same volume a bare
# number may instead denote an ancient kudurru, another edition or a price.
TOPICS = [
    ('animal sales', {14:[348]}),
    ('occupations', {19:[203,348,357,367],20:[356]}),
    ('operative section', {208:[203],210:[248,259,270,280,294,326,342,346,348,354],211:[356,357,358,367]}),
    ('objects of sale', {215:[248,270],216:[203,280,294,342,346,348,354,356,357,358,367]}),
    ('price terminology', {217:[354,357,367],218:[248,259,342,354,356,358,367],219:[270,294,346]}),
    ('purchase and sale terminology', {229:[203,354,367],230:[203,356,357,358],
        231:[248,259,270,280,294],232:[326,342,346,348,367]}),
    ('witnesses', {232:[346],233:[259,270,280,294,326,342,348,354,356,357,358,367],
                   234:[203,342,348,354,356,357]}),
    ('guarantors', {236:[294]}),
    ('final clauses', {239:[248,294,356],240:[203],244:[356],
                      245:[248,259,294,326,346,354,356],246:[357],247:[270],248:[270,342,348]}),
    ('date notations', {249:[270]}),
    ('sealing', {249:[270,280,356],250:[342,356]}),
    ('means of payment', {292:[280],295:[203,270]}),
]
ROLES = {203:('seller','archivist'),348:('buyer','overseer'),356:('seller','MAR.TU'),
         357:('seller','farmer'),367:('buyer','dub-sar-maḫ')}
ADDITIONAL = {354:'Lagash',356:'Lagash',357:'Lagash',358:'Lagash',367:'Lagash',346:'Nippur'}
PLATES = {259:(8,100),326:(1,9)}
NAMES = {280:'man',294:'girl',342:'man',346:'woman',348:'yoke ox(?)',354:'man',
         356:'man, woman, children',357:'woman',358:'woman',367:'two boys(?)'}


# These discussions give a group of numbered documents without naming the
# individual member. Attach context only to the independently collated items.
GROUPS = {210: ((247, 330),), 216: ((184,203), (271,315), (341,347), (356,359), (361,367))}


def location(number, page, topic):
    group = next((f"nos. {lo}–{hi}" for lo,hi in GROUPS.get(page, ()) if lo <= number <= hi), None)
    tentative = (page == 233 and number in (280,326)) or (page == 216 and number == 348)
    return compact(dict(topic=topic, page=page, url=scan(page), printed_group=group,
                        qualification="tentative" if tentative else None))


def scan(page):
    if not 1<=page<=296:
        raise ValueError(f'Unreviewed OIP 104 page {page}')
    return PDF+'#page='+str(page+18)


def publication(page,reference,kind):
    return dict(key=KEY,key_status='confirmed',key_scope='Text volume',
                key_basis='authors, title, series and volume on publisher title page',
                authors=CREDIT,title=TITLE,volume='Text',year='1991',
                series='The University of Chicago Oriental Institute Publications',number='104',
                publisher='The Oriental Institute of the University of Chicago',address='Chicago',
                isbn='0-918986-56-7',issn='0069-3367',lccn='89-50396',
                designation='OIP 104, Text, '+reference,reference=reference,type=kind,
                url=scan(page),work_url=LANDING,scan_sha256=HASH,rights=RIGHTS,
                imprint_url=PDF+'#page=4')


def citation_of_plate(page,number):
    plate,text = PLATES[number]
    ref = f'pl. {plate} no. {text}'
    return dict(key='badw:009605842',key_status='confirmed',
                key_basis='NSGU volume III identified in BAdW Abhandlungen N.F. 44',
                designation='NSGU III '+ref,reference=ref,type='citation',status='asserted',
                title='Die neusumerischen Gerichtsurkunden. Nachträge und Berichtigungen, Indizes und Kopien',
                authors='Adam Falkenstein',year='1957',url='https://publikationen.badw.de/de/009605842',
                cited_by=KEY,cited_at=f'§5.2 p. {page} no. {number}',citation_url=scan(page))


def check_anchor(line,record):
    pid = line['source_id']
    if record.get('object',{}).get('museum_no')!=line['museum_no']:
        raise ValueError('Inventory changed at '+pid)
    if line['anchor']=='museum_no':
        if normalize(line['museum_no'])!=normalize(line['designation']):
            raise ValueError('Non-matching OIP 104 museum mark at '+pid)
        return {'museum_no':line['museum_no']}
    expected = (line['anchor'],line['cdli_reference'],int(line['link_id']))
    if sum((p.get('key'),p.get('reference'),p.get('link_id'))==expected
           for p in record.get('publications',()))!=1:
        raise ValueError('Missing or duplicated OIP 104 edition anchor at '+pid)
    return dict(key=expected[0],reference=expected[1],link_id=expected[2],museum_no=line['museum_no'])


def concordance(line,record):
    page,number = int(line['pages']),int(line['number'])
    where = line['provenience']
    place = where if where!='Unknown' else None
    detail = dict(catalogue_page=page,number=number,printed_designation=line['designation'],
                  printed_provenience=where,sale_object=line['sale_object'],language='Sumerian',
                  operative_section=line['section'],cdli_anchor=check_anchor(line,record))
    obj = compact(dict(period='Sargonic' if number==203 else 'Ur III',provenience=place,
                       museum_no=line['designation'] if number==270 else None,genre='sale document'))
    issues = []
    if number==203:
        issues.append(dict(kind='period_conflict',detail='OIP 104 §5.2 lists Sargonic. CDLI lists Ur III.'))
    if where.startswith('Nippur'):
        issues.append(dict(kind='provenience_conflict',detail='OIP 104 §5.2 lists '+where+
                           '. CDLI lists Girsu (mod. Tello).'))
    if number in (248,346):
        issues.append(dict(kind='publication_locator_conflict',work='cdli:49508',
                           detail='OIP 104 cites '+line['designation']+
                           '. CDLI gives '+line['cdli_reference']+' for the same ZA 53 item.'))
    if number in ADDITIONAL:
        # Keep the vocabulary of each section. Do not equate settlement,
        # region and the catalogue's provenience field.
        p = 210 if number in (346,354) else 211
        detail['place_in_chapter_6'] = dict(value=ADDITIONAL[number],page=p,url=scan(p))
    if number in ROLES:
        role,label = ROLES[number]
        p = 20 if number==356 else 19
        detail['role'] = dict(party=role,designation=label,page=p,url=scan(p))
    if number==270:
        detail['date_formula'] = dict(present=False,page=249,url=scan(249))
    if number in (270,280,356):
        detail['sealing'] = dict(by='seller',page=249,url=scan(249))
    if number==342:
        detail['self_sale'] = True
        detail['envelope'] = dict(location='missing',page=250,url=scan(250),
                                  sealing=dict(by='father',status='candidate',basis='authors’ reconstruction'))
    if number==356:
        detail['envelope'] = dict(sealing=dict(by='son of principal seller',role='co-seller'),
                                  page=250,url=scan(250))
        if not any((p.get('key'),p.get('reference'),p.get('link_id'))==
                   ('cdli:30694','pl. 14 no. 25',276978829) for p in record['publications']):
            raise ValueError('Missing second OIP 104 anchor for no. 356')
        detail['additional_anchor'] = dict(key='cdli:30694',reference='pl. 14 no. 25',link_id=276978829)
    topics = [('§5.2 catalogue',page)]
    topics += [('§5.3 concordance',int(p)) for p in line['concordance'].split(',')]
    topics += [(topic,p) for topic,index in TOPICS for p,numbers in index.items() if number in numbers]
    if line['table_page']:
        p = int(line['table_page'])
        topics.append(('§8.3 sale table',p))
        detail['sale_table'] = compact(dict(page=p,url=scan(p),description=NAMES.get(number)))
    detail['locations'] = [location(number,p,t) for t,p in sorted(topics,key=lambda z:(z[1],z[0]))]
    ref = f'§5.2 p. {page} no. {number}, §5.3 '+('pp. ' if ',' in line['concordance'] else 'p. ')
    ref += line['concordance'].replace(',',', ')
    if line['table_page']:
        ref += ', §8.3 p. '+line['table_page']
    pubs = [publication(page,ref,'catalogue')]
    if number in PLATES:
        pubs.append(citation_of_plate(page,number))
    basis = ('museum mark unique within corpus, allowing CDLI zero padding' if number==270
             else 'printed edition and item matched to CDLI publication link')
    return compact(dict(source='edition_oip104',source_id=line['source_id'],url=scan(page),
                        status='confirmed',basis=basis,object=obj,details=detail,
                        publications=pubs,issues=issues))


def mention(line,record):
    pages = [int(p) for p in line['pages'].split(',')]
    locator = ('pp. ' if len(pages)>1 else 'p. ')+', '.join(map(str,pages))+' ('+line['designation']+')'
    detail = dict(printed_designation=line['designation'],cdli_anchor=check_anchor(line,record),
                  locations=[dict(page=p,url=scan(p),topic=line['section']) for p in pages])
    return dict(source='edition_oip104',source_id=line['source_id'],url=scan(pages[0]),
                status='confirmed',basis='printed edition and item matched to CDLI publication link',
                details=detail,publications=[publication(pages[0],locator,'citation')])


def build(records,scans=None):
    if scans and sha(scans/'oip104_text.pdf')!=HASH:
        raise ValueError('Changed OIP 104 text volume')
    with TABLE.open(encoding='utf-8') as stream:
        lines = list(csv.DictReader(stream,delimiter='\t'))
    wanted = {r['source_id']:r for r in lines}
    if (len(wanted)!=len(lines) or len(wanted)!=21 or
            len({r['number'] for r in lines if r['number']})!=15):
        raise ValueError('Changed OIP 104 concordance scope')
    result,inventory = [],[]
    for record in records:
        pid = record['source_id']
        mark = record.get('object',{}).get('museum_no','')
        if mark and mark.startswith('BM ') and normalize(mark)=='bm 15464':
            inventory.append(pid)
        if pid in wanted:
            row = wanted[pid]
            result.append((concordance if row['number'] else mention)(row,record))
    if (inventory!=['P129981'] or len(result)!=len(wanted) or
            {r['source_id'] for r in result}!=set(wanted)):
        raise ValueError('Missing or duplicated OIP 104 tablet or BM mark')
    return sorted(result,key=lambda r:r['source_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,default=ROOT/'evidence'/'cdli.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'edition_oip104.jsonl.gz')
    parser.add_argument('--scans',type=Path,help='optional directory with oip104_text.pdf')
    args = parser.parse_args()
    print('OIP 104 records',write(args.output,build(read(args.cdli),args.scans)))


if __name__ == '__main__':
    main()
