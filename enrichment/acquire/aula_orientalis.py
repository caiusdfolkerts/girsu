"""Rebuild checked article, index, dimension and figure references from Aula Orientalis."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re

from ..common import ROOT, compact, read, sha, write


TABLE = Path(__file__).with_suffix('.tsv')
UB = 'https://www.ub.edu/ipoa/wp-content/uploads/'
MOLINA = UB+'2021/07/19921AuOrMolina.pdf'
MANDER = UB+'2021/09/19982AuOrMander.pdf'
FELIU = UB+'2021/07/20171AuOrFeliu.pdf'
AMHERST = 'https://archive.org/details/amhersttabletsbe00pinc/page/n244/mode/1up'
DIGEST = {
    MOLINA:'e390adb346c699c8e9d5b05d672fdbd5ace623db75e3b1c3600daf5479686090',
    MANDER:'d8cd14534aeb9f13137723676ede07be4b46d3a3552a11fce98a0c9ad6d96e41',
    FELIU:'15f39cea374f18288e00213f3483ba1ee2a68248e933ffbb049a5053930dee0f',
}
RIGHTS = 'Aula Orientalis, Universitat de Barcelona. Link to the publisher’s copy. Rights remain with the holders.'
AUTHORS = {MOLINA:'M. Molina Martos',MANDER:'Pietro Mander',FELIU:'Lluís Feliu'}
PAGE_ONE = {MOLINA:87,MANDER:193,FELIU:85}
LAST_PAGE = {MOLINA:94,MANDER:247,FELIU:95}
WORK = {MOLINA:'bdtns:B000750',MANDER:'bdtns:B000858',FELIU:'bdtns:B006687'}
ISSUE = {MOLINA:('10','1992'),MANDER:('16','1998'),FELIU:('35/1','2017')}

# The two Santiago entries are explicitly tablet-plus-envelope objects.
# Each part retains the three measurements in the printed order.
SANTIAGO = {
    'P100882': (3,276472367,'p. 89 3','044','ix-xi/Š46','33 × 27 × 16','47 × 40 × 29'),
    'P100891': (4,276472373,'p. 90 4','053','xii-i-ii/Š48','45 × 35 × 18','54 × 44 × 30'),
}
# CDLI numbers are compared to further edition references independently of
# the article's own numbering where no inventory is printed in the heading.
CONCORDANCE = {
    1:('cdli:42566','231'), 3:('cdli:17304','HLC 277 (pl. 123)'), 5:('cdli:42566','233'),
    8:('cdli:42566','232'), 11:('cdli:42566','230'), 12:('cdli:42566','229'),
    18:('cdli:38258','60'), 23:('cdli:117703','291'), 31:('cdli:20625','224'),
    47:('cdli:7574','08'), 48:('cdli:30383','126'),
}
FIGURES = {25:(208,'reverse','line 10'),32:(212,'obverse','lines 4–5'),46:(222,'reverse','lines 22–23')}
DATE_DIFFERENCES = {
    18:'The heading gives day 25. Line 13, the translation and the distribution table give day 26.',
    28:'The heading and line 7 give day 14. The English translation on p. 210 gives day 2.',
    44:'The heading and line 23 give day 5. The English translation on p. 220 gives day 4.',
    48:'The heading gives day 8. Line 22, the translation and the distribution table give day 16.',
}
# In addition to the numbered texts the article mentions specific BM marks.
# An endpoint of a range is weaker evidence than an individual citation.
NOTES = {
    'P206226': ('BM 013872','BM 13,872',195,4,False),
    'P206227': ('BM 013859','BM 13,859',195,4,False),
    'P207994': ('BM 024570','BM 24570',213,12,False),
    'P316353': ('BM 015235','BM 15,235',195,4,True),
    'P207563': ('BM 102245','BM 102,245',195,4,True),
}
# Feliu n. 4 cites A. Dix on HLC numbers absent from two Chicago registers.
# The list is a historical report. It neither places the objects in Chicago
# nor proves that they were lost. Only fourteen have in-scope CDLI entries.
HLC_DIX = {15,18,21,22,24,44,86,107,168,171,208,263,279,284,298,320,324,335,353,377,402}
HLC_IN_SCOPE = {
    18:'P109896',21:'P109899',22:'P109900',24:'P109902',44:'P109922',86:'P109964',
    168:'P110043',171:'P110046',263:'P110137',284:'P110157',320:'P110191',
    324:'P110195',335:'P110206',402:'P110270',
}
SEAL_NOTES = {
    'P104943': (6,'022807','BAOM 2, p. 33 no. 80','cdli:12396','p. 33 80',275067817),
    'P135896': (7,'000673','TUT 302','cdli:42566','302',276804220),
}


def page_url(article,page):
    if not PAGE_ONE[article] <= page <= LAST_PAGE[article]:
        raise ValueError(f'Page outside article {page}')
    return article+'#page='+str(page-PAGE_ONE[article]+1)


def pages(span):
    if not re.fullmatch(r'\d{3}(?:–\d{3})?',span):
        raise ValueError(f'Invalid page span {span}')
    parts = span.split('–')
    start, stop = int(parts[0]), int(parts[-1])
    if not 196 <= start <= stop <= 228 or stop-start>1:
        raise ValueError(f'Outside Mander’s main editions {span}')
    return list(range(start,stop+1))


def publication(article, page, reference, kind='edition', formats=None):
    value,year = ISSUE[article]
    return compact(dict(key=WORK[article],key_status='confirmed',
                        key_basis='printed author, title, journal, volume and year',
                        designation='AuOr '+value+', '+reference,reference=reference,type=kind,
                        authors=AUTHORS[article],year=year,
                        url=page_url(article,page),formats=formats))


def resource(article,kind,page,**kw):
    return dict(kind=kind,work=WORK[article],url=page_url(article,page),printed_page=page,
                credit=AUTHORS[article]+', Aula Orientalis',rights=RIGHTS,**kw)


def base(article,pid,publication,basis,details,status='confirmed',**kw):
    details.update(article_url=article,scan_sha256=DIGEST[article])
    return compact(dict(source='aula_orientalis',source_id=pid,url=publication['url'],status=status,
                        basis=basis,publications=[publication],details=details,**kw))


def verify_anchor(record,key,ref,link=None):
    hits = [p for p in record.get('publications',()) if p['key']==key and p.get('reference')==ref
            and (link is None or str(p['link_id'])==str(link))]
    if len(hits)!=1:
        raise ValueError(f'Changed citation for {record["source_id"]}, {key} {ref}')
    return dict(cdli_key=key,cdli_reference=ref,cdli_link_id=hits[0]['link_id'])


def santiago(pid,record):
    n,link,ref,amherst,date,tablet,envelope = SANTIAGO[pid]
    anchor = verify_anchor(record,'cdli:12267',ref,link)
    prior = verify_anchor(record,'cdli:8213',amherst)
    if record.get('object',{}).get('artifact_type')!='tablet & envelope':
        raise ValueError(f'Check tablet and envelope record {pid}')
    first, edition, drawing = n+86,n+87,n+90
    label = f'no. {n}a–b, pp. {first}–{edition}, hand copies p. {drawing}'
    pub = publication(MOLINA,first,label,formats=['transliteration','translation','hand_copy'])
    obj = dict(collection='Facultad de Geografía e Historia, Universidad de Santiago de Compostela (1992)',
               artifact_type='tablet & envelope',provenience='Lagaš',
               dimensions=f'{n}a tablet {tablet}, {n}b envelope {envelope} (unit unstated)')
    parts = [dict(label=f'{n}a',part='tablet',dimensions=tablet),
             dict(label=f'{n}b',part='envelope',dimensions=envelope)]
    res = [resource(MOLINA,'transliteration',edition,coverage='tablet and envelope'),
           resource(MOLINA,'translation',edition,language='Spanish',coverage='tablet'),
           resource(MOLINA,'hand_copy',drawing,coverage='tablet, envelope and seal drawing')]
    prior.update(scope='envelope only',printed_plate='IV',figure_cited_by_molina=3 if n==3 else 2,
                 figure_in_pinches=2 if n==3 else 3,plate_url=AMHERST)
    details = dict(anchor,parts=parts,heading_date=date,measurements_page=first,previous_edition=prior,
                   collection_url=page_url(MOLINA,87))
    issues = [
        dict(kind='plate_figure_conflict',detail='Molina cites Amherst '+str(int(amherst))+
             ' plate IV figure '+str(prior['figure_cited_by_molina'])+'. Pinches labels it figure '+
             str(prior['figure_in_pinches'])+'.',url=AMHERST),
        dict(kind='bibliography_pagination_conflict',
             detail='BDTNS B000750 gives pp. 71–80. The issue prints the article on pp. 87–94.'),
    ]
    if n==3:
        issues.append(dict(kind='edition_number_conflict',
                           detail='The introduction on p. 87 names nos. 2 and 4 as previously published. '
                                  'The explicit Amherst 44 reference occurs under no. 3 on p. 89.'))
    return base(MOLINA,pid,pub,'exact CDLI item and explicit Amherst envelope number',
                details,object=obj,resources=res,issues=issues)


def main_entry(row,record):
    pid, number = row['source_id'], row['number']
    n = int(number)
    if record['source_id']!=pid or row['cdli_museum']!=record.get('object',{}).get('museum_no'):
        raise ValueError(f'Changed museum number for {pid}')
    if row['cdli_key']!='cdli:1653127':
        raise ValueError(f'Wrong article for {pid}')
    anchor = verify_anchor(record,row['cdli_key'],row['cdli_reference'],row['cdli_link_id'])
    label = row['printed_label']
    mark = re.search(r'(BM|PTS) (\d+)',label)
    if mark and not re.fullmatch(mark[1]+' 0*'+mark[2],row['cdli_museum']):
        raise ValueError(f'Heading conflicts with inventory {pid}')
    if n in CONCORDANCE:
        anchor['previous_edition'] = verify_anchor(record,*CONCORDANCE[n])
    elif not mark:
        raise ValueError(f'Missing corroboration for {pid}')
    text,translation = pages(row['text_pages']),pages(row['translation_pages'])
    start = text[0]
    if translation[0]<start or translation[0]>text[-1]+1:
        raise ValueError(f'Check translation span for {pid}')
    idx_page = int(row['index_page'])
    idx = dict(page=idx_page,url=page_url(MANDER,idx_page),entry=int(row['index_entry']),
               label=row['index_label'],edition_number=int(row['index_number']))
    if idx_page not in (193,194,195) or idx['edition_number']!={17:18,18:17}.get(n,n):
        raise ValueError(f'Check concordance on {pid}')
    ref = f'T.{number}, '+(f'p. {start}' if start==translation[-1] else f'pp. {start}–{translation[-1]}')
    fmt = ['transliteration','translation']
    if n in FIGURES:
        fmt.append('hand_copy')
    pub = publication(MANDER,start,ref,formats=fmt)
    transcribed = text[1:] if n in (24,44) else text
    res = [resource(MANDER,'transliteration',p)for p in transcribed]
    res.extend(resource(MANDER,'translation',p,language='English')for p in translation)
    if n in FIGURES:
        p,face,lines = FIGURES[n]
        res.append(resource(MANDER,'hand_copy',p,face=face,coverage=lines+' only'))
    table = dict(ration_table=236 if n<=9 else 237 if n<=34 else 238,
                 scribal_hands_table=239 if n<=10 else 240 if n<=37 else 241)
    if n<=52:
        table['annual_distribution_table'] = 228 if n<=9 else 229 if n<=32 else 230
    data = dict(anchor,printed_label=label,heading_date=row['date'],article_index=idx,
                heading_page=start,transliteration_pages=transcribed,translation_pages=translation,
                table_references={k:dict(page=p,url=page_url(MANDER,p)) for k,p in table.items()})
    obj,issues = {},[]
    size = row['dimensions']
    if size:
        if not mark or mark[1]!='BM' or size.count('*')!=1:
            raise ValueError(f'Unverified measurement convention for {pid}')
        data.update(printed_dimensions=size,measurement_unit_source='p. 196 n. 8',
                    unit_url=page_url(MANDER,196))
        obj['dimensions'] = size.replace(',','.').replace('*',' × ')+' cm'
        if 'x' in size:
            data['incomplete_dimensions'] = True
            issues.append(dict(kind='incomplete_dimensions',
                               detail='Mander leaves an unknown extent in the measurement.'))
    if n in (17,18):
        issues.append(dict(kind='edition_number_conflict',
                           detail='The index on p. 194 gives 17 to SAT 1 no. 60 and 18 to BM 21797. '
                                  'The edition gives T.17 to BM 21797 and T.18 to SAT 1 no. 60 (BM 20840).'))
    if n in (9,18):
        issues.append(dict(kind='publication_locator_difference',
                           detail='CDLI gives '+row['cdli_reference']+f'. Mander prints T.{number} on p. {start}.'))
    if n in DATE_DIFFERENCES:
        issues.append(dict(kind='printed_date_difference',detail=DATE_DIFFERENCES[n]))
    if n==48:
        issues.append(dict(kind='publication_locator_difference',
                           detail='BDTNS 001396 gives p. 222. The heading and text are on p. 223.'))
    basis = 'CDLI citation and '+('printed inventory mark' if mark else 'matching prior edition')
    return base(MANDER,pid,pub,basis,data,object=obj,resources=res,issues=issues)


def addendum(record):
    pid = 'P143060'
    anchor = verify_anchor(record,'cdli:27517','127',275082983)
    if record.get('object',{}).get('museum_no')!='Erm 04088':
        raise ValueError('Check Hermitage number for Mander T.12bis')
    anchor.update(printed_label='D’Agostino MVN 20 127',museum_no='Erm 4088',heading_date='[x]/VI/-')
    pub = publication(MANDER,242,'p. 242, §7 addendum T.12bis',formats=['transliteration','translation'])
    return base(MANDER,pid,pub,'printed Erm 4088 and MVN 20 no. 127',anchor,
                resources=[resource(MANDER,'transliteration',242),resource(MANDER,'translation',242,language='English')])


def note(pid,record,inventory):
    mark, printed, page, num, endpoint = NOTES[pid]
    if record.get('object',{}).get('museum_no')!=mark or inventory[mark]!=[pid]:
        raise ValueError(f'Check uniqueness of {mark}')
    label = f'p. {page} n. {num}, '+printed
    pub = publication(MANDER,page,label,'inventory range endpoint' if endpoint else 'mention')
    issues = []
    if endpoint:
        issues.append(dict(kind='inventory_range_boundary',
                           detail='The number bounds a group in a footnote. No intermediate numbers are assigned.'))
    return base(MANDER,pid,pub,'exact British Museum number unique in the corpus',
                dict(printed_mark=printed,cdli_museum=mark),status='candidate' if endpoint else 'confirmed',
                issues=issues)


def feliu(matched,hlc):
    observed = {n:[pid for pid,_ in entries] for n,entries in hlc.items()}
    if observed!={n:[pid] for n,pid in HLC_IN_SCOPE.items()}:
        raise ValueError(f'Check the HLC concordance for Feliu n. 4: {observed}')
    for n,pid in HLC_IN_SCOPE.items():
        rec = matched[pid]
        previous = verify_anchor(rec,'cdli:17304',hlc[n][0][1])
        report = dict(hlc_number=n,reported_by='Andrew Dix',cited_by='Lluís Feliu',
                      reference='pp. 86–87 n. 4',url=page_url(FELIU,86),
                      institution='Oriental Institute, University of Chicago',
                      reported_absent_from=['catalogue','accession file'],status='asserted')
        details = dict(previous_edition=previous,register_report=report)
        if n==44:
            if rec.get('object',{}).get('museum_no')!='Campalans 004':
                raise ValueError('Check the Campalans designation')
            verify_anchor(rec,'cdli:17304','HLC 044 (pl. 013)',276752921)
            details.update(verify_anchor(rec,'cdli:224785','p. 86-87 4',276752922))
            details.update(printed_p_id=pid,printed_bdtns='000920',printed_ids_note=5,
                           heading_date='Šulgi 46a/III/15',measurements_page=86,
                           collection_url=page_url(FELIU,85),
                           parts=[dict(part='envelope',dimensions='67 × 52 × 35',sealed=True,
                                       sealing_stage='before writing',state='opened'),
                                  dict(part='tablet',dimensions='53 × 42',sealed=False,
                                       visible_face='obverse',reverse_attached_to='envelope')],
                           seal_reading_revision=dict(reference='p. 87, commentary',line=4,
                                                      compared_with='Barton, HLC 44 pl. 13'))
            ref = 'Text 4, pp. 86–87 nn. 4–7, photographs and drawing pp. 92–93'
            pub = publication(FELIU,86,ref,formats=['transliteration','photo','drawing'])
            obj = dict(collection='Jordi Campalans, Barcelona (2017)',provenience='Ĝirsu',
                       acquisition='Purchase on the Barcelona antiquities market, reported for the collection on p. 85',
                       artifact_type='tablet & envelope',
                       dimensions='Envelope 67 × 52 × 35, tablet 53 × 42 (unit unstated)',
                       preservation='Three broken sides on the reverse of the opened envelope. '
                                    'The tablet reverse remained attached to the envelope.')
            res = [resource(FELIU,'transliteration',87,coverage='tablet obverse and seal'),
                   resource(FELIU,'photo',92,coverage='envelope, six views'),
                   resource(FELIU,'photo',93,coverage='envelope, seal impression detail'),
                   resource(FELIU,'drawing',93,coverage='seal design and inscription'),
                   resource(FELIU,'photo',93,face='obverse',coverage='tablet')]
            links = [dict(kind='same_seal',target=other,target_scheme='cdli',status='asserted',
                          identity_merge=False,evidence=f'Feliu p. 87 n. {v[0]} citing BDTNS {v[1]}',
                          url=page_url(FELIU,87)) for other,v in SEAL_NOTES.items()]
            yield base(FELIU,pid,pub,'explicit P number, BDTNS number and HLC 44 pl. 13',
                       details,object=obj,resources=res,relations=links)
            continue
        issues = []
        if n in (18,21):
            number = {18:'A32058',21:'A31693'}[n]
            if rec.get('object',{}).get('museum_no')!='OIM '+number:
                raise ValueError(f'Check reported HLC number {n}')
            discrepancy = f'Dix lists HLC {n} as missing from Chicago registers. CDLI gives OIM {number}.'
            if n==18:
                discrepancy+=' The note names A 32057–32059 as possible matches without assigning any of them.'
            issues.append(dict(kind='historical_register_discrepancy',detail=discrepancy))
        pub = publication(FELIU,86,f'pp. 86–87 n. 4, HLC {n}','mention')
        yield base(FELIU,pid,pub,'HLC number in the register report, unique CDLI citation',
                   details,issues=issues)
    for pid,(num,bid,label,key,ref,link) in SEAL_NOTES.items():
        prior = verify_anchor(matched[pid],key,ref,link)
        pub = publication(FELIU,87,f'p. 87 n. {num}, '+label,'seal comparison')
        yield base(FELIU,pid,pub,'explicit P number, BDTNS number and prior publication reference',
                   dict(printed_p_id=pid,printed_bdtns=bid,previous_edition=prior,
                        comparison_with='P109922',comparison_authority='BDTNS as cited by Feliu'))


def build(records,scans=None):
    if scans:
        for article,digest in DIGEST.items():
            src = scans/Path(article).name
            if sha(src)!=digest:
                raise ValueError(f'Changed scan {src.name}')
    with TABLE.open(encoding='utf-8') as f:
        rows = list(csv.DictReader(f,delimiter='\t'))
    sequence = set(range(1,57))
    for field in ('number','index_entry','index_number'):
        if len(rows)!=56 or {int(r[field]) for r in rows}!=sequence:
            raise ValueError(f'Incomplete Mander sequence {field}')
    wanted = ({r['source_id'] for r in rows}|set(SANTIAGO)|set(NOTES)|{'P143060'}
              |set(HLC_IN_SCOPE.values())|set(SEAL_NOTES))
    inventory = defaultdict(list)
    hlc = defaultdict(list)
    matched = {}
    for rec in records:
        pid = rec['source_id']
        if pid in wanted:
            matched[pid] = rec
        mark = rec.get('object',{}).get('museum_no','')
        if mark.startswith('BM '):
            inventory[mark].append(pid)
        for pub in rec.get('publications',()):
            if pub.get('key')=='cdli:17304':
                m = re.match(r'HLC\s+(\d+)\b',pub.get('reference',''))
                if m and int(m[1]) in HLC_DIX:
                    hlc[int(m[1])].append((pid,pub['reference']))
    if set(matched)!=wanted or len(wanted)!=80:
        raise ValueError('Missing or duplicated catalogue records')
    out = [main_entry(r,matched[r['source_id']]) for r in rows]
    out.extend(santiago(pid,matched[pid]) for pid in SANTIAGO)
    out.extend(note(pid,matched[pid],inventory) for pid in NOTES)
    out.append(addendum(matched['P143060']))
    out.extend(feliu(matched,hlc))
    return sorted(out,key=lambda r:r['source_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,default=ROOT/'evidence'/'cdli.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'aula_orientalis.jsonl.gz')
    parser.add_argument('--scans',type=Path,help='optional directory with all three publisher PDFs')
    args = parser.parse_args()
    print('Aula Orientalis records',write(args.output,build(read(args.cdli),args.scans)))


if __name__ == '__main__':
    main()
