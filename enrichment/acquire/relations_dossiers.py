"""Dossiers in Notizia, Nisaba 22, tables A–K and p. 92 n. 212.

The author supplies group-level excavation and acquisition details as
well as individual records. Restrict each group observation to the cited
list, cross-checking each entry against its own CDLI inventory.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import re

from .relations_expenses import dates, SERIES
from .relations_legal import table, witness
from .relations_nisaba22 import URL, WORK
from .relations_notizia import NISABA, anchor, publication, reading
from ..common import compact

SOURCE = 'relations_dossiers'
GROUPS = {
    'A': ('Ayakala', 55, 46), 'B': ('Diku', 36, 53), 'C': ('Ur-mes/Arad-tur', 9, 59),
    'D': ('Ur-Nintu', 5, 62), 'E': ('Kaĝu', 4, 63), 'F': ('Other Šulgi texts', 19, None),
    'G': ('Anšan and Nippur', 132, None), 'H': ('Kinunir', 17, None),
    'I': ('Ur, Kinunir and Susa', 19, None), 'J1': ('Prison and palace, I', 19, None),
    'J2': ('Prison and palace, II', 36, None), 'K': ('Bullae and container labels', 21, None),
    '4': ('Prison workers', 7, None),
}
UNASSIGNED = {'DC 619', 'MVN 5, 145', 'MVN 6, 363'}
# Each range is the span given for this dossier. Its endpoints do not
# imply coverage of every museum number between them.
ISTANBUL = {
    'A': [('4022–4082', '1894', 3), ('4950–5554', '1894–1895', 5),
          ('7603–8103', '1898–1900', 14)],
    'B': [('3173–3575', '1894', 5), ('4940–5531', '1894–95', 4),
          ('7644–8147, 8671–8738', '1898–1900', 12)],
    'D': [('7610–8092', '1898–1900', 5)],
    'E': [('7617–8175', '1898–1900', 3), ('6103', '1894–1895', 1)],
}
BRITISH = {
    'A': [('13564–14570', '1896', 2), ('19478–20573', '1895', 5),
          ('24539–26043', '1898', 2), ('100520', '1905', 1), ('109624', '1914', 1)],
    'B': [('18245', '1894', 1), ('19461–19485', '1895', 2), ('23032', '1897', 1),
          ('24647', '1898', 1), ('85078', '1899', 1), ('109747', '1914', 1)],
    'C': [('15779', '1896', 1), ('18632', '1895', 1), ('20373–20590', '1895', 2),
          ('21237', '1895', 1), ('21652', '1896', 1), ('26041', '1898', 1),
          ('27957', '1898', 1), ('28278', '1898', 1)],
}


def locator(r):
    series = r['section']
    if series == '4':
        return 'p. 92 n. 212'
    number = {'J1': 'J (1)', 'J2': 'J (2)'}.get(series, series)
    span = {'MTBM 127': '79–80', 'Nisaba 3/2, 26': '80–81',
            'DAS 166': '99–100', 'TCTI 2, 4713': '107–108'}.get(r['cited_as'])
    label = ('pp. '+span) if span else 'p. '+r['page']
    return f'{label}, Table {number}'


def includes(span, n):
    for pair in span.split(', '):
        bounds = [int(x) for x in pair.split('–')]
        if bounds[0] <= n <= bounds[-1]:
            return True
    return False


def group_report(cat, pid, section, counts, issues):
    page = GROUPS[section][2]
    if not page:
        return
    number = cat.lookup(pid, 'museum_no')
    if not number:
        return
    if section == 'A' and 647 in cat.owners[pid]:
        issues.append(dict(kind='printed_year_conflict', key=NISABA, reference='p. 46 and n. 125',
            detail='The indexed copy gives 1984 for the ten Louvre entries as a group. '
                   'Note 125 discusses 1894, 1898 and 1900. No individual campaign is assigned.'))
        return
    if 326 in cat.owners[pid] and re.fullmatch(r'(?:Ist L|MIO) [0-9]+', number):
        kind, prefix, groups = 'excavation_campaign', 'L.', ISTANBUL
    elif 868 in cat.owners[pid] and re.fullmatch(r'BM [0-9]+', number):
        kind, prefix, groups = 'acquisition', 'BM', BRITISH
    else:
        return
    n = int(number.split()[-1])
    span, year, expected = next(g for g in groups[section] if includes(g[0], n))
    counts[section, prefix, span] += 1
    # The fifteen members include an undated entry placed with Šulgi
    # in n. 134. We cannot identify which fourteen the author counted.
    issue = section == 'A' and span == '7603–8103'
    if issue:
        issues.append(dict(kind='campaign_count_difference', key=NISABA, reference='pp. 46, 50–52',
            detail='Notizia gives fourteen entries in L. 7603–8103. Table A includes fifteen '
                   'MVN 7 items with current inventory numbers in that span.'))
    return dict(kind=kind, source=NISABA, reference=f'p. {page}', year_as_printed=year,
                inventory_group=f'{prefix} {span}', group_count=expected,
                anchor=witness(cat, pid, 'museum_no', number).cite(),
                scope='dossier group' if '–' in span else 'individual inventory',
                status='candidate' if issue else 'asserted')


def special(cat, pid, row, r):
    """Keep concordance ambiguities, transfers and source-specific notes local."""
    data = row['details']
    if pid in ('P108934', 'P108941'):
        data['das_anchors'] = [
            publication(cat, pid, 16269, '182'),
            witness(cat, pid, 'designation', r['cited_as']).cite(),
        ]
        row['issues'].append(dict(kind='publication_locator_conflict',
            detail='CDLI attaches DAS 182 to P108934 and P108941. Their designations and the '
                   'Louvre records give DAS 182 and 192 respectively. See the separate Louvre evidence.'))
    if pid == 'P120132':
        data['edition_anchor'] = witness(cat, pid, 'designation', 'MVN 19, 006').cite()
        row['issues'].append(dict(kind='publication_locator_conflict',
            detail='CDLI also assigns MVN 19, 6 to P104869. That item has a different date from '
                   'Table G. The historical BDTNS heading MVN 19 006 and the month agree with P120132.'))
    if pid == 'P115222':
        data['suggested_reign'] = dict(value='Šulgi', status='candidate', reference='p. 50 n. 134')
    if pid == 'P115095' and r['cited_as'] == 'MVN 7, 206':
        row['issues'].append(dict(kind='repeated_table_entry',
            detail='Table G has ITT 4, 7808 on p. 78 and MVN 7, 206 on p. 80. '
                   'Both publication locators are attached to this catalogue record.'))
    if pid == 'P114496':
        data['transfer_report'] = dict(reference='p. 53 n. 135', year='1895', reported_by=NISABA,
                                        authority='Sollberger', sender='Rassam', recipient='Pinches')
    if pid == 'P501389':
        data['author_note'] = dict(reference='p. 92 n. 212', status_in_2009='unpublished',
            occupation='smith', worker_origin='Susa')
    if pid == 'P501650':
        data['author_note'] = dict(reference='p. 97', person='Šu-Eštar',
            travel_provisions=dict(dida_drink_containers=2, dabin_flour_sila=20))
    if pid == 'P501368':
        data['author_note'] = dict(reference='p. 98', person='Subi', occupation='courier')
    if pid == 'P203987':
        data['author_note'] = dict(reference='p. 108 n. 243', stations=['Kinunir', 'Guabba', 'Kimadasala'])
    if pid in ('P110707', 'P110728'):
        data['seal_column'] = dict(reference=locator(r), legibility='unreadable')
        if pid == 'P110728':
            row['issues'].append(dict(kind='seal_scope_difference',
                detail='Table K marks the seal illegible. CDLI links this record to S005804.'))


def reference(r, loc):
    kind, label = r['anchor'], r['cited_as']
    if label.startswith('No. ') or kind == 'museum_no':
        return
    if kind == 'designation':
        if label != 'DAS 192':
            raise ValueError(f'Check designation {label}')
        key = 'cdli:16269'
    elif kind.isdigit():
        key = 'cdli:'+kind
    else:
        key = SERIES[label.split()[0]]
    number = '46 (BM 18550)' if label.startswith('CT 5,') else label.split()[-1]
    return dict(key=key, type='reported_reference', designation=label, reference=number,
                url=URL, reported_by=NISABA, reported_at=loc, status='asserted')


def record(cat, pid, items, counts):
    data = dict(snapshot='update' if pid in cat.current else 'base', occurrences=[])
    row = dict(source=SOURCE, source_id=pid, url=URL, status='asserted',
        basis='Named work and item, numbered edition or explicit museum inventory',
        publications=[], issues=[], resources=[], details=data)
    for i, r in items:
        section = r['section']
        label = r['cited_as']
        loc = locator(r)
        details = compact(dict(index_line=i, section=section, topic=GROUPS[section][0],
                         reference=loc, cited_as=label, date=r['date'], recipients=r['recipients'],
                         carrier=r['role'] if section.startswith('J') else None,
                         object_group=r['role'] if section == 'K' else None,
                         status='asserted', anchor=anchor(cat, r)))
        if label.startswith('L. '):
            number = label.split()[-1].zfill(5)
            if 326 not in cat.owners[pid] or r['value'] != 'Ist L '+number:
                raise ValueError(f'Check Istanbul inventory {pid}')
            details['tcti3_anchor'] = publication(cat, pid, 223528, number)
        if report := group_report(cat, pid, section, counts, row['issues']):
            details['collection_history'] = report
        data['occurrences'].append(details)
        row['publications'].append(dict(**WORK, status='asserted', type='discussion',
                                        reference=loc+', '+label))
        if ref := reference(r, loc):
            row['publications'].append(ref)
        if section in ('G', 'J1', 'J2') or (section == '4' and pid in
                                          ('P132477', 'P501389', 'P108953')):
            coverage = 'quoted passage' if section == '4' else 'formula column'
            row['resources'].append(reading(NISABA, loc+', '+label, URL, coverage))
        if section == 'K' and r['role'].endswith('bulla') and pid not in ('P110707', 'P110728'):
            row['resources'].append(reading(NISABA, loc+', '+label, URL, 'seal column', face='seal'))
        special(cat, pid, row, r)
    row['issues'].extend(dates(cat, pid, data['occurrences']))
    return compact(row)


COMPARISONS = [
    ('P132934', 'P128257', 'same_person', 'asserted', 'p. 92 n. 212',
     'Notizia identifies the smith in both records as the same person.'),
    ('P108922', 'P501650', 'same_mission', 'asserted', 'p. 97',
     'Notizia assigns the two successive days to the same mission of Šu-Eštar.'),
    ('P127684', 'P501368', 'same_person', 'asserted', 'p. 98',
     'Notizia cites Subi as courier in both records.'),
    ('P108951', 'P501368', 'same_person', 'candidate', 'p. 98',
     'Notizia proposes an identification of Subi across these entries.'),
]


def rows(cat):
    records = defaultdict(list)
    sizes, counts = Counter(), Counter()
    skipped = set()
    for i, r in table('dossiers'):
        sizes[r['section']] += 1
        if not r['cdli_id']:
            skipped.add(r['cited_as'])
            continue
        records[r['cdli_id']].append((i, r))
    if sizes != {k: g[1] for k, g in GROUPS.items()} or skipped != UNASSIGNED:
        raise ValueError('Recheck Nisaba 22 tables A–K and n. 212')
    out = {pid: record(cat, pid, items, counts) for pid, items in records.items()}
    for prefix, groups in [('L.', ISTANBUL), ('BM', BRITISH)]:
        for section, spans in groups.items():
            for span, _, expected in spans:
                n = counts[section, prefix, span]
                if n != expected + int(section == 'A' and span == '7603–8103'):
                    raise ValueError(f'Check table {section}, {prefix} {span}, found {n}')
    for p, q, kind, status, ref, evidence in COMPARISONS:
        for src, dst in ((p, q), (q, p)):
            out[src].setdefault('relations', []).append(dict(kind=kind, target=dst, identity_merge=False,
                evidence=evidence, reference=ref, status=status, key=NISABA, url=URL))
    return (out[pid] for pid in sorted(out))
