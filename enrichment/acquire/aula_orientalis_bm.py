"""Checked references to British Museum tablets in two AuOr articles."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re

from .aula_orientalis import RIGHTS, UB, verify_anchor
from ..common import ROOT, compact, read, sha, write


TABLE = Path(__file__).with_name('aula_orientalis_letters.tsv')
LETTERS = UB+'2021/09/19992000AuOr2Molina.pdf'
CIVIL = UB+'2021/12/20211AuOrCivilOct19F.pdf'
ARTICLE = 'https://www.ub.edu/ipoa/aula-orientalis/au-or-1999-2000-17-18/'
CIVIL_ISSUE = 'https://www.ub.edu/ipoa/aula-orientalis/au-or-2021-391/'
WORK_PAGE = 'https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts='
DIGEST = {LETTERS:'1a4f6294a216aa7ae3fc3b0a10f54953a4922e3c063ed5e0354531ee254af60e',
          CIVIL:'159434fded2718ef03b23dcc8f7bc2034e2c907d2063a18edf576e170db80376'}
# The journal PDF repeats 219 at leaves 5 and 6. It ends on p. 223.
# Never extrapolate links to pp. 224–228 from the issue's contents list.
PAGES = {215:1,216:2,217:3,218:4,219:5,220:7,221:8,222:9,223:10}
MOLINA = 'bdtns:B000857'
LETTER_TITLE = 'Neo-Sumerian Letter-Orders in the British Museum. I'
SOURCE = 'aula_orientalis_bm'
PRIOR = {
    'TCS 1':'B000400','LEM':'B000765','SNAT':'B000975','CBT 2':'B000817',
    'MTBM':'B000977','SAT 1':'B000771','JRAS 1939':'B000246','OA 7':'B000411',
    'BiOr 26':'B000418','ASJ 9':'B000661','ASJ 2':'B000550',
}


def page_url(page):
    if page not in PAGES:
        raise ValueError(f'No scan for Molina p. {page}')
    return LETTERS+'#page='+str(PAGES[page])


def citations(row,loc,url):
    """Report the editions named by Molina separately from his own entry."""
    for part in filter(None,row['printed_editions'].split(';')):
        bkey,title,ref = part.split('|')
        if PRIOR.get(title)!=bkey or not ref:
            raise ValueError(f'Unexpected publication {part}')
        yield dict(key='bdtns:'+bkey,key_status='confirmed',key_basis='named publication in Molina’s catalogue',
                   designation=title+(', ' if ref.startswith('p. ') else ' ')+ref,reference=ref,
                   url=WORK_PAGE+bkey,status='asserted',type='citation',cited_by=MOLINA,
                   cited_at=loc,citation_url=url)


def letter(row,record):
    pid = row['p_id']
    page = int(row['page'])
    copy = int(row['hand_copy']) if row['hand_copy'] else None
    item = int(row['item']) if row['item'] else None
    label = row['inventory']
    url = page_url(page)
    loc = f'p. {page}'+(' n. 1' if page==215 else '')+', '+label
    if item:
        loc+=f', no. {item}'
    anchor = verify_anchor(record,row['cdli_work'],row['cdli_ref'],int(row['link_id']))
    details = dict(printed_mark=label,cdli_museum=record['object']['museum_no'],
                   catalogue_page=page,catalogue_url=url,article_url=LETTERS,issue_url=ARTICLE,
                   scan_sha256=DIGEST[LETTERS],**anchor)
    if row['seal']:
        if row['seal']!='Seal' or page==215:
            raise ValueError(f'Check seal label {pid}')
        details['seal_reported']=True
    if row['date']:
        details['date_label']=row['date']
    bibliography = list(citations(row,loc,url))
    if item:
        ref = re.fullmatch(r'p\. (\d+) (\d+)',row['cdli_ref'])
        if not (row['cdli_work']=='cdli:51936' and ref and int(ref[2])==item
                and (int(ref[1])==copy if copy else 224<=int(ref[1])<=228)):
            raise ValueError(f'Check Molina plate reference {pid}')
        details['number']=item
    elif not bibliography or copy:
        raise ValueError(f'Check unnumbered catalogue reference {pid}')
    resources = []
    issues = []
    if copy:
        copy_url = page_url(copy)
        details.update(hand_copy_page=copy,hand_copy_url=copy_url)
        if copy==219:
            details['duplicate_scan_leaf']=LETTERS+'#page=6'
        loc+=f', hand copy p. {copy}'
        resources.append(dict(kind='hand_copy',work=MOLINA,url=copy_url,printed_page=copy,
                              credit='Manuel Molina, Aula Orientalis 17–18',rights=RIGHTS,
                              coverage='obverse and reverse',number=item,printed_scale='1:1'))
    elif item:
        details['hand_copy_status']='outside available journal PDF'
        issues.append(dict(kind='incomplete_scan',
                           detail='The issue contents give pp. 215–228. The journal PDF ends at p. 223. '
                                  'The number and inventory were checked on p. 217.'))
    main = compact(dict(key=MOLINA,key_status='confirmed',key_basis='printed title, author, volume and pages',
                        designation='AuOr 17–18, '+loc,reference=loc,url=url,
                        title=LETTER_TITLE,authors='Manuel Molina',year='1999–2000',
                        type='edition' if item else 'cataloguing',formats=['hand_copy'] if copy else None))
    return compact(dict(source=SOURCE,source_id=pid,url=url,status='confirmed',
                        basis='unique BM inventory and matching numbered publication in CDLI',
                        object={'genre':'letter-order'},details=details,publications=[main,*bibliography],
                        resources=resources,issues=issues))


def civil(record):
    # Civil prints the page but no object number. Require the exact indexed
    # ASJ page in addition to the direct BDTNS citation in this instance.
    anchor = verify_anchor(record,'cdli:10142','p. 229 118',275065497)
    if record.get('object',{}).get('museum_no')!='BM 109098' or not any(
            x.get('scheme')=='bdtns' and x['value']=='038104' for x in record.get('identifiers',())):
        raise ValueError('Check the BM/BDTNS concordance for Civil n. 10')
    url = CIVIL+'#page=4'
    loc = 'p. 66 n. 10'
    pub = dict(key='bdtns:B007553',key_status='confirmed',
               key_basis='printed title, author, volume and year',designation='AuOr 39/1, '+loc,
               reference=loc,type='study',authors='Miguel Civil',year='2021',url=url,
               title='“Watering by Foot”: GEN 36-37 and Parallels')
    return dict(source=SOURCE,source_id='P102623',status='confirmed',url=url,
                basis='ASJ 17 p. 229 is unique in the corpus and BDTNS 038104 explicitly cites this note',
                publications=[pub],
                details=dict(printed_citation='ASJ 17 229',article_url=CIVIL,issue_url=CIVIL_ISSUE,
                             scan_sha256=DIGEST[CIVIL],printed_pages='63–71',contents_pages='63–72',
                             cross_reference='https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=038104',
                             printed_item_number=False,topic='irrigation terminology and sign reading',**anchor),
                issues=[dict(kind='publication_pagination_difference',
                             detail='BDTNS B007553 reports p. 63. The PDF has pp. 63–71. '
                                    'The issue contents give pp. 63–72.')])


def build(records,scans=None):
    if scans:
        for article,digest in DIGEST.items():
            src = scans/Path(article).name
            if sha(src)!=digest:
                raise ValueError(f'Changed scan {src.name}')
    with TABLE.open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f,delimiter='\t'))
    wanted = {r['p_id'] for r in rows}
    items = {int(r['item']) for r in rows if r['item']}
    if (len(rows)!=101 or len(wanted)!=101 or items!=set(range(1,41))-{3}
            or sum(bool(r['hand_copy']) for r in rows)!=21
            or Counter(r['page'] for r in rows)!={'215':5,'216':49,'217':47}):
        raise ValueError('Incomplete Molina catalogue')
    inv = defaultdict(list)
    matched = {}
    cited = set()
    asj = []
    for record in records:
        pid = record['source_id']
        if pid in wanted or pid=='P102623':
            matched[pid] = record
        mark = record.get('object',{}).get('museum_no','')
        if mark.startswith('BM '):
            inv[mark].append(pid)
        for ref in record.get('publications',()):
            if ref['key']=='cdli:51936':
                cited.add(pid)
            if ref['key']=='cdli:10142' and re.search(r'\b229\b',ref.get('reference','')):
                asj.append(pid)
    if (cited!={r['p_id'] for r in rows if r['item']} or asj!=['P102623']
            or set(matched)!=wanted|{'P102623'}):
        raise ValueError('Review coverage of the British Museum reports')
    out = []
    for row in rows:
        pid = row['p_id']
        mark = re.fullmatch(r'BM (\d{5})',row['inventory'])
        if not mark or inv['BM 0'+mark[1]]!=[pid]:
            raise ValueError(f'Check BM inventory for {pid}')
        out.append(letter(row,matched[pid]))
    out.append(civil(matched['P102623']))
    return sorted(out,key=lambda r:r['source_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,default=ROOT/'evidence'/'cdli.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'aula_orientalis_bm.jsonl.gz')
    parser.add_argument('--scans',type=Path,help='optional directory with both publisher PDFs')
    args = parser.parse_args()
    print('AuOr British Museum records',write(args.output,build(read(args.cdli),args.scans)))


if __name__ == '__main__':
    main()
