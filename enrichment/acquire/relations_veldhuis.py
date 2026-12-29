"""Accounts, container tags and their proposed relationships in ZA 91.

The two suggested joins on p. 89 n. 6 are alternatives. The separate
check of p. 109 n. 29 does not assign a corrected publication number.
"""
from __future__ import annotations

from collections import Counter

from .relations_ast_index import url as ast_url
from .relations_expenses import dates
from .relations_legal import table, witness
from .relations_notizia import NISABA, anchor, publication
from ..common import compact

SOURCE = 'relations_veldhuis'
URL = 'https://www.academia.edu/509393/A_Multiple_Month_Account_from_the_Guabba_Rest_House'
AUTHOR = 'Niek Veldhuis'
WORK = 'cdli:48925'
ARTICLE = dict(key=WORK, designation='ZA 91', authors=AUTHOR, year='2001',
               title='A Multiple Month Account from the Gu’abba Rest House',
               doi='10.1515/zava.2001.91.1.85', url=URL)
RIGHTS = 'Link only. The edition and illustrations remain with the rights holders.'
CANDIDATES = {'P209838', 'P110490', 'P110491'}
REPORTED = {
    'P109913': [('cdli:1597649', 'Maeda, ASJ 2', 'p. 205', 'p. 88, Table 1c')],
    'P110053': [('cdli:1597649', 'Maeda, ASJ 2', 'p. 214', 'p. 96 n. 20'),
                ('bdtns:B001093', 'Sallaberger 1993', 'p. 291 f.', 'p. 96 n. 20')],
    'P110733': [('bdtns:B000844', 'Fischer 1997', 'p. 167 no. 41', 'p. 91 n. 13')],
    'P110706': [('bdtns:B001100', 'Fischer 1992', 'p. 74 no. 2', 'p. 91 n. 15')],
    'P133504': [('bdtns:B000844', 'Fischer 1997', 'p. 173 no. 9 and p. 153 n. 345', 'p. 91 n. 16')],
    'P119650': [('bdtns:B001122', 'Heimpel 1994', 'p. 16 n. 34', 'p. 87 n. 2')],
}
# All three pairs in the first block involve different kinds of evidence.
# An author's suggestion about a seal remains tentative even if later
# catalogues appear to assign the very same composite seal identifier.
PAIRS = [
    ('P110763', 'P110891', 'possible_same_station', 'candidate', 'pp. 88–89 n. 5',
     'The author argues for one station on the basis of the accounts’ shared features.'),
    ('P133571', 'P110763', 'possible_join', 'candidate', 'p. 89 n. 6',
     'Veldhuis proposes a join of TÉL 63 to either TCTI I 893 or TCTI I 1021+1022.'),
    ('P133571', 'P110891', 'possible_join', 'candidate', 'p. 89 n. 6',
     'Veldhuis proposes a join of TÉL 63 to either TCTI I 893 or TCTI I 1021+1022.'),
    ('P141935', 'P110745', 'possible_same_station', 'candidate', 'p. 89',
     'Monthly offerings support the attribution of both accounts to Guabba.'),
    ('P141935', 'P133553', 'possibly_same_official', 'candidate', 'p. 89',
     'Ur-Ninmug has the same responsibility in both records. The interval makes his identity uncertain.'),
    ('P110728', 'P110709', 'possible_same_seal', 'candidate', 'p. 92, Table 2b',
     'The seal entry for 858 tentatively points to the seal of 839.'),
    ('P110872', 'P109913', 'same_official', 'asserted', 'pp. 93–94',
     'Veldhuis identifies Akalla in the Kinunir tag with Akalla in the HLC 35 colophon.'),
    ('P110863', 'P133553', 'tag_and_account', 'asserted', 'p. 94',
     'The tag covers months VI–X within the annual account of Šū-Suen 8. The same two officials '
     'are responsible at Guabba. The records have different administrative functions.'),
    ('P110053', 'P141935', 'annual_observance', 'asserted', 'pp. 96–97 n. 21',
     'Veldhuis compares ritual disbursements for a recurring occasion in different years. '
     'A shared administrative unit is uncertain.'),
    ('P110490', 'P110491', 'conflicting_locator', 'candidate', 'p. 109 n. 29',
     'Number and quoted line sequence point to different records. See the two passage checks.'),
]
CHECKS = {
    'P110490': ('001843', 8282, 'The fourth column, reverse ii 9–11, has the date range '
                'quoted by Veldhuis, with month XII day 20 and a span of four months and ten days.'),
    'P110491': ('017012', 25636, 'The number agrees if the label is parsed as TCTI I 622. '
                'Reverse ii 9–11 gives an account of garments and wool.'),
    'P209838': ('061008', 16828, 'Reverse iii 3′–6′ has the three allocations for Hurim, Asun and '
                'Guabba at the exact location discussed on p. 88. The colophon gives five months.'),
}
DATE_NOTES = {
    'P110710': ('dates_referenced', 'Amar-Suen.08.01.00', 'Table 2b extends the tag period to '
                'month II. Nisaba 22, Table K, p. 108 also has months I–II.'),
    'P107128': ('accounting_period', 'Šulgi.47.06.00 (us2 year) to Šulgi.47.06.12 (us2 year)',
                'The seven months VI–XII of Table 2a also appear in Nisaba 22, '
                'Table K, p. 108. CDLI places 12 in the day position of month VI.'),
}
NOTES = {
    'P141935': ('pp. 86–87, 93, 103, 107–109', 'The date is reconstructed. The two subtotals '
                'cover months V–VII and VIII–XI. The author considers partial coverage of month XI.'),
    'P110860': ('p. 91 n. 14', 'Place name lost.'),
    'P110734': ('p. 92 n. 17', 'Place name lost.'),
    'P110707': ('p. 91, Table 2a', 'Seal illegible.'),
    'P107128': ('p. 90 nn. 9–10', 'Exception to the sealed tags. The author proposes a '
                'correction to the ablative ending in line 5.'),
    'P110733': ('p. 91 n. 12', 'Proposed reading for line 2 attributed to W. Sallaberger.'),
    'P114453': ('p. 99 n. 28', 'The final monthly total in reverse i 39 disagrees with '
                'the calculation. The grand total in reverse iii also differs from the sum.'),
    'P130358': ('p. 99 n. 28', 'The author questions the subtotals and final total, '
                'allowing for a problem in the hand copy.'),
    'P114704': ('pp. 87, 93', 'Five sections including an initial section without a named '
                'official. Nisaba 22, Table M, pp. 322–323 numbers four subsections.'),
}
READINGS = {
    'P107128': ('p. 90', 'lines 1–8', 'lines 1–8, months and year abbreviated'),
    'P110712': ('p. 90', 'lines 1–11 and seal', 'lines 1–11, months and year abbreviated'),
    'P110535': ('p. 94', 'lines 1–12', 'selected entries and purpose labels'),
    'P110053': ('p. 96', 'lines 1–15', None),
    'P110863': ('p. 94', 'comparison of tag and seal with TÉL 46', None),
    'P133553': ('p. 94', 'column vi, colophon', None),
    'P110745': ('p. 98', 'ii 35 and v 2, totals', None),
    'P141935': ('pp. 103–107, §5.2', 'columns i–x, including the colophon on p. 107', None),
}
EXCERPTS = {'P110535', 'P110863', 'P133553', 'P110745'}


