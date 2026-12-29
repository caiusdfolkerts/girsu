"""Reconcile the six printed Girsu P numbers in Sumerisch I–III (2023)."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, read, sha, write


BASE = 'https://epub.ub.uni-muenchen.de/'
SOURCE = 'https://bdtns.cesga.es/resultado_bibliografia_img.php?id_bdts='
WS = 'Walther Sallaberger'
LCI = 'Laurent Colonna d’Istria'
RIGHTS = ('© PeWe-Verlag, Laurent Colonna d’Istria and Walther Sallaberger, 2023. '
          'LMU publisher PDF, CC BY-NC-ND. Third-party images retain their own credits and rights.')
LABEL = 'Sumerisch: Eine Einführung in Sprache, Schrift und Texte. Band '
DOI = {v:'10.5282/ubm/epub.'+str(105073+v) for v in (1,2,3)}
KEY = {1:'doi:'+DOI[1], 2:'bdtns:B007485', 3:'bdtns:B007484'}
TITLE = {1:'Die sumerische Sprache',2:'Sumerische Texte in Keilschrift. Zeichenlisten',
         3:'Die Texte in Bearbeitung. Glossar'}
VOLUME = {1:'I', 2:'II', 3:'III'}
ISBN = {1:'978-3-935012-56-0',2:'978-3-935012-57-7',3:'978-3-935012-58-4'}
PAGES = {1:(1,178),2:(179,316),3:(317,440)}
FILE = {1:'Sallaberger_Sumerisch_Band_1.pdf',2:'Colonna_Sumerisch_Band_2.pdf',
        3:'Sallaberger_Sumerisch_Band_3.pdf'}
HASH = {
    1:'f1c87bc1d5b4d1fc149eabeda5b8705e2147991713b9f108663e17984b9214f2',
    2:'3e3d3274728a33007b977942ac0413d398b0c8799430cb0c8f5b5282f9bf0f9f',
    3:'7b4475e91779d1051cd6ec15aaac1dad8eab8e8cf0587b19a3b9e9e4f51803a8',
}

# Vol. II prints each P, BDTNS number, inventory, prior edition and copy.
# Dimensions are in printed order. Vol. III supplies the section, numbered
# lines and the translation. A heading can be on the preceding page.
TEXTS = {
    33:('P145702','015141','MAH 16268','MAH 16268',259,'4 × 3,5 cm',(364,364),400),
    34:('P145700','015139','Ist L 00866 & MAH 16278','MAH 16278 (Tontafel), L 866 (Hülle)',
        260,'4 × 3,5 cm',(364,365),400),
    35:('P145596','047626','BM 024108','BM 24108',261,'4,8 × 4,2 × 1,9 cm',(365,366),400),
    36:('P129868','015130','BM 014745','BM 14745',261,'4,4 × 3,8 × 1,6 cm',(366,366),400),
    43:('P128443','000730','Ist L 00748','L. 748',269,None,(371,372),401),
    44:('P110613','001879','Ist L 00744','L 00744',270,'9,3 cm',(372,373),402),
}
ANCHORS = {
    33:[('TCS 1, 182','39028','182',276790519)],
    34:[('TCS 1, 177','39028','177',276797401),('ITT 2, 866, pl. II','17906','866',276797397)],
    35:[('AuOr. 17-18, 222, Nr. 15','51936','p. 222 15',275107284)],
    36:[('TCS 1, 165','39028','165',276790455)],
    43:[('RTC 290','1648732','290',276797178)],
    44:[('ITT 2, 744','17906','744',276943280)],
}
# Exact references to the edition text numbers in vol. I. Keep multiple
# references, + signs and out-of-range locators as printed.
GRAMMAR = {
    33:{136:'4–7',142:'7',145:'9',146:'6',177:'4–7'},
    34:{136:'3–6',145:'11+',146:'5+, 6+',177:'3–6'},
    35:{136:'7–10',142:'6',145:'8',146:'10',177:'7–10'},
    36:{141:'5',143:'8',146:'11, 9, 9'},
    43:{68:'1',87:'2–4, 7',141:'9, 13',144:'8',145:'10',157:'1',163:'2–4, 7'},
    44:{136:'2–4',141:'12, 9, 17',142:'3',174:'2–4'},
}
TEXT_PAGES = {
    33:{364:'1–7'},34:{365:'1–11 and envelope seal, columns i–ii, 1–9'},
    35:{365:'1–4',366:'5–10'},36:{366:'1–12, including deleted line 12'},
    43:{372:'1–19'},44:{372:'1–11',373:'12–20'},
}
ALSO = {
    33:[324,356],34:[324,327,356,358,363,368,369],35:[324,356,364],36:[324,356,364],
    43:[324,356,367,370,373,375],44:[324,356,367,370,371,375],
}
# These are indirect citations printed in the commentary of vol. III.
# The numbered reference is to the earlier work, the page is in vol. III.
CITED = {
    33:[(364,'B000400','TCS 1','p. 50 no. 182'),(364,'B000765','WAW 3','p. 62 no. 94')],
    34:[(365,'B000400','TCS 1','pp. 49–50 no. 177'),(365,'B000765','WAW 3','p. 61 no. 90'),
        (365,'B007407','La lingua dei Sumeri','pp. 228–230, Cr 4b'),
        (365,'B000855','RIME','E3/2.1.4.2002')],
    36:[(366,'B000400','TCS 1','p. 47 no. 165'),(366,'B000765','WAW 3','p. 60 no. 88'),
        (366,'B007407','La lingua dei Sumeri','p. 230 f., Cr 4c')],
    43:[(372,'B000332','NSGU II','pp. 74–75 no. 44')],
    44:[(373,'B000332','NSGU II','pp. 53–54 no. 32')],
}


def page_url(volume, page):
    first,last = PAGES[volume]
    if not first<=page<=last:
        raise ValueError(f'Page outside Sumerisch {VOLUME[volume]}: {page}')
    fname = FILE[volume].replace('Colonna_', 'Colonna_d%27Istria_')
    return BASE+str(105073+volume)+'/1/'+fname+'#page='+str(page-first+1)


def resource(volume,kind,page,credit=None,**extra):
    return dict(kind=kind,work=KEY[volume],url=page_url(volume,page),printed_page=page,
                credit=credit or WS,rights=RIGHTS,**extra)


def volume_ref(volume,page,locator,kind,formats):
    return compact(dict(
        key=KEY[volume],key_status='confirmed',key_basis='volume title page, imprint and LMU DOI',
        authors=LCI if volume==2 else WS,translator=WS if volume==2 else None,
        editors=[LCI,WS],publisher='PeWe-Verlag',address='Gladbeck',year='2023',
        title=LABEL+VOLUME[volume]+'. '+TITLE[volume],isbn=ISBN[volume],doi=DOI[volume],
        designation='Sumerisch '+VOLUME[volume]+', '+locator,reference=locator,type=kind,
        formats=formats,url=page_url(volume,page),scan_sha256=HASH[volume]))


def citations(n):
    for page,key,label,ref in CITED.get(n,()):
        yield dict(key='bdtns:'+key,designation=label+', '+ref,reference=ref,type='citation',
                   url=SOURCE+key,status='asserted',key_status='confirmed',
                   key_basis='named work and commentary reference in Sumerisch III',
                   cited_by=KEY[3],cited_at='p. '+str(page),citation_url=page_url(3,page))
    if n==44:
        # Undena lists 2018 in its recent titles and 2019 in its series
        # catalogue. The binding is not stated by the citing work.
        yield dict(key='isbn:9780979893742',key_scope='third edition',key_status='candidate',
                   key_basis='title, author and edition in Undena ARTANES 5',
                   designation='Hayes 2018, third edition, pp. 423–432',year='2018',
                   title='A Manual of Sumerian Grammar and Texts',authors='John L. Hayes',
                   edition='Third, revised and expanded edition',series='ARTANES',number='5',
                   reference='pp. 423–432',type='citation',status='asserted',cited_by=KEY[3],
                   cited_at='p. 373, bibliography p. 434',citation_url=page_url(3,373),
                   url='https://undena.com/ARTANES.html',key_issues=['publisher year differs between listings'],
                   key_evidence=dict(paper_isbn='9780979893742',cloth_isbn='9780979893735',
                                     series_listing_year='2019',recent_titles_year='2018',
                                     recent_titles_url='https://undena.com/recent.html',
                                     bibliography_url=page_url(3,434),binding='unspecified by citing work'))


def verify(n,record):
    pid,bid,museum = TEXTS[n][:3]
    if (record['source_id']!=pid or record.get('object',{}).get('museum_no')!=museum
            or not any(a['scheme']=='bdtns' and a['value']==bid for a in record.get('identifiers',()))):
        raise ValueError(f'Check Sumerisch identifiers and inventory for T.{n}')
    prior = []
    for label,work,ref,link in ANCHORS[n]:
        hits = [a for a in record['publications'] if a.get('key')=='cdli:'+work
                and a.get('reference')==ref and a.get('link_id')==link]
        if len(hits)!=1:
            raise ValueError(f'Check Sumerisch T.{n}, {label}')
        prior.append(dict(label=label,cdli_key='cdli:'+work,cdli_reference=ref,cdli_link_id=link))
    return prior


def entry(n,record):
    pid,bid,museum,printed,page,dimensions,(start,end),translation = TEXTS[n]
    text = 'T.'+str(n)
    details = dict(printed_p_id=pid,printed_bdtns=bid,printed_mark=printed,cdli_museum=museum,
                   number=text,previous_editions=verify(n,record),other_mentions_vol_iii=ALSO[n])
    obj = compact(dict(provenience='Ĝirsu/Tello',dimensions=dimensions,
                       genre='letter' if n<40 else 'court document'))
    issues = []
    if n<40:
        details['addressee'] = dict(name='Nani',reference='III p. 364',url=page_url(3,364))
    if n==33:
        issues.append(dict(kind='publication_line_conflict',detail='I p. 145 cites T.33 line 9. '
                           'III p. 364 numbers only lines 1–7. The indexed form appears at T.34 line 9 on p. 365.'))
    elif n==34:
        obj['artifact_type']='tablet & envelope'
        details['parts'] = [dict(part='tablet',inventory='MAH 16278',collection='Genève, Musée d’Art et d’Histoire'),
                            dict(part='envelope',inventory='L 866',collection='İstanbul Arkeoloji Müzeleri',sealed=True)]
        details['measurement_scope']='part not specified'
        issues.append(dict(kind='measurement_scope',detail='II p. 260 gives one measurement for the paired entry.'))
    elif n==36:
        issues.append(dict(kind='publication_line_conflict',detail='I p. 146 cites T.36 line 9 twice. '
                           'The second verb in the index occurs in line 6 of III p. 366.'))
    elif n==43:
        details['measurements']='unknown in II p. 269'
        details['dating']=dict(status='candidate',range='Amar-Suena 8 to Šu-Suen 3',
                               basis='dates of the panel of judges',url=page_url(3,371))
    elif n==44:
        details.update(measurement_scope='axis not specified',other_mentions_vol_ii=[188],
                       dating=dict(status='asserted',year='Šu-Suen 6',url=page_url(3,402)))
    credit = {35:'Molina, AuOr. 17-18, 222, n° 15',43:'Thureau-Dangin, RTC 290',
              44:'Genouillac 1910, ITT 2, 744'}.get(n,LCI+' (L.C.I.)')
    formats = ['hand_copy']
    resources = [resource(2,'hand_copy',page,credit,coverage='tablet obverse and reverse')]
    if n==34:
        formats += ['photo','drawing']
        resources += [resource(2,'photo',page,'CDLI (P145700)',coverage='tablet, six views'),
                      resource(2,'photo',page,'Genouillac, ITT 2, 866, pl. II',coverage='envelope'),
                      resource(2,'drawing',page,credit,coverage='seal impression inscription')]
        for image, part in zip(resources, ('tablet', 'tablet', 'envelope', 'seal impression'), strict=True):
            image.update(scope='component', component=part)
    for p,lines in TEXT_PAGES[n].items():
        resources.append(resource(3,'transliteration',p,coverage=text+' lines '+lines))
    for p in ([401,402] if n==43 else [translation]):
        resources.append(resource(3,'translation',p,language='German',
                                  coverage=text+(' and envelope seal' if n==34 else '')))
    grammar = []
    for p,lines in GRAMMAR[n].items():
        what = 'verb index' if 141<=p<=146 else 'exercise' if p<141 else 'exercise solution'
        grammar.append(dict(page=p,lines=lines,section=what,url=page_url(1,p)))
    details['grammar']=grammar
    span = f'p. {start}' if start==end else f'pp. {start}–{end}'
    transl = 'pp. 401–402' if n==43 else f'p. {translation}'
    forms = ', '.join(f'p. {p} ({lines})' for p,lines in GRAMMAR[n].items())
    pubs = [volume_ref(2,page,f'{text}, p. {page}','edition',formats),
            volume_ref(3,start,f'{text}, {span}, translation {transl}','edition',
                       ['transliteration','translation','commentary']),
            volume_ref(1,grammar[0]['page'],f'{text}, '+forms,'study',None),*citations(n)]
    return compact(dict(source='edition_sumerisch',source_id=pid,status='confirmed',url=page_url(2,page),
                        basis='printed P and BDTNS numbers, inventory and cited edition matched to CDLI',
                        identifiers=[dict(scheme='bdtns',value=bid,attestation_url=page_url(2,page))],
                        object=obj,details=details,publications=pubs,resources=resources,issues=issues))


def build(records,scans=None):
    if scans:
        for volume,digest in HASH.items():
            src = scans/FILE[volume]
            if sha(src)!=digest:
                raise ValueError(f'Changed scan {src.name}')
    wanted = {r[0]:n for n,r in TEXTS.items()}
    result = [entry(wanted[r['source_id']],r) for r in records if r['source_id'] in wanted]
    if len(result)!=6 or {r['source_id'] for r in result}!=set(wanted):
        raise ValueError('Missing or duplicated Sumerisch tablet')
    return sorted(result,key=lambda r:r['source_id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,default=ROOT/'evidence'/'cdli.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'edition_sumerisch.jsonl.gz')
    parser.add_argument('--scans',type=Path,help='optional directory with all three LMU PDFs')
    args = parser.parse_args()
    print('Sumerisch records',write(args.output,build(read(args.cdli),args.scans)))


if __name__ == '__main__':
    main()
