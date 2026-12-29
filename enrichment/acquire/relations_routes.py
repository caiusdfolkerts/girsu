"""Paired messenger documents, published readings and itinerary hypotheses.

All comparisons are internal to the printed study. Only explicitly related
pairs are linked. Group chronology does not supply a date written on clay.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .relations_expenses import SERIES, dates
from .relations_legal import table, witness
from .relations_nisaba22 import AUTHOR, NISABA, RIGHTS, URL, WORK
from .relations_notizia import anchor, publication
from ..common import compact

SOURCE = 'relations_routes'

# Printed location of the reading, numbered coverage, and the location of
# a direct Italian translation where present. Date lines can be labelled
# as dates in the translation without a separate rendering.
READINGS = {
    'P113534': ('p. 100 n. 222', 'rev. 24', None),
    'P136215': ('p. 26 n. 53', 'obv. 8, rev. 13–16', None),
    'P108857': ('p. 29', 'obv. 1–13, rev. 14–21', 'p. 29'),
    'P132968': ('p. 29', 'group assignment example, A', 'p. 29'),
    'P110356': ('p. 29', 'group assignment example, A', 'p. 29'),
    'P120145': ('p. 30', 'group assignment example, B', 'p. 30'),
    'P107059': ('p. 30', 'group assignment example, B', 'p. 30'),
    'P110656': ('p. 30', 'obv. 1–6, rev. 7–11', 'p. 30'),
    'P108833': ('p. 43', 'obv. 1–4, rev. 5–8, seal 1–3', None),
    'P108940': ('p. 43', 'rev. 14–19', None),
    'P114966': ('p. 70', 'lines 1–6', None),
    'P114971': ('p. 70', 'lines 1–8', None),
    'P135791': ('p. 75', 'obv. 1–11, rev. 12–21, left edge 22', None),
    'P114543': ('p. 76', 'obv. 1–3, rev. 4–5', None),
    'P315958': ('p. 84', 'obv. 1–7, rev. 8–15, left edge 16', None),
    'P406490': ('p. 84', 'obv. 1–8, rev. 9–17', None),
    'P132273': ('pp. 85–86', 'obv. 1–8, rev. 9–15', 'pp. 85–86'),
    'P102410': ('p. 86', 'obv. 1–6, rev. 7–8', 'p. 86'),
    'P201274': ('pp. 86–87', 'obv. 1–5, rev. 6–8', 'p. 87'),
    'P204501': ('pp. 88–89', 'obv. 1–3, rev. 4–9', 'p. 89'),
    'P132477': ('p. 92', 'purpose of the bread ration', None),
}
EXCERPTS = {'P113534', 'P136215', 'P132968', 'P110356', 'P120145', 'P107059', 'P108940', 'P132477'}

# pp. 25–26. The status qualifies the proposed complementarity, including
# the caveat for no. 86 at p. 26 n. 52. No pair is a physical join.
PAIRS = [
    ('ABTR 9', 'HLC 356'),
    ('SAT 1, 120', 'SAT 1, 145'),
    ('MVN 17, 152', 'Durand, RA 73, 20'),
    ('No. 86', 'BPOA 1, 172'),
    ('SAT 1, 158', 'UDT 81'),
    ('Szlechter, RA 59, FM 56', 'SAT 1, 151'),
    ('MVN 20, 122', 'SAT 1, 142'),
    ('RTC 343', 'RTC 342'),
    ('MVN 9, 128', 'HLC 290'),
]
# These compact rows use labels from the index. A repeated label always
# points to the same record even if it is in both Table 8 and Table 9.
COMPARISONS = [
    ('No. 106', 'No. 109', 'same_officials', 'asserted', 'p. 32 n. 69',
     'The same group appears on days 2 and 3 of month IX.'),
    ('No. 109', 'MTBM 161', 'same_officials', 'asserted', 'p. 32 n. 69',
     'The same group appears on days 3 and 4 of month IX.'),
    ('DAS 41', 'DAS 191', 'possible_same_caravan', 'candidate', 'pp. 42–43',
     'Notizia proposes one caravan under Nūr-ilī despite differences in the rations.'),
    ('HLC 331', 'MTBM 61', 'same_recipients', 'asserted', 'p. 47 n. 128',
     'The two Ayakala entries list the same recipients.'),
    ('HLC 361', 'HSS 4, 81', 'same_recipients', 'asserted', 'p. 47 n. 128',
     'The author places both in AS 5 month VI and notes the same recipients.'),
    ('MVN 7, 33', 'MVN 7, 39', 'same_official', 'asserted', 'p. 70',
     'Udamu receives different goods in the Ayakala and Kaĝu records of Šulgi 34 month VI.'),
    ('HSS 4, 87', 'No. 75', 'same_delegation', 'asserted', 'pp. 83, 87',
     'Six months separate the records. The study links the representatives and their entourage of thirty.'),
    ('No. 44', 'No. 124', 'round_trip', 'asserted', 'p. 84',
     'Notizia connects the two journeys of twenty people between Kinunir and Ur, in Šulgi 48 month XII.'),
    ('Yoshikawa, ASJ 10, 7', 'Princeton 2, 276', 'parallel_passages', 'asserted', 'pp. 86–88',
     'The author compares the journey formula and the date AS 1 month VI.'),
    ('Princeton 2, 276', 'No. 75', 'parallel_passages', 'asserted', 'p. 87',
     'The same journey formula and date also occur in no. 75.'),
    ('DAS 174', 'DAS 202', 'overlapping_recipients', 'asserted', 'p. 91',
     'Some recipients overlap. A damaged day number makes the apparent date agreement uncertain.'),
    ('TCTI 2, 3729', 'Rochester 152', 'same_worker', 'asserted', 'p. 92 n. 212',
     'The author identifies the smith in both records.'),
    ('L. 5249', 'TCTI 2, 3729', 'same_worker', 'candidate', 'p. 92 n. 212',
     'The reference to Susa in L. 5249 is used to discuss the smith’s origin.'),
    ('DAS 146', 'DAS 144', 'same_mission', 'asserted', 'pp. 95–96',
     'The prose treats these as successive days of the wool assignment.'),
    ('DAS 144', 'RTC 388', 'same_mission', 'asserted', 'pp. 95–96',
     'The same three couriers continue into month II. The author proposes a change of station.'),
    ('RTC 388', 'ICP 1234', 'overlapping_recipients', 'asserted', 'pp. 95–96',
     'Two couriers recur. Aya-nīšu takes the place of Ahušunī.'),
    ('DAS 199', 'DAS 171', 'overlapping_recipients', 'asserted', 'pp. 95–97',
     'The review of the two rosters identifies Šu-Eštar, throne bearers and three couriers.'),
    ('DAS 171', 'DAS 196', 'different_stations', 'candidate', 'pp. 95–97',
     'Different recipients on the same day lead the author to posit two separate stations.'),
    ('DAS 181', 'DAS 184', 'overlapping_recipients', 'asserted', 'pp. 96–97',
     'The author traces Šu-Eštar and the same couriers on successive days.'),
    ('DAS 184', 'TCTI 2, 4185', 'overlapping_recipients', 'asserted', 'pp. 96–97',
     'The same assignment and couriers recur on days 7 and 8.'),
    ('TCTI 2, 4185', 'DAS 197', 'parallel_assignments', 'asserted', 'pp. 96–97',
     'Three names recur and the allocations for those in prison agree at 14 sila of beer and 24 of bread.'),
    ('DAS 197', 'RTC 397', 'overlapping_recipients', 'asserted', 'pp. 96–97',
     'The comparison follows two officials and their assignments on consecutive days.'),
    ('DAS 168', 'L. 5579', 'same_mission', 'asserted', 'p. 97',
     'The assignment of Šu-Eštar recurs on days 7 and 8 of month III.'),
    ('DAS 204', 'Jean, RA 19, 25', 'same_official', 'candidate', 'p. 98',
     'Notizia proposes that Subi is the same courier.'),
    ('Jean, RA 19, 25', 'L. 5221', 'same_official', 'candidate', 'p. 98',
     'The comparison uses Subi’s title in the two texts.'),
    ('DAS 183', 'RTC 390', 'possible_same_statue', 'candidate', 'pp. 101–102',
     'The author tentatively connects the sculptors’ journey with the later statue of Šū-Suen.'),
    ('RTC 395', 'RTC 390', 'possible_same_statue', 'candidate', 'pp. 101–102',
     'The author tentatively connects the sculptors’ journey with the later statue of Šū-Suen.'),
    ('TCTI 1, 893', 'TCTI 2, 1021+1022', 'related_accounts', 'candidate', 'pp. 102–103',
     'The author uses shared names to propose a Girsu station and a date in Šū-Suen 1.'),
]

for other in ('TCTI 2, 3298', 'SAT 1, 178', 'WMAH 235'):
    COMPARISONS.append(('TCTI 2, 4160', other, 'possible_contemporaneity', 'candidate',
                        'pp. 101–102', 'Notizia proposes a date near the end of AS 9 for '
                        'TCTI 2 no. 4160 despite its Šū-Suen 1 date formula.'))


def linked(labels, loc, kind, status, evidence, out, ids):
    left, right = (ids[x] for x in labels)
    if left == right:
        raise ValueError(f'Check comparison at {labels}')
    for this, other in [(left, right), (right, left)]:
        out[this]['relations'].append(dict(
            kind=kind, status=status, target_scheme='cdli', target=other, identity_merge=False,
            reference=loc, reported_by=NISABA, reported_at=loc, url=URL,
            cited_pair=list(labels), evidence=evidence))


def links(out, ids):
    for i, labels in enumerate(PAIRS):
        loc = 'p. 25' if i < 3 else 'p. 26'
        status = 'asserted'
        note = 'Notizia pairs the documents by recipient sequence and complementary distributions.'
        if labels[0] == 'No. 86':
            status = 'candidate'
            loc += ' n. 52'
            note = 'Differences in the allocations and stated purposes may indicate different days.'
        elif labels[0] == 'MVN 9, 128':
            note = 'The comparison pairs a single-commodity record with a mixed distribution.'
        linked(labels, loc, 'complementary_document', status, note, out, ids)
    for first, second, kind, status, loc, note in COMPARISONS:
        linked((first, second), loc, kind, status, note, out, ids)
    for x, y in [('HLC 155', 'MVN 22, 68'), ('MVN 22, 68', 'MVN 22, 73'),
                 ('MVN 22, 73', 'Berens 91')]:
        linked((x, y), 'p. 32', 'same_official', 'candidate',
               'The author proposes that the official is the same despite the differing titles.',
               out, ids)


def reading(pid, out):
    if pid not in READINGS:
        return
    loc, span, translation = READINGS[pid]
    short = '_excerpt' if pid in EXCERPTS else ''
    for role, at, language in [('transliteration', loc, 'Sumerian'),
                               ('translation', translation, 'Italian')]:
        if at:
            out['resources'].append(dict(
                kind=role+short, url=URL, key=NISABA, credit=AUTHOR, language=language, rights=RIGHTS,
                status='asserted', reference=at, coverage=span, cited_as=out['details']['cited_as']))


def observations(pid, out, cat):
    d = out['details']
    if pid == 'P136215':
        d['dimensions_as_printed'] = dict(value='47×34×19', unit_specified=False, reference='p. 26 n. 53')
    if pid == 'P108833':
        d['seal_reading'] = dict(owner='Nūr-ilī', lines='1–3', reference='p. 43')
    if pid == 'P406490':
        out['issues'].append(dict(kind='route_difference_within_work', key=NISABA, url=URL,
            detail='The reading at line 15 on pp. 84 and 258 indicates movement from Ur. '
                   'Table H on p. 89 gives movement toward Ur.'))
    if pid == 'P108906':
        out['issues'].append(dict(kind='day_difference_within_work', key=NISABA, url=URL,
            detail='Table 8 on p. 96 gives I/19. The discussion on p. 95 gives I/29 and '
                   'calls I/30 the following day.'))
        d['date_in_prose'] = dict(value='-/i/29', reference='p. 95')
    if pid == 'P108949':
        out['issues'].append(dict(kind='uncertain_day_reading', key=NISABA, url=URL,
            detail='On p. 91 the author discusses the overlap with DAS 174 on II/22. '
                   'Because the date is damaged he favors II/23, also marked uncertain in Table 9.',
            **witness(cat, pid, 'dates_referenced', '00.00.02.22').cite()))
    if pid == 'P133328':
        d['chronology_basis'] = dict(status='candidate', reference='pp. 101–102',
            detail='The proposed chronology places the accession formula before the end of AS 9.')
    if pid in ('P110763', 'P110891'):
        d['account_context'] = dict(reference='pp. 102–103, nn. 227–232 and Table 9',
            status='candidate', location='Ĝirsu', year='Šū-Suen 1',
            basis='Shared names in damaged accounts lacking colophons')
        d['name_locators'] = ({
            'Subi': 'rev. ii′ 9′', 'Iddin-Adad': 'obv. iv 5', 'Puzur-Hāli': 'obv. iii 4, 8',
        } if pid == 'P110763' else {
            'Tan-Upe': 'rev. i 4', 'Subi': 'rev. i 7', 'Aya-nīšu': 'obv. iii′ 5′',
            'Iddin-Adad': 'obv. iii′ 8′, rev. i 7', 'Puzur-Hāli': 'obv. iv′ 34′, 37′',
            'Ayakala': 'obv. v′ 12′'})
    if pid == 'P110891':
        out['issues'].append(dict(kind='volume_difference_within_work', key=NISABA, url=URL,
            detail='Pages 102–103 cite TCTI 2 for 1021+1022. Table M cites TCTI 1, as does CDLI. '
                   'The correspondence for the volume 2 label remains a candidate.'))


def location(r):
    text = r['location']
    at = ('pp. ' if '–' in text or ',' in text else 'p. ')+text
    if r['context'].startswith('Table'):
        at += ', '+r['context']
    return at+', '+r['cited_as']


def record(cat, pid, items):
    status = 'candidate' if pid == 'P110891' else 'asserted'
    label = items[0][1]['cited_as']
    details = dict(snapshot='update' if pid in cat.current else 'base', checked='2026-12-27',
                   cited_as=label, occurrences=[], cdli_anchor=anchor(cat, items[0][1]))
    out = dict(source=SOURCE, source_id=pid, url=URL, status=status,
               basis='Printed item and checked publication number or inventory',
               publications=[], resources=[], relations=[], issues=[], details=details)
    if label.startswith('L. '):
        details['tcti3_anchor'] = publication(cat, pid, 223528, label.split()[-1].zfill(5))
    for line, r in items:
        if anchor(cat, r) != details['cdli_anchor'] or r['cited_as'] != label:
            raise ValueError(f'Check dossier links at {pid}')
        at = location(r)
        where = r['context']
        item = compact(dict(index_line=line, reference=at, context=where, date=r['date']))
        if where == 'Table 8':
            item['proposed_station'] = dict(label=r['detail'], status='candidate')
        elif where == 'Table 9':
            item['chronological_group'] = dict(value=r['detail'], status='candidate')
        elif r['detail']:
            item['detail'] = r['detail']
        details['occurrences'].append(item)
        out['publications'].append(dict(**WORK, type='discussion', reference=at, status=status))
        if r['anchor'].isdigit() and not label.startswith('No. '):
            key = 'cdli:'+r['anchor'] if pid != 'P110891' else 'cdli:39298'
        elif label.startswith('WMAH'):
            key = SERIES['WMAH']
        else:
            continue
        out['publications'].append(dict(key=key, designation=label, type='reported_reference',
            reference=label, reported_by=NISABA, reported_at=at, status=status,
            key_status=status, url=URL))
    out['issues'].extend(dates(cat, pid, details['occurrences']))
    observations(pid, out, cat)
    reading(pid, out)
    return out


def rows(cat):
    by_id, ids, sections = defaultdict(list), {}, Counter()
    for line, item in table('routes'):
        pid = item['cdli_id']
        if ids.setdefault(item['cited_as'], pid) != pid:
            raise ValueError('Ambiguous route reference')
        by_id[pid].append((line, item))
        sections[item['context']] += 1
    if (len(by_id), sections['Table 8'], sections['Table 9']) != (106, 12, 22):
        raise ValueError('Check Tables 8 and 9')
    out = {pid: record(cat, pid, items) for pid, items in by_id.items()}
    links(out, ids)
    for pid in sorted(out):
        yield compact(out[pid])