def observation(pid, r, cat):
    status = 'candidate' if pid in CANDIDATES else 'asserted'
    edition = r['cited_as']
    cited = 'TCTI 1622' if pid in ('P110490', 'P110491') else edition
    where = r['table']
    loc = 'p. ' + r['page'] + ', Table ' + where if where else (
        ('pp. ' if '–' in r['other_pages'] else 'p. ') + r['other_pages'])
    details = dict(snapshot='update' if pid in cat.current else 'base', checked='2026-12-27',
                   cited_as=cited, date=r['date'], anchors=[anchor(cat, r)])
    basis = 'Publication and number in the study, checked against CDLI'
    if where:
        details.update(table=where, additional_pages=r['other_pages'],
                       district=dict(label=r['district'].rstrip('*'),
                                     status='unresolved' if r['district'] == 'unknown' else 'candidate'))
        if where.startswith('1'):
            details['document_role'] = 'summary account'
            if r['district'].endswith('*'):
                details['place_name_missing'] = True
        else:
            details['document_role'] = 'container tag'
    pubs = [dict(**ARTICLE, reference=loc, type='discussion', status=status)]
    if where and r['other_pages']:
        prefix = 'pp. ' if ',' in r['other_pages'] or '–' in r['other_pages'].split(' ')[0] else 'p. '
        pubs.append(dict(**ARTICLE, reference=prefix+r['other_pages'], type='discussion', status=status))
    if r['anchor'].isdigit() and r['anchor'] != '48925' and pid not in CANDIDATES:
        pubs.append(dict(key='cdli:'+r['anchor'], designation=edition, type='reported_reference',
                         reference=edition, url=URL, reported_by=WORK, reported_at=loc, status=status))
    for key, name, ref, at in REPORTED.get(pid, []):
        pubs.append(dict(key=key, designation=name, type='reported_reference', reference=ref,
                         reported_at=at, status='asserted', url=URL, reported_by=WORK))
    if pid in NOTES:
        ref, note = NOTES[pid]
        details['observation'] = dict(reference=ref, detail=note)
    issues = list(dates(cat, pid, [r]))
    if pid in DATE_NOTES:
        field, value, note = DATE_NOTES[pid]
        issues.append(dict(kind='accounting_period_difference', detail=note, key=WORK,
                           **witness(cat, pid, field, value).cite()))
    if pid in CHECKS:
        bid, pdf, finding = CHECKS[pid]
        if cat.bdtns.get(pid) != {bid}:
            raise ValueError(f'Check AST assignment {pid}')
        details['passage_check'] = dict(key='ast:bdtns:2015', bdtns=bid, pdf_page=pdf,
            url=ast_url('bdtns', page=pdf), detail=finding)
        if pid == 'P209838':
            basis = 'Toronto inventory suffix, planned Ontario II edition and reverse iii 3′–6′'
            details['anchors'].append(publication(cat, pid, 55442, '458'))
            issues.append(dict(kind='inventory_and_span_difference', key=WORK,
                detail='Indexed copy, p. 87 n. 3, reads 915–35–8 and the table begins at VII. '
                       'The CDLI number begins 975. Nisaba 22 Table M, pp. 323–324 begins at VIII. '
                       'The indexed characters could reflect OCR errors.'))
        else:
            basis = 'Competing number and quoted passage at p. 109 n. 29'
            details['checked_reference'] = edition
            issues.append(dict(kind='locator_disagreement', key=WORK, detail=(
                'The indexed label TCTI 1622 can be read as TCTI I 622. The quoted date in '
                'column iv 9–11 instead matches TCTI I 621. The label may be affected by OCR.')))
    resources = []
    if pid in READINGS:
        at, span, translation = READINGS[pid]
        for kind, language, coverage in [('transliteration', 'Sumerian', span),
                                          ('translation', 'English', translation)]:
            if not coverage:
                continue
            if pid in EXCERPTS:
                kind += '_excerpt'
            resources.append(dict(kind=kind, credit=AUTHOR, rights=RIGHTS, key=WORK, url=URL,
                                  reference=at, language=language, coverage=coverage, status=status))
    if where.startswith('2') and pid not in ('P107128', 'P110707', 'P110728'):
        resources.append(dict(kind='transliteration_excerpt', face='seal', key=WORK, url=URL,
            reference=loc+', '+edition, language='Sumerian', credit=AUTHOR, status='asserted',
            rights=RIGHTS, coverage='seal column, including partial readings'))
    if pid == 'P107128':
        details['date_qualification'] = ('The indexed p. 90 gloss appears as VI–XIII. '
            'The range here follows Table 2a, p. 91. A scanning error is possible.')
    if pid == 'P141935':
        details['anchors'].append(witness(cat, pid, 'accession_no', 'GIS 09').cite())
        details['checks_of_totals'] = ['Table 3, pp. 107–108', 'Table 4, p. 108']
    if pid == 'P110861':
        details['comparison'] = dict(key=NISABA, reference='p. 108, Table K', date='ŠS 7/viii/-')
    return dict(source=SOURCE, source_id=pid, url=URL, status=status, basis=basis, details=details,
                publications=pubs, issues=issues, resources=resources, relations=[])


def rows(cat):
    out = {}
    counts = Counter()
    for line, r in table('veldhuis'):
        pid = r['cdli_id']
        rec = observation(pid, r, cat)
        rec['details']['index_line'] = line
        out[pid] = rec
        counts[r['table'][:1]] += 1
    if len(out) != 36 or counts != {'1': 12, '2': 18, '': 6}:
        raise ValueError('Check Veldhuis index')
    for a, b, kind, status, at, note in PAIRS:
        for pid, other in [(a, b), (b, a)]:
            item = dict(kind=kind, status=status, target_scheme='cdli', target=other, identity_merge=False,
                        evidence=note, reported_by=WORK, reported_at=at, reference=at, url=URL)
            if kind == 'possible_join':
                item.update(alternative_for='P133571',
                            competing_partner='P110763' if b == 'P110891' else 'P110891')
            out[pid]['relations'].append(item)
    for pid in sorted(out):
        yield compact(out[pid])
