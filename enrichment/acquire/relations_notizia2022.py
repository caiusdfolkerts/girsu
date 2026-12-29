"""Published Girsu entries and corrections in Notizia, AuOr 40/2 (2022)."""
from __future__ import annotations

from .relations_legal import witness
from .relations_notizia import AUTHOR, NISABA, RIGHTS, publication
from ..common import compact

SOURCE = 'relations_notizia2022'
PDF = 'https://www.ub.edu/ipoa/wp-content/uploads/2022/11/20222AuOr03Notizia.pdf'
CATALOGUE = 'https://cris.unibo.it/handle/11585/905033'
KEY = 'bdtns:B007258'
WORK = dict(key=KEY, authors=AUTHOR, year='2022', designation='Aula Orientalis 40/2',
            title='Miscellanea Neo-Sumerica, I: New sources for the history of the Ur III period',
            pages='241–265', catalogue_url=CATALOGUE)
STEINKELLER = dict(key='bdtns:B007244', authors='Piotr Steinkeller', year='2014',
    title='On the Dynasty of Šimaški: Twenty Years (or so) After', designation='SAOC 68',
    pages='287–296', url='https://isac-idb-static.uchicago.edu/multimedia/16219/saoc68.pdf#page=309')
GARFINKLE = dict(key='keibi:73:518', authors='Steven J. Garfinkle', year='2014', designation='AOAT 401',
    title='The Economy of Warfare in Southern Iraq at the End of the Third Millennium BC',
    pages='353–362', catalogue_url='https://vergil.uni-tuebingen.de/keibi/Record/KEI00124839')
HUBER = dict(key='doi:10.1515/zava.2001.91.2.169', authors='Fabienne Huber', year='2001',
    title='La Correspondance Royale d’Ur, un corpus apocryphe', designation='ZA 91',
    pages='169–206', doi='10.1515/zava.2001.91.2.169')

# Number, heading page, British Museum inventory, BDTNS photo citation,
# printed date and measurements. The two outside the scope have no P key.
ENTRIES = {
    'P320380': (3, 247, '23446', '043235', 'IS.05.06.00', '40 × 36 × 15 mm'),
    'P375618': (4, 248, '109604', '068825', 'ŠS.03.07.00', '28 × 25 × 14 mm'),
    'P375733': (5, 250, '109752', '068947', '00.03.00', '39 × 30 × 18 mm'),
    'P316561': (7, 254, '15340', '038889', '00.11.00', '89 × 50 × 24 mm'),
}
OUTSIDE = [(6, 251, '108952', '169389', 'Š.44.00.00', '91 × 44 × 23 mm'),
           (8, 256, '98109', '169239', '00.11.00', '84 × 49 × 23 mm')]
# The header and the actual reading or translation can be on different pages.
PAGES = {
    3: ('p. 247', 247, 'p. 247', 'obv. 1–5, rev. 1–2 and 3′–5′'),
    4: ('pp. 248–249', 249, 'p. 249', 'obv. 1–4, rev. 1–3'),
    5: ('p. 250', 250, 'p. 250', 'obv. 1–4, rev. 1–4 and upper edge'),
    7: ('pp. 254–256', 255, 'pp. 255–256', 'obv. 1–20, rev. 1–22 and left edge 1–2'),
}
HISTORY = {
    'P320380': ('Ibbi-Suen.05.05.00', 'month'),
    'P375618': ('Šū-Suen.02.06.00', 'year and month'),
}
# The first item in table 4 is BM 108952, outside the fixed cohort.
TABLE4 = {
    'P204617': ('BM 24954', 'AS.04', None, 'BM 024954'),
    'P109960': ('HLC 2, 82', 'AS.06', 17304, 'HLC 082 (pl. 082)'),
    'P110598': ('TCTI 1, 729', 'AS.07', 1648545, '729'),
    'P108840': ('DAS 51', 'AS.08', 16269, '51'),
    'P108842': ('DAS 53', 'AS.08', 16269, '53'),
    'P380536': ('PPAC 5, 1697', 'ŠS.06.03.16', 110505, '1697'),
    'P374902': ('Nisaba 18, 34', 'ŠS.09.09.00', 137939, '34'),
    'P116792': ('MVN 13, 19', 'ŠS.08.07.22–ŠS.09.10.25', 24089, '19'),
    'P205246': ('BPOA 1, 61', 'ŠS.?.12.09', 110425, '61'),
}
# Label, CDLI edition key and reference, page, location, printed date.
MENTIONS = {
    'P110551': ('TCTI 1, 682', 1648545, '682', 244, 'p. 244 n. 7, rev. 7', ''),
    'P133351': ('TCTI 2, 4186', 39298, '4186', 245, 'p. 245 n. 11, obv. 16 and rev. 1', ''),
    'P379796': ('PPAC 5, 1376', 110505, '1376', 247, 'p. 247, §2', 'IS.05.07.00'),
    'P129961': ('SNAT 200', 36935, '200', 248, 'p. 248, obv. 1–3 and rev. 1–4', 'IS.03.06.00'),
    'P206054': ('BPOA 1, 126', 110425, '126', 248, 'p. 248, obv. 1–4 and rev. 1–3', 'IS.03.07.00'),
    'P115095': ('MVN 7, 206', 22257, '206', 249, 'p. 249, §3, obv. 3', ''),
    'P116465': ('MVN 12, 203', 23579, '203', 249, 'p. 249 n. 21, obv. 5', 'Š.47.01.00'),
    'P203257': ('PPAC 5, 557', 110505, '557', 252, 'p. 252 n. 36, obv. 5', 'Š.45.04.00'),
    'P317778': ('PPAC 5, 290', 110505, '290', 253, 'p. 253, §4, rev. ii 12–17', ''),
    'P135607': ('TUT 36', 42566, '036', 253, 'p. 253, §4, rev. 9', ''),
    'P340574': ('BPOA 2, 1921', 123683, '1921', 257, 'p. 257, obv. 1–6 and rev. 1–4', 'undated'),
    'P406445': ('Nisaba 22, 104', 110576, '104', 257, 'p. 257 n. 38', ''),
}


