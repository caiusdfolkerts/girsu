"""Item index and reported group sizes for Nisaba 22, Tables L and 4.

A count describes a particular group in a document. The counts are
neither cumulative totals nor statements of ethnicity or provenance.
"""
from __future__ import annotations

from collections import defaultdict

from .relations_expenses import SERIES, dates
from .relations_legal import page, table, witness
from .relations_nisaba22 import AUTHOR, NISABA, RIGHTS, URL, WORK, check_inventory
from .relations_notizia import anchor
from ..common import compact

SOURCE = 'relations_groups'
OTHER = {'P234806': 'cdli:78504', 'P120693': 'cdli:28180'}
READING_CHECKS = {
    'P135249': 'Two allocations with the same place sequence and first bearer.',
    'P135250': 'The bearer, title and place at reverse 12–13 support this reading.',
    'P135253': 'The group of five is also indexed as TSU 104 in Table 4 on p. 40.',
}


def item(cat, pid, entries, editions):
    status = 'candidate' if pid in ('P135249', 'P135250') else 'asserted'
    d = dict(checked='2026-12-27', snapshot='update' if pid in cat.current else 'base',
             occurrences=[], subject='Groups and individuals designated elam')
    pubs, readings, issues = [], [], []
    for line, r in entries:
        label = r['cited_as']
        proposal = label.startswith('TSTD ')
        level = 'candidate' if proposal else 'asserted'
        loc = page(r['location']) + ', Table L, ' + label
        x = dict(index_line=line, reference=loc, cited_as=label, status=level, anchor=anchor(cat, r))
        if label.startswith('No. '):
            x['inventory_anchors'] = check_inventory(cat, pid, editions[r['value']])
        if proposal:
            x['reading_check'] = READING_CHECKS[pid]
            issues.append(dict(kind='abbreviation_difference', key=NISABA, reference=loc,
                detail='The indexed label TSTD differs from TSU in CDLI. The corresponding '
                       'item number and passage support a possible identification.'))
        pubs.append(dict(**WORK, status=level, reference=loc, type='discussion'))
        readings.append(dict(key=NISABA, kind='transliteration_excerpt', coverage='Table L entry',
            language='Sumerian', credit=AUTHOR, url=URL, rights=RIGHTS, status=level, reference=loc))
        if not label.startswith('No. '):
            if r['anchor'].isdigit():
                key = 'cdli:'+r['anchor']
            elif r['anchor'].startswith('bdtns:'):
                key = SERIES[label.split()[0]]
            else:
                key = OTHER[pid]
            pubs.append(dict(key=key, type='reported_reference', designation=label, reference=label,
                status=level, key_status=level, reported_at=loc, reported_by=NISABA, url=URL))
        if r['counts']:
            name = label.replace('TSTD ', 'TSU ')
            at = page(r['counts_page']) + ', Table 4, ' + name
            x['group_counts'] = dict(reference=at, values=r['counts'].split(), date=r['date'],
                                     status='asserted')
            pubs.append(dict(**WORK, status='asserted', reference=at, type='discussion'))
            if proposal:
                pubs.append(dict(key=key, type='reported_reference', designation=name, reference=name,
                    status='asserted', reported_at=at, reported_by=NISABA, url=URL))
        d['occurrences'].append(x)
    issues.extend(dates(cat, pid, [r for _, r in entries if r['date']]))
    if pid in ('P120132', 'P120133'):
        number, competitor = ('6', 'P104869') if pid == 'P120132' else ('7', 'P104870')
        designation = 'MVN 19, ' + number.zfill(3)
        d['designation_anchor'] = witness(cat, pid, 'designation', designation).cite()
        issues.append(dict(kind='publication_locator_conflict', key=NISABA, detail=(
            f'CDLI also assigns {designation} to {competitor}. The primary designation, '
            'historical BDTNS heading and bearer named in the published passage agree here.')))
    if pid == 'P128051':
        issues.append(dict(kind='repeated_table_entry', key=NISABA,
            detail='Lafont RA 80 no. 3 on p. 313 and Delaporte ZA 18 no. 7 on p. 321 '
                   'are different publication references to this record.'))
    if pid == 'P405816':
        d['number_check'] = ('No. 76 corresponds to the two groups in the text of HSM 1345. '
                             'BM 23446 shares its catalogue number but was omitted from the editions.')
    return compact(dict(source=SOURCE, source_id=pid, url=URL, status=status,
        basis='Item number checked against the publication or inventory, with labelled exceptions',
        publications=pubs, resources=readings, issues=issues, details=d))


def rows(cat):
    items = defaultdict(list)
    editions = {r['number']: r for _, r in table('nisaba22')}
    counts, labels, outside = 0, set(), []
    for line, r in table('groups'):
        labels.add(r['cited_as'])
        if not r['cdli_id']:
            outside.append(r['cited_as'])
            continue
        if bool(r['counts_page']) != bool(r['counts']) or bool(r['date']) != bool(r['counts']):
            raise ValueError(f'Check Table 4 at line {line}')
        counts += bool(r['counts'])
        items[r['cdli_id']].append((line, r))
    if (len(labels), len(items), counts, outside) != (456, 454, 57, ['HLC 338']):
        raise ValueError('Check Tables 4 and L')
    for pid in sorted(items):
        yield item(cat, pid, items[pid], editions)
