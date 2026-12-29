"""Palmiro Notizia, Nisaba 22, chapter 8. Numbered editions and collations.

The concordance and printed text numbers link the two parts of the book.
No reading, transcription or seal text is reproduced.
"""
from __future__ import annotations

import re

from .relations_legal import table, witness
from .relations_notizia import AUTHOR, NISABA, RIGHTS, publication
from ..common import compact

SOURCE = 'relations_nisaba22'
URL = ('https://www.academia.edu/432544/I_testi_dei_messaggeri_da_'
       '%C4%9Cirsu_Laga%C5%A1_della_Terza_Dinastia_di_Ur')
WORK = dict(key=NISABA, designation='Nisaba 22', authors=AUTHOR, year='2009', url=URL,
            title='I testi dei messaggeri da Ĝirsu-Lagaš della Terza Dinastia di Ur')
ISSUE_76 = ('The catalogue assigns 76 to both BM 23446 and HSM 1345. '
            'The concordance gives HSM 1345, 1895.1.38. The edition follows the concordance.')
COLLATIONS = {
    'SAT 1, 129': ('P131238', 38258, '129'),
    'HSS 4, 87': ('P110360', 17696, '87'),
}
EDGES = {'inf': 'lower', 'sup': 'upper', 'sx': 'left'}
# Reviewed differences between each dated heading and the catalogue. A
# difference may follow from conventions for regnal years or missing data.
DIFFERENCES = {
    6: 'regnal year', 10: 'day supplied only in the edition', 21: 'regnal year',
    23: 'regnal year (CDLI marks a following year)', 24: 'regnal year (CDLI marks a following year)',
    38: 'neither proposed year agrees', 44: 'regnal year', 51: 'regnal year', 59: 'day',
    61: 'month', 74: 'months supplied only by CDLI', 162: 'CDLI also gives month ten',
}


def bibliographic_index(cat):
    index = {}
    for pid, row in cat.by_id.items():
        for f in row:
            if f.publication_id != 110576 or f.name != 'publications.exact_reference':
                continue
            if f.value.isdecimal():
                n = str(int(f.value))
                if n in index:
                    raise ValueError(f'Check duplicate Nisaba 22 text {n}')
                index[n] = (pid, f.cite())
    if set(index) != {str(i) for i in range(1, 165)}:
        raise ValueError('Check Nisaba 22 numbered entries')
    for key, (pid, pub, item) in COLLATIONS.items():
        index[key] = (pid, publication(cat, pid, 110576, 'p. 278'))
    return index


def check_inventory(cat, pid, r):
    """Match the named entry itself, including both Harvard identifiers."""
    kind, ref = r['inventory'].split(' ', 1)
    field, = [f for f in cat.by_id[pid] if f.name == 'museum_no']
    anchors = [field.cite()]
    if kind == 'HSM':
        accession, = [f for f in cat.by_id[pid] if f.name == 'accession_no']
        anchors.append(accession.cite())
        mark = re.fullmatch(r'SM (\d{4})\.(\d{2})\.(\d{3})', field.value)
        match = (17 in cat.owners[pid] and mark and
                 tuple(map(int, mark.groups())) == tuple(map(int, r['dated_mark'].split('.'))) and
                 re.match(r'^0*'+ref+r'\b', accession.value))
    else:
        if ref.endswith(' A'):
            if (pid != 'P381655' or ref != '85427 A'
                    or 'W_1899-0415-234-a' not in cat.bm.get(pid, ())):
                raise ValueError(f'Check BM suffix at {pid}')
            ref = '85427'
        match = (kind == 'BM' and 868 in cat.owners[pid]
                 and re.fullmatch(r'BM 0*'+ref, field.value))
    if not match:
        raise ValueError(f'Check concordance {r["inventory"]} and {pid}')
    return anchors


def duplicate_locator(pid):
    other = {'P320380': 'P405816', 'P405816': 'P320380'}[pid]
    return dict(kind='duplicate_text_number', status='asserted', target=other,
                identity_merge=False, evidence=ISSUE_76, key=NISABA,
                reference='§8.1 p. 193 and §8.2 p. 196', url=URL)


def register_entry(cat):
    """BM 23446 appears only in the catalogue. Assign no edition to it."""
    pid = 'P320380'
    if 868 not in cat.owners[pid]:
        raise ValueError(f'Recheck collection of {pid}')
    anchor = witness(cat, pid, 'museum_no', 'BM 023446')
    ref = '§8.1 p. 193, BM 23446, numbered 76'
    return dict(source=SOURCE, source_id=pid, url=URL, status='asserted',
                basis='British Museum inventory on the catalogue page',
                object=dict(museum_no='BM 23446', dimensions='34 × 30 × 17 mm'),
                publications=[dict(**WORK, type='catalogue', reference=ref, status='asserted')],
                relations=[duplicate_locator(pid)],
                issues=[dict(kind='duplicate_text_number', detail=ISSUE_76)],
                details=dict(scope='catalogue only', cdli_anchors=[anchor.cite()],
                             snapshot='update' if pid in cat.current else 'base'))


