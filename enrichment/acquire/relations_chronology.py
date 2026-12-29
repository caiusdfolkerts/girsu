"""Chronology in N.A.B.U. 2008/60 and Notizia, Nisaba 22, Figure 3 n. 300.

Keep the dated occurrences separate. A removal from a chronological list
may concern its grouping rather than the date read on the tablet.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import re

from .relations_expenses import SERIES, comparable_date
from .relations_legal import page, table, witness
from .relations_nisaba22 import URL, WORK, check_inventory
from .relations_notizia import NISABA, anchor
from ..common import compact

SOURCE = 'relations_chronology'
NOTE_URL = 'https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2008-3.pdf'
NOTE = dict(key='nabu:2008:60', authors='Palmiro Notizia, Francesco Pomponio',
            title='Sui messenger texts e sui testi-še-ur₅-ra di Umma e di Girsu',
            designation='N.A.B.U. 2008/60', year='2008', pages='81–82')
THESIS = 'bdtns-abbrev:messaggeri-diss'
TOTALS = {'AS 1': 15, 'AS 2': 18, 'AS 3': 8, 'AS 4': 9, 'AS 5': 13, 'AS 6': 13,
          'AS 7': 8, 'AS 8': 41, 'AS 9': 73, 'ŠS 1': 24, 'ŠS 2': 6, 'ŠS 3': 13,
          'ŠS 4': 5, 'ŠS 5': 4, 'ŠS 7': 1, 'ŠS 8': 10, 'ŠS 9': 2}
NOTES = {
    'P204525': 'BPOA 1 no. 165 appears twice under AS 3, in month III and without a month. '
               'Note 300 corrects the entry to month V.',
    'P112778': 'DAS 120 occurs in months IX and XI of AS 9. Note 300 removes the month IX entry only.',
    'P114990': 'The earlier list puts MVN 7 no. 59 in AS 8. Note 300 removes this assignment '
               'and gives Šulgi 28, month III, as does Table F on p. 68.',
    'P114999': 'Note 300 removes MVN 7 no. 73 from AS 8. It gives Šulgi 28, month III. '
               'Table F on p. 68 gives the same year with month I.',
    'P316311': 'Note 300 removes no. 11 from AS 8, month XI. The edition on p. 202 '
               'places BM 15150 in AS 4, month VI.',
    'P129618': 'Note 300 corrects SET 208 from Šū-Suen 2, month II to month III.',
    'P132357': 'Note 300 removes TCTI 2 no. 2756 from the list. Note 121 still gives '
               'Šū-Suen 4, month VI. No replacement date is inferred.',
    'P132819': 'The 2008 note 4 gives AS 7 and explicitly rejects Šū-Suen 1.',
    'P406155': 'Note 300 gives AS 4, month V for no. 100. The numbered edition gives IV.',
    'P124753': 'The addition identifies Gomi, Orient 16 no. 152 and month IV. '
               'No. 150 is a separate citation under the same month in 2008.',
}
QUESTIONS = {
    'P340502': 'The 2008 list prints BPOA 1, 1847. The numbered Girsu text is in BPOA 2. '
               'Nisaba 22, Table H, p. 89 gives volume 2, no. 1847 and the same year and month.',
    'P110228': 'The list prints HCL 358. HLC 358 matches the number, year and month.',
    'P102410': 'The list gives Yoshikawa, ASJ 10 p. 249 no. 7. CDLI gives p. 259 in the '
               'publication link and 257 in the heading.',
    'P102417': 'The list gives Yoshikawa, ASJ 10 p. 251 no. 14. CDLI gives p. 261 in the '
               'publication link and 257 in the heading.',
}
TUT = {'P135803', 'P135811', 'P135816'}


def locate(r):
    if r['year'] == '2009':
        return WORK, page(r['page'])+' n. 300, Figure 3, '+r['cited_as']
    work = dict(**NOTE, url=NOTE_URL+'#page='+str(int(r['page'])-56))
    if r['action'] == 'note 4':
        return work, 'p. 82 n. 4, '+r['cited_as']
    date = r['date'].split('/')
    month = r['qualification'] or date[1].upper()
    return work, 'p. '+r['page']+', '+date[0]+', '+month+', '+r['cited_as']


def scope(r):
    if r['action'] == 'remove':
        if r['cdli_id'] in {'P114990', 'P114999'}:
            return 'replacement_date'
        if r['cdli_id'] == 'P132357':
            return 'list_context'
        return 'withdrawn_date'
    return 'date'


def report(r, work, ref, status):
    label = r['cited_as']
    if label.startswith(('No. ', 'L. ', 'ICP ')):
        return
    citation = dict(type='reported_reference', designation=label, status=status,
                    reported_by=work['key'], reported_at=ref, url=work['url'])
    if label.startswith('Notizia, MT,'):
        citation.update(key=THESIS, reference=r['value'], authors='Palmiro Notizia',
            title='I messenger texts da Girsu della Terza Dinastia di Ur',
            publication_status='doctoral thesis, forthcoming in Nisaba as reported in 2008',
            title_reference='p. 82 n. 2', title_url=NOTE_URL+'#page=26')
    elif label.startswith('WMAH'):
        citation.update(key=SERIES['WMAH'], reference=label.split()[-1])
    else:
        key = 'cdli:'+r['anchor']
        if r['cdli_id'] == 'P340502':
            # Bind the printed reference to its own volume and leave the
            # possible correspondence with volume 2 to the issue note.
            key = 'cdli:110425'
            citation['key_issues'] = ['Number and volume disagree with the proposed CDLI match.']
        citation.update(key=key, reference=label)
    return citation


def variants(out, pid, printed, modern):
    current = modern.value.replace('--', '00').split(' (')[0]
    if not re.fullmatch(r'(?:Šulgi|Šū-Suen|Amar-Suen|Ibbi-Suen)\.\d\d\.\d\dd?\.\d\d', current):
        return
    # Compare only the stated year and, when available, the month.
    # Alternative dates and references explicitly withdrawn are separate.
    for entry in printed:
        if entry['date_role'] not in {'date', 'replacement_date'}:
            continue
        value = entry['date']
        c = comparable_date(value)
        if not c:
            continue
        year, month = c.rsplit('.', 2)[:2]
        modern_year, modern_month = current.rsplit('.', 2)[:2]
        if year != modern_year or (month != '00' and month != modern_month):
            out['issues'].append(dict(kind='published_date_difference', date=value,
                reference=entry['reference'], key=entry['key'], url=entry['url'], **modern.cite(),
                detail='The listed year or month differs from CDLI, including differences in precision.'))


def record(cat, pid, entries, editions):
    status = 'candidate' if pid in TUT or pid in {'P110228', 'P340502'} else 'asserted'
    data = dict(snapshot='update' if pid in cat.current else 'base', checked='2026-12-27',
                occurrences=[], cdli_anchors=[])
    out = dict(source=SOURCE, source_id=pid, url=locate(entries[0][1])[0]['url'],
               status=status, basis='Numbered edition or collection mark with a documentary anchor',
               publications=[], issues=[], details=data)
    for line, r in entries:
        work, ref = locate(r)
        a = anchor(cat, r)
        if a not in data['cdli_anchors']:
            data['cdli_anchors'].append(a)
        label = r['cited_as']
        if r['anchor'] == '110576':
            edition = editions[r['value']]
            if r['year'] == '2008' and label != 'Notizia, MT, '+r['value']+' ('+edition['inventory']+')':
                raise ValueError(f'Check unpublished messenger inventory at {pid}')
            for field in check_inventory(cat, pid, edition):
                if field not in data['cdli_anchors']:
                    data['cdli_anchors'].append(field)
            data['edition_comparison'] = dict(key=NISABA, number=r['value'], date=edition['date'],
                page=edition['first'], inventory=edition['inventory'], url=URL)
        item = compact(dict(index_line=line, cited_as=label, date=r['date'], date_role=scope(r),
            qualification=r['qualification'], action=r['action'], page=r['page'], key=work['key'],
            reference=ref, url=work['url'], status=status))
        data['occurrences'].append(item)
        out['publications'].append(dict(**work, type='chronology', status=status, reference=ref))
        if other := report(r, work, ref, status):
            out['publications'].append(other)
    if pid in NOTES:
        data['chronology_note'] = NOTES[pid]
    if pid in QUESTIONS or pid in TUT:
        why = QUESTIONS.get(pid, 'TU is printed here. The proposed TUT match has the same '
                            'number, year and month. The abbreviation remains uncertain.')
        out['issues'].append(dict(kind='chronology_citation_difference', detail=why, url=out['url']))
        if pid in {'P102410', 'P102417'}:
            data['cdli_anchors'].append(witness(cat, pid, 'designation',
                'ASJ 10, 257 '+('07' if pid=='P102410' else '14')).cite())
    if pid == 'P107423':
        data['cdli_anchors'].append(witness(cat, pid, 'museum_no', 'NMS A.1907.690.50').cite())
    if pid == 'P132357':
        out['publications'].append(dict(**WORK, type='discussion',
            reference='p. 42 n. 121, TCTI 2, 2756', status='asserted'))
        data['seal_observation'] = dict(key=NISABA, reference='p. 42 n. 121', url=URL,
                                      impression_reported=False, date='ŠS 4/vi/-')
    if modern := next((f for f in cat.by_id[pid] if f.name=='dates_referenced'), None):
        variants(out, pid, data['occurrences'], modern)
    return compact(out)


def rows(cat):
    entries = defaultdict(list)
    totals, changes = Counter(), Counter()
    editions = {r['number']: r for _, r in table('nisaba22')}
    for line, r in table('chronology'):
        pid = r['cdli_id']
        if r['action'] == 'list':
            totals[r['date'].split('/')[0]] += 1
        elif r['year'] == '2009':
            changes[r['action']] += 1
        elif r['action'] != 'note 4' or pid != 'P132819':
            raise ValueError(f'Check chronology row {line}')
        if not pid:
            if r['cited_as'] != 'DC 598':
                raise ValueError(f'Missing chronology target {line}')
            continue
        entries[pid].append((line, r))
    if totals != TOTALS or changes != {'add': 39, 'remove': 5, 'note': 2, 'correct': 2}:
        raise ValueError('Check annual counts and Figure 3 note 300')
    for pid in sorted(entries):
        yield record(cat, pid, entries[pid], editions)