def page(n):
    return PDF+'#page='+str(n-240)


def reported(work, ref, loc, pg):
    return dict(**work, type='reported_reference', status='asserted', reference=ref,
                reported_by=KEY, reported_at=loc, url=page(pg))


def start(cat, pid, label, n, loc, pub=None, value='', date='', kind='discussion'):
    if pub:
        anchor = publication(cat, pid, pub, value)
    else:
        if cat.by_inventory[value] != {pid}:
            raise ValueError(f'Check inventory {value} for {pid}')
        anchor = witness(cat, pid, 'museum_no', value).cite()
    url = page(n)
    row = dict(source=SOURCE, source_id=pid, url=url, status='asserted',
        basis='Printed inventory or specific work and item number',
        details=compact(dict(snapshot='update' if pid in cat.current else 'base',
                             cdli_anchors=[anchor], cited_as=label, date_as_printed=date)),
        publications=[dict(**WORK, type=kind, reference=loc+', '+label, status='asserted', url=url)],
        issues=[], relations=[], resources=[])
    if pub:
        book = NISABA if pub == 110576 else 'cdli:'+str(pub)
        row['publications'].append(reported(dict(key=book, designation=label), label.split()[-1], loc, n))
    return row


def resource(n, ref, coverage, kind='transliteration', work=WORK):
    url = page(n) if work == WORK else work['url']
    return compact(dict(kind=kind, key=work['key'], status='asserted', url=url, reference=ref,
        credit=work['authors'], coverage=coverage, rights=RIGHTS,
        language='English' if kind == 'translation' else None))


def number_76(row):
    pid = row['source_id']
    other = {'P320380': 'P405816', 'P405816': 'P320380'}[pid]
    row['relations'].append(dict(kind='duplicate_text_number', status='asserted', target=other,
        identity_merge=False, key=KEY, reference='p. 247 n. 15', url=page(247),
        evidence='Notizia explains that BM 23446 was omitted from the 2009 readings and '
                 'no. 76 was assigned to SM 1895.01.038 instead.'))
    row['publications'].append(reported(dict(key=NISABA, designation='Nisaba 22'),
        'pp. 193, 196, no. 76', 'p. 247 n. 15', 247))


def primary(cat, pid, entry):
    num, n, bm, bid, date, dims = entry
    title = 'Text '+str(num)
    span, start_page, translation, lines = PAGES[num]
    label = 'BM '+bm
    row = start(cat, pid, label, n, f'p. 242 and {span}, {title}',
                value='BM '+bm.zfill(6), date=date, kind='edition')
    if 868 not in cat.owners[pid] or cat.bdtns.get(pid) != {bid}:
        raise ValueError(f'Check museum and BDTNS association for {pid}')
    row['basis'] = 'Printed inventory in the British Museum and BDTNS photo reference both match CDLI'
    row['status'] = 'confirmed'
    row['object'] = dict(museum_no=label, dimensions=dims, provenience='Ĝirsu/Lagaš')
    row['details'].update(text_no=num, lines=lines, bdtns=bid)
    heading = f'p. {n}, {title}'
    row['resources'] += [
        resource(start_page, f'p. {start_page}, {title}, {lines}', 'edition'),
        resource(start_page, f'{translation}, {title}, {lines}', 'edition', 'translation'),
        dict(kind='photo', reference='BDTNS '+bid, status='asserted', verification='reported',
             url='https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS='+bid, credit='BDTNS',
             rights='See BDTNS for conditions on any available image', reported_by=KEY, reported_at=heading),
    ]
    if pid in HISTORY:
        current, field = HISTORY[pid]
        row['issues'].append(dict(kind='published_date_difference', date_as_printed=date,
            detail=f'Notizia and CDLI differ in {field}.',
            **witness(cat, pid, 'dates_referenced', current).cite()))
    if num == 3:
        number_76(row)
        row['details'].update(erasure='about three lines after reverse 2')
        row['issues'].append(dict(kind='dimension_difference', other_key=NISABA, reference='p. 193',
            detail='The 2009 register gives 34 × 30 × 17 mm. The 2022 edition gives 40 × 36 × 15 mm.'))
    if num in (4, 5):
        row['publications'].append(reported(GARFINKLE, 'p. 362', heading, n))
    if num == 5:
        loc = 'p. 293 n. 49, BM 109752, lines 1–11'
        row['publications'].append(dict(**STEINKELLER, reference=loc, type='edition',
            status='asserted', also_cited_by=KEY, also_cited_at='p. 250, Text 5 and n. 28'))
        for kind in ('transliteration', 'translation'):
            row['resources'].append(resource(None, loc, 'quotation', kind, STEINKELLER))
        row['details']['earlier_numbering'] = dict(key=STEINKELLER['key'], reference=loc,
            source_credit='Palmiro Notizia', coverage='earlier reading and English translation')
    if num == 7:
        row['details'].update(line_count=44, line_count_reference='p. 257, §5')
        row['publications'].append(reported(dict(key='bdtns:B000397', designation='Amorites',
             reported_content='reference and partial transliteration'), 'p. 35', heading, n))
        row['resources'].append(resource(257, 'p. 257, §5, BM 15340, obv. 9–11',
                                          'comparison', 'transliteration_excerpt'))
    return row


