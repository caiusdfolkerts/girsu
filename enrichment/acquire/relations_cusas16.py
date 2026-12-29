"""Factual page and line index of Notizia's review of CUSAS 16."""
from __future__ import annotations

import csv
from pathlib import Path

from .relations_legal import witness
from .relations_notizia import publication
from ..common import compact

SOURCE = 'relations_cusas16'
KEY = 'bdtns:B006251'
URL = ('https://www.academia.edu/982559/Review_of_S_Garfinkle_H_Sauren_M_Van_De_Mieroop_'
       'Ur_III_Tablets_from_the_Columbia_University_Libraries_CUSAS_16_Bethesda_MD_CDL_Press_2010')
CONTENTS = 'https://www.ub.edu/ipoa/wp-content/uploads/2021/08/20131AuOr00Index.pdf#page=1'
WORK = dict(key=KEY, authors='Palmiro Notizia', designation='Aula Orientalis 31/1',
            year='2013', title='Ur III Tablets from the Columbia University Libraries',
            pages='151–174', url=URL)
BOOKS = {'cusas': ('CUSAS 16', 172553, 'bdtns:B006187'),
         'otr': ('OTR', 30383, 'bdtns:B000038'),
         'abtr': ('ABTR', 7574, 'bdtns:B000005'),
         'cbtlcu': ('CBTLCU', None, 'bdtns:B000258')}
# CUSAS 16 no., expressed reservations and other differences in Table 1.
COMPARISONS = {
    36: 'The concordance follows Englund, but Notizia questions the fit of Lau’s description.',
    51: 'The month names differ, Dumuzi in CUSAS 16 and Šulgi in OTR.',
    87: 'Notizia places the damage on the reverse, while OTR describes the obverse.',
    99: 'Sauren’s copy is legible where OTR reports few readable signs on the reverse.',
    110: 'The OTR description gives nine lines per face. Notizia counts three on the reverse.',
    132: 'Notizia gives Šulgi 48, compared with Šulgi 47 in OTR.',
    138: 'Notizia distinguishes Enlil from the recipient Dungi in Lau’s description.',
    163: 'The year name differs from Lau’s description.',
    234: 'Notizia reports that the text lacks the Susa reference in Lau’s description.',
    245: 'Notizia gives day 18 in CUSAS 16, compared with 28 in OTR.',
}
QUALIFIED = {33, 36, 110, 234}
# Line and item conclusions only. There are no readings or photographs here.
NOTES = {
    1: 'The reviewer did not have a photograph for this item.',
    5: 'Interpretation uncertain. The author compares no. 269.',
    7: 'The review supplies the reverse omitted from the transliteration in CUSAS 16.',
    12: 'Copy and photograph place line 15 at the end of the obverse.',
    21: 'Personal names recur in TÉL 237. Notizia proposes Ibbi-Suen 3 for this entry.',
    33: 'The proposed date depends on identifying this text with OTR 217.',
    46: 'The proposed personal name applies to both line 5 and the seal.',
    47: 'The photograph and the copy in ABTR 14 inform the spelling in line 16. '
        'The reading of line 29 expresses day 27 by subtraction.',
    52: 'For line 26, Notizia cites the photograph, copy and OTR description for the Šulgi month.',
    89: 'Copy and photograph support a different name from the collated CUSAS 16 reading.',
    92: 'The reviewer did not have a photograph for this item.',
    139: 'Notizia rejects the personal-name interpretation in line 13.',
    143: 'The reviewer favors Arnold’s copy over Sauren’s on photographic evidence.',
    177: 'The corrections include the seal patronymic.',
    184: 'Notizia rejects the personal-name interpretation in line 18.',
    191: 'The reviewer uses SAT 1 no. 180 as a complementary text and notes a different envoy.',
    192: 'The photograph fails to support the published destination in line 21.',
    198: 'Notizia interprets line 3 as a personal name.',
    203: 'The two copies differ in line 18. The suggested reading remains uncertain.',
    222: 'The month IX comparisons differ in date. The text two days later lacks the mission detail.',
    269: 'Interpretation uncertain. The author compares no. 5.',
}
DATES = {
    21: ('-/-/IS 3', 'Ibbi-Suen.03.00.00'),
    33: ('-/xidiri/Š 45', 'Šulgi.46.11d.00 (intercalated)'),
    37: ('VIII/11/-', '00.00.08.11'),
    132: ('Š 48', 'Šulgi.48.00.00 (us2-us2 year)'),
    245: ('day 18', '00.00.10.18'),
}


