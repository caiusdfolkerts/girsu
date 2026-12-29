"""Printed locators for the accounts and official lists in Nisaba 22.

The headings describe office holders or the administrative district of
an account. They make no claim about an object's excavation site.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .relations_expenses import dates
from .relations_legal import page, table, witness
from .relations_nisaba22 import AUTHOR, NISABA, RIGHTS, URL, WORK, check_inventory
from .relations_notizia import anchor, publication
from .relations_routes import linked
from ..common import compact

SOURCE = 'relations_accounts'
GROUPS = {'M': 'Table M', 'A': 'Ayakala, supervisor or captain',
          'B': 'Ayakala, brewer', 'C': 'Ur-Nungal, messenger'}
NOTES = {
    'P109913': ('p. 48', 'Notizia proposes that Alla in the offering records is the scribe '
                'in this account. The identification is tentative.'),
    'P110891': ('pp. 48, 102–103, 322', 'Pages 48 and 322 give TCTI 1. The reference on '
                'pp. 102–103 gives TCTI 2, recorded as a candidate in the route index.'),
    'P127698': ('pp. 48, 160', 'The study twice gives month VI. On p. 160 it also notes '
                'a two-day allocation. CDLI lists day 2 with no month.'),
    'P316311': ('pp. 49, 202, 294 n. 300', 'The list and the edition give Amar-Suen 4, '
                'month VI. The author removes this item from Amar-Suen 8, month XI.'),
    'P114704': ('pp. 322–323', 'The fourth numbered subsection ends on p. 323.'),
    'P203779': ('pp. 324–325', 'The list of officials continues onto p. 325.'),
}


def reference(r):
    if r['group'] == 'C':
        return 'p. 60 n. 143'
    return page(r['location']) + ', ' + GROUPS[r['group']]


def account(r):
    district, station = r['district'], r['station']
    return compact(dict(
        table='M', discussion='p. 106', date=r['date'],
        district=dict(label=district, status='candidate' if district != 'unknown' else 'unresolved'),
        station=dict(label=station, status='candidate' if station != '?' else 'unresolved'),
        commodities=r['goods'].split(), numbered_subsections=(
            int(r['numbered_subsections']) if r['numbered_subsections'] else None)))


def record(cat, pid, entries, editions):
    r = entries[0][1]
    label = r['cited_as']
    if label == 'Veldhuis, ZA 91, GIS 9':
        controls = [witness(cat, pid, 'accession_no', 'GIS 09').cite(),
                    publication(cat, pid, 48925, '101-102')]
        book = 'cdli:48925'
    else:
        controls = [anchor(cat, r)]
        book = 'cdli:' + r['anchor']
    if label.startswith('No. '):
        edition = editions[r['value']]
        controls.extend(check_inventory(cat, pid, edition))
        if any(row['date'] != edition['date'] for _, row in entries):
            raise ValueError(f'Check Nisaba 22 edition date for {label}')
        book = None
    d = dict(checked='2026-12-27', snapshot='update' if pid in cat.current else 'base',
             cited_as=label, anchors=controls, occurrences=[])
    out = dict(source=SOURCE, source_id=pid, url=URL, status='asserted',
               basis='Printed item and checked edition number or inventory',
               publications=[], resources=[], relations=[], issues=[], details=d)
    for line, item in entries:
        loc = reference(item)
        if item['cited_as'] != label or item['value'] != r['value']:
            raise ValueError(f'Check account identity at {pid}')
        if item['group'] == 'M':
            detail = account(item)
        else:
            detail = dict(list=GROUPS[item['group']], date=item['date'])
            if item['group'] == 'A':
                detail['role'] = 'captain' if pid == 'P106896' else 'supervisor'
                detail['qualification'] = ('Notizia identifies the captain with the supervisor. '
                                           'He leaves his possible identification with the '
                                           'official of the Ayakala dossier open.')
        d['occurrences'].append(dict(index_line=line, reference=loc, **detail))
        out['publications'].append(dict(**WORK, type='discussion', reference=loc, status='asserted'))
        if book:
            out['publications'].append(dict(key=book, designation=label, type='reported_reference',
                reference=label, reported_by=NISABA, reported_at=loc, status='asserted',
                key_status='asserted', url=URL))
    # Compare only the separate lists. Table M gives ranges, while CDLI can
    # list just some of the individual months within those ranges.
    out['issues'].extend(dates(cat, pid, [item for _, item in entries if item['group'] != 'M']))
    if pid in NOTES:
        loc, note = NOTES[pid]
        d['note'] = dict(reference=loc, detail=note)
        if pid == 'P110891':
            out['issues'].append(dict(kind='volume_difference_within_work',
                reference=loc, key=NISABA, detail=note))
    if pid == 'P133592':
        loc = 'p. 49, TÉL 84'
        d['name_locators'] = dict(Abbagina='line 1', Dadaĝu='line 2', father='line 3')
        for kind, language, scope in [('transliteration', 'Sumerian', 'lines 1–10'),
                                      ('translation', 'Italian', 'lines 1–8, date marked only')]:
            out['resources'].append(dict(key=NISABA, kind=kind, language=language, url=URL,
                status='asserted', credit=AUTHOR, rights=RIGHTS, reference=loc, coverage=scope))
    if pid == 'P133570':
        tag = publication(cat, 'P110706', 1648545, '836')
        out['publications'].append(dict(key='cdli:48925', type='reported_reference',
            designation='Veldhuis 2001', reference='p. 91, text 836', reported_by=NISABA,
            reported_at='p. 322 n. 301', status='asserted', url=URL))
        out['relations'].append(dict(kind='cross_reference', target_scheme='cdli', target='P110706',
            identity_merge=False, status='candidate', url=URL, reported_by=NISABA,
            reported_at='p. 322 n. 301', reference='Veldhuis 2001 p. 91, 836',
            target_field=tag['source_pointer'], target_value=tag['evidence'],
            target_link_id=tag['link_id'], target_publication_id=tag['publication_id'],
            evidence='The footnote on TÉL 62 points to the tag with the comparable pair '
                     'of officials. Nisaba 22, Table K, p. 107 supplies the TCTI 1 label.'))
    return out


def rows(cat):
    by_id, ids, groups = defaultdict(list), {}, Counter()
    editions = {r['number']: r for _, r in table('nisaba22')}
    for line, r in table('accounts'):
        pid = r['cdli_id']
        if ids.setdefault(r['cited_as'], pid) != pid:
            raise ValueError(f"Ambiguous item {r['cited_as']}")
        by_id[pid].append((line, r))
        groups[r['group']] += 1
    if groups != {'M': 23, 'A': 10, 'B': 5, 'C': 2} or len(by_id) != 37:
        raise ValueError('Check Table M and official lists')
    out = {pid: record(cat, pid, entries, editions) for pid, entries in by_id.items()}
    linked(('No. 28', 'No. 73'), 'p. 60 n. 143', 'same_official', 'asserted',
           'Notizia identifies the courier Ur-Nungal of no. 28 as a recurrent bearer in no. 73.',
           out, ids)
    for pid in sorted(out):
        yield compact(out[pid])