def citations(cat):
    for pid, (label, date, book, value) in TABLE4.items():
        row = start(cat, pid, label, 254, 'p. 254, Table 4', book, value, date)
        row['resources'].append(resource(254, 'p. 254, Table 4, '+label,
            'officials and subscript columns', 'transliteration_excerpt'))
        if pid == 'P205246':
            row['issues'].append(dict(kind='date_precision',
                detail='Table 4 leaves the year number open. CDLI gives a tentative first year.',
                **witness(cat, pid, 'dates_referenced', 'Šū-Suen.01.12.09 ?').cite()))
        yield row
    for pid, (label, pub, value, n, loc, date) in MENTIONS.items():
        row = start(cat, pid, label, n, loc, pub, value, date)
        if pid in ('P129961', 'P206054'):
            row['publications'].append(dict(**WORK, reference='p. 246 n. 14, '+label,
                                          type='discussion', url=page(246), status='asserted'))
        if pid in ('P129961', 'P206054', 'P340574'):
            row['resources'].append(resource(n, loc+', '+label, 'comparative reading'))
        if pid in ('P110551', 'P115095', 'P116465'):
            row['resources'].append(resource(n, loc+', '+label, 'cited expression', 'transliteration_excerpt'))
        if pid == 'P116465':
            row['publications'].append(reported(HUBER, 'p. 204 n. 154', 'p. 249 n. 21', 249))
        if pid == 'P406445':
            row['object'] = dict(dimensions='82 × 35 × 21 mm')
            row['details']['line_count'] = 42
            row['issues'].append(dict(kind='dimension_difference',
                detail='The first measurement in n. 38 is 82 mm. The CDLI height field gives 81 mm.',
                **witness(cat, pid, 'height', '81.0').cite()))
        yield row


def rows(cat):
    out = {pid: primary(cat, pid, entry) for pid, entry in ENTRIES.items()}
    # Keep the source's uncertainty even though the CDLI catalogue repeats the date.
    pid = 'P206102'
    item = start(cat, pid, 'BM 27892', 247, 'p. 247 n. 15', value='BM 027892', date='IS.07.06.00')
    item['publications'].append(reported(dict(key='bdtns:B000958', designation='CBT 3'),
                                         'BM 27892', 'p. 247 n. 15', 247))
    item['details']['cdli_anchors'].append(witness(cat, pid, 'dates_referenced', 'Ibbi-Suen.07.06.00').cite())
    item['details']['reported_content'] = dict(genre='messenger text', person='Tan-Upe', status='candidate')
    item['issues'].append(dict(kind='author_unverified',
        detail='Notizia reports the CBT 3 description and date but explicitly leaves them unverified.'))
    out[pid] = item
    pid = 'P405816'
    item = start(cat, pid, 'SM 1895.01.038', 247, 'p. 247 n. 15', value='SM 1895.01.038')
    item['details']['cdli_anchors'].append(publication(cat, pid, 110576, '76'))
    number_76(item)
    out[pid] = item
    for item in citations(cat):
        if item['source_id'] in out:
            raise ValueError('Repeated Notizia 2022 item')
        out[item['source_id']] = item
    for p, q in [('P316561', 'P340574'), ('P340574', 'P316561')]:
        out[p]['relations'].append(dict(kind='same_person', target=q, identity_merge=False,
            status='asserted', key=KEY, reference='p. 257, §5', url=page(257),
            evidence='Notizia identifies the courier Rēʾišin and the royal soldiers in both texts.'))
    for _, _, number, bid, *_ in OUTSIDE:
        if cat.by_inventory.get('BM '+number.zfill(6)) or any(bid in v for v in cat.bdtns.values()):
            raise ValueError(f'Recheck outside BM {number}')
    return (compact(out[p]) for p in sorted(out))
