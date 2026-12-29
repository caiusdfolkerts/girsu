"""Item locators in Notizia's catalogue of expenditure reasons, Nisaba 22 §6.

Read the cited item as a bibliographic observation. The printed dates
belong to the table and can differ even within this book.
"""
from __future__ import annotations

from collections import defaultdict
import re

from .relations_legal import table
from .relations_notizia import NISABA, anchor
from .relations_nisaba22 import URL, WORK
from ..common import compact

SOURCE = 'relations_expenses'
SERIES = {'WMAH': 'bdtns:B000422', 'OBTR': 'bdtns:B000038'}
MONTHS = tuple('i ii iii iv v vi vii viii ix x xi xii'.split())
REIGNS = {'Š': 'Šulgi', 'ŠS': 'Šū-Suen', 'AS': 'Amar-Suen', 'IS': 'Ibbi-Suen'}
COMPARISONS = (
    ('P131229', 'P131254', 'SAT 1, 120', 'SAT 1, 145', 135, 257,
     'complementary_document', 'asserted', 'Notizia treats these two assignments as complementary.'),
    ('P356026', 'P107041', 'Nisaba 13, 111', 'MTBM 162', 132, 252,
     'possibly_same_month', 'candidate', 'Notizia proposes that both records date to the same month.'),
)


def comparable_date(value):
    """Supply a comparison string only for a single, unqualified date."""
    m = re.fullmatch(r'(?:(ŠS?|AS|IS) (\d+)|-)/(-|[ivx]+|xidiri)/(-|[0-9]+)', value)
    if not m or m[3] not in (*MONTHS, '-', 'xidiri'):
        return
    year = REIGNS[m[1]]+'.'+m[2].zfill(2) if m[1] else '00.00'
    month = {'-': '00', 'xidiri': '11d'}.get(m[3])
    if not month:
        month = str(MONTHS.index(m[3])+1).zfill(2)
    return '.'.join([year, month, '00' if m[4] == '-' else m[4].zfill(2)])


def dates(cat, pid, readings):
    values = sorted({item['date'] for item in readings if item.get('date')})
    if len(values) > 1:
        yield dict(kind='published_date_variants', dates=values,
                   detail='The same reference has different date notations in the table.')
    modern = next((f for f in cat.by_id[pid] if f.name == 'dates_referenced'), None)
    if not modern:
        return
    current = modern.value.replace('--', '00').split(' (')[0]
    if not re.fullmatch(r'(?:Šulgi|Šū-Suen|Amar-Suen|Ibbi-Suen|00)\.\d\d\.\d\dd?\.\d\d', current):
        return
    differing = [v for v in values if (d := comparable_date(v)) and current != d]
    if differing:
        yield dict(kind='published_date_difference', dates=differing, **modern.cite(),
                   detail='The table and CDLI differ in date reading or precision.')


def locators(items):
    return ('p. ' if len(items) == 1 else 'pp. ') + ', '.join(map(str, sorted(items)))


def record(cat, pid, entries):
    occurrences = []
    anchors = {}
    groups = defaultdict(set)
    dates_seen = set()
    for line, r in entries:
        label, date = r['cited_as'], r['date']
        page = int(r['page'])
        note = int(r['note']) if r['note'] else None
        a = anchor(cat, r)
        if label in anchors and anchors[label] != a:
            raise ValueError(f'Check repeated reference {label}')
        anchors[label] = a
        certainty = 'candidate' if label == 'Fish, MCS 5, 63' else 'asserted'
        occurrences.append(compact(dict(index_line=line, cited_as=label, date=date, page=page,
                                        note=note, status=certainty)))
        dates_seen.add(page)
        if not label.startswith('No. '):
            key = ('cdli:'+r['anchor'] if r['anchor'].isdigit() else SERIES[label.split()[0]])
            groups[key, label, certainty].add(page)
    ref = '§6 '+locators(dates_seen)
    citations = [dict(**WORK, type='discussion', reference=ref, status='asserted')]
    for (key, label, status), pages in groups.items():
        # Keep the inventory with its prefix. Fish's Liv 63 occurs on
        # p. 32 and Szlechter's FM 56 on p. 145 of the cited articles.
        inventory = re.search(r', ((?:Liv|FM) \d+)$', label)
        item = inventory[1] if inventory else label.rsplit(' ', 1)[-1]
        basis = 'named article and inventory' if inventory else 'named work or article and item'
        citations.append(dict(key=key, designation=label, reference=item,
            key_basis=basis, key_status=status,
            reported_by=NISABA, reported_at='§6 '+locators(pages), url=URL,
            type='reported_reference', status=status))
    issues = list(dates(cat, pid, occurrences))
    if pid == 'P406516':
        if not any(a['page'] == 124 and a.get('date') == '-/xi/24' for a in occurrences):
            raise ValueError('Check HSM 6561 date')
        issues.append(dict(kind='date_disagreement_within_work',
            detail='No. 147 has day 24 on p. 124 and day 28 on pp. 197 and 268.',
            key=NISABA, pages=[124, 197, 268]))
    if pid == 'P112797':
        issues.append(dict(kind='abbreviated_reference',
            detail='The page 129 reference lacks Liv. Page 132 explicitly gives Liv 63.'))
    return compact(dict(source=SOURCE, source_id=pid, url=URL, status='asserted',
        basis='Named work and item, or the numbered text in the same volume',
        issues=issues, publications=citations, details=dict(
            scope='catalogue of reasons for expenditure, chapter 6',
            snapshot='update' if pid in cat.current else 'base',
            occurrences=occurrences, anchors=anchors)))


def rows(cat):
    records = defaultdict(list)
    for line, row in table('expenses'):
        if not (111 <= int(row['page']) <= 161):
            raise ValueError(f'Unexpected expense-table page at line {line}')
        if not row['cdli_id']:
            if row['cited_as'] != 'DC 619':
                raise ValueError(f'Unknown label at line {line}')
            continue
        records[row['cdli_id']].append((line, row))
    out = {pid: record(cat, pid, items) for pid, items in records.items()}
    for p, q, first, second, page, note, kind, status, explanation in COMPARISONS:
        for pid, label in ((p, first), (q, second)):
            if not any(o['cited_as'] == label and int(o['page']) == page
                       and (pid != p or o.get('note') == note)
                       for o in out[pid]['details']['occurrences']):
                raise ValueError(f'Check §6 n. {note}, {label}')
        for pid, other in ((p, q), (q, p)):
            out[pid].setdefault('relations', []).append(dict(
                kind=kind, target=other, identity_merge=False, status=status,
                evidence=explanation, key=NISABA, reference=f'§6 p. {page} n. {note}', url=URL,
                compared=[first, second]))
    return (out[pid] for pid in sorted(out))