def edition(cat, pid, anchor, r, line):
    key, date = r['number'], r['date']
    a, b, c, d = (int(r[k]) for k in ('first', 'readings', 'side2_page', 'last'))
    face = int(r['side1_page'])
    if not 198 <= a <= face <= b <= c <= d <= 279:
        raise ValueError(f'Check heading and face pages for {key}')
    pages = f'p. {a}' if a == d else f'pp. {a}–{d}'
    details = dict(index_line=line, cdli_anchors=[anchor], edition_date=date,
                   snapshot='update' if pid in cat.current else 'base',
                   first_printed_page=a, last_printed_page=d, readings_begin=b,
                   face_labels=[dict(label=r['side1']+'.', page=face),
                                dict(label=r['side2']+'.', page=c)])
    status = 'confirmed'
    issues, links = [], []
    if key in COLLATIONS:
        _, book, number = COLLATIONS[key]
        details['cdli_anchors'].append(publication(cat, pid, book, number))
        ref = f'§8.4 {pages}, {key}'
        kind = 'collation'
        basis = 'Collation names the edition and item. CDLI also cites the page.'
    else:
        n = int(key)
        ref = f'§8.3 {pages}, no. {n}'
        kind = 'edition'
        basis = 'Printed number and inventory in the concordance checked against CDLI'
        details.update(text_number=key, concordance_page=int(r['concordance']),
                       inventory=r['inventory'])
        details['cdli_anchors'].extend(check_inventory(cat, pid, r))
        if r['dated_mark']:
            details['dated_mark'] = r['dated_mark']
        if n == 15:
            issues.append(dict(kind='repeated_face_label',
                detail='The indexed edition has r. at both lines 1 and 11. The second label is preserved.'))
        if n == 20:
            status = 'asserted'
            details['cdli_bm_registration'] = 'W_1899-0415-234-a'
            issues.append(dict(kind='inventory_suffix_difference',
                detail='The concordance gives BM 85427 A. CDLI omits the suffix in the inventory '
                       'but links the registration ending in -a. See the separate museum evidence.'))
        if n == 76:
            issues.append(dict(kind='duplicate_text_number', detail=ISSUE_76))
            links.append(duplicate_locator(pid))
        if n == 158:
            details['concordance_date'] = 'AS/ŠS [x]/ii/-'
            issues.append(dict(kind='date_notation_difference',
                detail='The concordance has a single slash between reigns, the edition a double slash.'))
        if n in DIFFERENCES:
            field, = [f for f in cat.by_id[pid] if f.name == 'dates_referenced']
            issues.append(dict(kind='published_date_difference', edition_date=date, **field.cite(),
                               detail='Edition and CDLI fields differ in date coverage or reading ('
                                      + DIFFERENCES[n] + ').'))
    if r['edges']:
        edges = []
        for label in r['edges'].split(', '):
            face, p = label.split()
            edges.append(dict(face=EDGES[face], page=int(p)))
        details['edge_labels'] = edges
    resources = [dict(kind='transliteration', key=NISABA, reference=ref, url=URL,
                      coverage=kind, credit=AUTHOR, rights=RIGHTS, status='asserted')]
    if r['seals']:
        locations = list(map(int, r['seals'].split(', ')))
        for i, p in enumerate(locations, 1):
            name = 'Sigillo' + (f' {i}' if len(locations) > 1 else '')
            resources.append(dict(kind='seal_transliteration', key=NISABA, url=URL,
                reference=f'§8.3 p. {p}, no. {key}, {name}', credit=AUTHOR,
                rights=RIGHTS, status='asserted'))
    return compact(dict(source=SOURCE, source_id=pid, status=status, url=URL, basis=basis,
        publications=[dict(**WORK, type=kind, reference=ref, status='asserted')],
        details=details, issues=issues, resources=resources, relations=links))


def rows(cat):
    index = bibliographic_index(cat)
    extra = register_entry(cat)
    out = {extra['source_id']: extra}
    for line, r in table('nisaba22'):
        pid, anchor = index.pop(r['number'])
        if pid in out:
            raise ValueError(f'Repeated Nisaba 22 record {pid}')
        out[pid] = edition(cat, pid, anchor, r, line)
    if index:
        raise ValueError(f'Missing Nisaba 22 records {index}')
    return (out[pid] for pid in sorted(out))