def index(suffix=''):
    with Path(__file__).with_name(SOURCE+suffix+'.tsv').open(encoding='utf-8', newline='') as h:
        yield from csv.DictReader(h, delimiter='\t')


def row(cat, pid):
    return dict(source=SOURCE, source_id=pid, url=URL, status='asserted',
                basis='Numbered edition reference in the review and the CDLI catalogue',
                publications=[], resources=[], relations=[], issues=[],
                details=dict(snapshot='update' if pid in cat.current else 'base',
                             access='indexed author copy', checked='2026-12-27',
                             page_basis='printed folios 151–174, running line 149–172',
                             contents_url=CONTENTS, cdli_anchors=[]))


def numbered(cat, pid, pubid, printed):
    """Compare integer components without dropping the original syntax on either side."""
    numbers = [int(x) for x in printed.split('+')]
    field, = [f for f in cat.by_id[pid] if f.publication_id == pubid
              and f.name == 'publications.exact_reference'
              and [int(x) for x in f.value.split(' & ')] == numbers]
    return field.cite()


def table1(cat, out, item):
    pid = item['cdli_id']
    n = int(item['cusas'] or 0)
    d = out['details']
    anchors = d['cdli_anchors']
    ref = f"p. {item['table1_page']}, Table 1, "
    label = ('CUSAS 16, '+str(n)) if n else ('OTR '+item['otr'])
    ref += label
    out['publications'].append(dict(**WORK, type='concordance', reference=ref, status='asserted'))
    d['concordance'] = {field: item[field] for field in BOOKS if item[field]}
    for field, (title, pubid, key) in BOOKS.items():
        value = item[field]
        if not value:
            continue
        if pubid:
            anchors.append(numbered(cat, pid, pubid, value))
        status = 'candidate' if field == 'otr' and n in QUALIFIED else 'asserted'
        out['publications'].append(dict(key=key, designation=title, reference=value,
            type='reported_reference', reported_by=KEY, reported_at=ref, status=status))
    if n in COMPARISONS:
        out['issues'].append(dict(kind='otr_description_difference', detail=COMPARISONS[n],
                                 reference=ref, url=URL))
    if '+' in item['otr']:
        d['otr_components'] = item['otr'].split('+')
        d['component_scope'] = 'Two OTR numbers in one CUSAS entry. Physical state unspecified.'
    if not n:
        value = item['fragment_number']
        anchors.append(witness(cat, pid, 'accession_no', value).cite())
        d.update(museum_number_as_printed=value, edited_in_cusas16=False)
        out['object'] = dict(preservation='fragment')
    elif not item['otr']:
        # All five in-scope catalogue-only equations have a matching M number.
        # Retain this as corroborating syntax, with no change to the inventory.
        suffix = 'M'+item['cbtlcu']
        field, = [f for f in cat.by_id[pid] if f.name == 'accession_no'
                  and f.value.endswith('; '+suffix)]
        anchors.append(field.cite())
        d['matching_accession_suffix'] = suffix
    if len(anchors) >= 2 and n not in QUALIFIED:
        out.update(status='confirmed',
                   basis='At least two matching publication or accession references in CDLI')


def labels(s):
    return [v for v in s.split(',') if v]


def table2(cat, out, item):
    n = int(item['cusas'])
    ref = f"p. {item['table2_page']}, Table 2, CUSAS 16, {n}"
    out['publications'].append(dict(**WORK, type='commentary', reference=ref, status='asserted'))
    d = out['details']
    if not item['table1_page']:
        d['cdli_anchors'].append(numbered(cat, item['cdli_id'], 172553, item['cusas']))
    lines = labels(item['reading_labels'])
    photos = labels(item['photo_labels'])
    d['review'] = compact(dict(cusas=n, reference=ref, observation=NOTES.get(n),
                       reading_labels=[v.rstrip('?') for v in lines],
                       uncertain_readings=[v[:-1] for v in lines if v.endswith('?')],
                       cites_photo=[v.rstrip('?-') for v in photos],
                       qualified_photo_evidence=[v[:-1] for v in photos if v.endswith(('?', '-'))]))
    if n == 206:
        out['publications'].append(dict(key='bdtns:B000919', designation='UMTBM 3',
            reference='60, obv. 11', type='reported_reference',
            reported_by=KEY, reported_at=ref+', note on line 3', status='asserted'))
    if lines:
        out['resources'].append(dict(kind='transliteration_excerpt', url=URL, key=KEY,
            credit=WORK['authors'], rights='Rights retained by author and other rights holders',
            reference=ref, coverage='individual proposed readings, '+', '.join(lines), status='asserted'))
    if n == 33:
        out['issues'].append(dict(kind='conditional_date_difference', url=URL,
            reference=ref, detail='Notizia proposes intercalary XI of Šulgi 45 if the OTR '
            'concordance holds. CDLI gives the intercalary month in Šulgi 46.'))


def primary(cat, item):
    pid = item['cdli_id']
    n = int(item['cusas'] or 0)
    out = row(cat, pid)
    if item['table1_page']:
        table1(cat, out, item)
    if item['table2_page']:
        table2(cat, out, item)
    if n in DATES:
        printed, modern = DATES[n]
        d = out['details']
        d['date_comparison'] = dict(as_reported=printed, status='candidate' if n == 33 else 'asserted',
                                    cdli=witness(cat, pid, 'dates_referenced', modern).cite())
    return out


# P, BM number and the exact source-reported location of the collation.
COLLATIONS = {'P131364': 'BM 020584', 'P131367': 'BM 020535'}
COMPARE_DATES = {'P131183': 'VIII/12/-', 'P136223': 'II/12/-', 'P295839': 'II/14/-',
                 'P340541': 'V/22/-', 'P356020': 'IX', 'P107041': 'IX', 'P107045': 'IX'}


def compare(cat, out, item, main):
    """Tie both passages to the note without asserting that two tablets are identical."""
    n = int(item['cusas'])
    first = out[main[n]]
    pid = item['other_id']
    other = out.setdefault(pid, row(cat, pid))
    field = publication(cat, pid, int(item['publication']), item['exact_reference'])
    d = other['details']
    if field not in d['cdli_anchors']:
        d['cdli_anchors'].append(field)
    loc = first['details']['review']['reference']
    if item['labels']:
        loc += ', note on '+item['labels']
    label = field['publication']+' '+field['evidence']
    if item['other_labels']:
        label += ', '+item['other_labels']
    other['publications'].append(dict(**WORK, type='comparison', reference=loc, status='asserted',
                                       cited_as=label))
    kind = 'cited_comparison'
    if n == 191:
        kind = 'complementary_document'
        note = 'Notizia treats SAT 1 no. 180 as complementary and distinguishes the named envoys.'
    elif n == 222 and pid == 'P406485':
        note = 'Nisaba 22 no. 121 is two days later and no longer records the purpose of the journey.'
    elif n == 222:
        note = 'The comparison is qualified by a different month.'
    elif n == 47:
        note = 'The other herdsmen texts support the personal-name comparison.'
    elif n == 21:
        note = 'Notizia compares the series of personal names. The dates belong to separate records.'
    elif n == 204:
        note = 'The comparison specifically concerns the envelope.'
    elif n in (5, 269):
        note = 'Both entries note uncertainty about interpretation.'
    else:
        note = 'The review compares the reading with a passage in the cited item.'
    rel = dict(kind=kind, status='asserted', target_scheme='cdli', identity_merge=False, url=URL,
               reference=loc, evidence=note, reported_by=KEY, reported_at=loc, compared_item=label)
    first['relations'].append(dict(**rel, target=pid, role='reviewed_item'))
    # Both nos. 5 and 269 already contain the reciprocal comparison.
    if n not in (5, 269):
        other['relations'].append(dict(**rel, target=first['source_id'], role='comparandum'))
    if pid in COLLATIONS:
        inventory = COLLATIONS[pid]
        d['cdli_anchors'].append(witness(cat, pid, 'museum_no', inventory).cite())
        d['reported_collation'] = dict(name='Noemi Borrelli', month='2011-10',
            museum_no='BM '+str(int(inventory[3:])), reported_by=KEY, reported_at=loc,
            lines=item['other_labels'], status='asserted')
    if pid in COMPARE_DATES:
        d['date_in_comparison'] = COMPARE_DATES[pid]


def rows(cat):
    out, main, otr = {}, {}, []
    for item in index():
        pid = item['cdli_id']
        n = item['cusas']
        if pid in out or (n and int(n) in main):
            raise ValueError(f'Duplicate Columbia entry at {pid}')
        if n:
            main[int(n)] = pid
        if item['otr']:
            otr.extend(int(s) for s in item['otr'].split('+'))
        out[pid] = primary(cat, item)
    if len(out) != 264 or len(main) != 260 or sorted(otr) != list(range(1, 259)):
        raise ValueError('Check the OTR numbering and Columbia coverage')
    if sum('review' in r['details'] for r in out.values()) != 141:
        raise ValueError('Check the corrections in Table 2')
    for item in index('_cross'):
        compare(cat, out, item, main)
    for pid in sorted(out):
        yield compact(out[pid])
