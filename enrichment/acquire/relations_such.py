"""Such-Gutiérrez 2024, table I.B and selected accompanying references."""
from __future__ import annotations

from .cdli import artifact
from .relations_legal import table, witness
from .relations_notizia import publication
from ..common import compact

KEY = 'bdtns:B007500'
AUTHOR = 'Marcos Such-Gutiérrez'
PDF = 'https://www.ub.edu/ipoa/wp-content/uploads/2024/06/20241AuOrSuch.pdf'
TITLE = 'The Sumerian term in-bu₁₄-bu₁₄/in-buₓ-buₓ'
TABLE = 'Table I.B, no. '
ISSUES = {
    'P119681': 'The article gives Š 44 in note 21 and Š 48 in table I.B no. 5.',
    'P110762': 'The article gives a tentative ŠS 8 in note 21 and ŠS 9 in table I.B no. 14.',
    'P128460': 'The article gives a damaged ŠS 8 in note 21 and table I.B no. 13. '
               'The CDLI date field gives Šū-Suen.06.00.00.',
    'P135694': 'Table I.B no. 2 gives a tentative Š 28. The historical AST BDTNS edition '
               'gives SH29 and the AST CDLI edition gives AS.09.',
}


def url(printed):
    return PDF+'#page='+str(printed-76)


def reported(key, label, reference, page, note, **other):
    return dict(type='reported_reference', key=key, designation=label, reference=reference,
                reported_by=KEY, reported_at=f'p. {page} n. {note}', status='asserted',
                url=url(page), **other)


def supplement(cat, record, no):
    pid = record['source_id']
    if pid in ISSUES:
        record['issues'].append(dict(kind='such_date_difference', detail=ISSUES[pid]))
    if no in (13, 14):
        page, number, note = (194, 734, 51) if no == 13 else (144, 892, 52)
        field = witness(cat, pid, 'museum_no', f'Ist L {number:05}')
        record['publications'].append(reported('bdtns:B000976', 'TCTI 1', f'p. {page}, L. {number}',
            86, note, year='1989', role='collation'))
        record['details']['collation_inventory'] = field.cite()
        record['details']['historical_joint_reference'] = 'See relations_ast_bdtns, TCTI 1 00734 = 00892.'
    if no == 3:
        if cat.types[pid] != 'tablet & envelope':
            raise ValueError(f'Check OMRO 66 no. 7 {pid}')
        record['details']['components'] = [
            dict(component='tablet', date='Š 42 / xi² -', reference='p. 84, table I.B no. 3',
                 cited_as='OMRO 68 p. 9 Tf. 2, 1 A 99/3.31 Nr. 7'),
            dict(component='envelope', date='Š 44 / -', reference='p. 84 nn. 48–49',
                 cited_as='OMRO 66 p. 64 Tf. 6 3 A 99/3.31 (Nr. 7)')]
        record['publications'].append(reported('bdtns:B001101', 'OMRO 66',
            'p. 64, Tf. 6 3, A 99/3.31 (Nr. 7), lines 2–4', 84, 49, component='envelope'))
    if no == 34:
        record['details']['component_only'] = 'Bod. A 22 a within Bod A 22a+b'
        witness(cat, pid, 'designation', 'AAICAB 1/3, pl. 183, Bod A 22a+b')
    if no == 28:
        record['publications'].append(reported('bdtns:B006503', 'CDLN 2014:12',
            '2014:12', 88, 53, authors='Lance Allred', title='Girsu Labor Assignments Revisited',
            year='2014'))
    if no == 5:
        witness(cat, pid, 'museum_no', 'BM 012295')
        if cat.bdtns.get(pid) != {'035309'}:
            raise ValueError(f'Check BDTNS number for {pid}')
        record['publications'].append(reported('bdtns:B001026', 'CM 26',
            'pp. 72–76, MVN 17.61 (BM 12295)', 84, 50, year='2004'))
    if no in (5, 40):
        at = 'p. 84 n. 50' if no == 5 else 'p. 90 n. 54'
        if no == 40 and pid != 'P110142':
            raise ValueError('Check HLC 268 photograph reference')
        target = ('https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=035309'
                  if no == 5 else artifact(pid))
        record['resources'].append(dict(kind='photo', url=target, status='asserted',
            reference='BDTNS 035309' if no == 5 else 'CDLI P110142',
            reported_by=KEY, reported_at=at, verification='reported',
            rights='Consult the holding institution and the source catalogue'))


def rows(cat):
    out, numbers = {}, set()
    for i, row in table('such'):
        pid, pg, ref = row['cdli_id'], int(row['page']), row['reference']
        label = row['cited_as']
        number = int(ref.removeprefix(TABLE)) if ref.startswith(TABLE) else None
        if number is not None:
            if number in numbers:
                raise ValueError(f'Repeated table entry {number}')
            numbers.add(number)
        if not pid:
            # ITT 5 6905 is not assigned to a P number in this corpus.
            if number != 36:
                raise ValueError(f'Unexpected missing assignment at line {i}')
            continue
        kind, val = row['anchor'], row['value']
        if kind == 'cdli_id':
            if pid not in cat.by_id or pid != val or 'CDLI '+pid not in label:
                raise ValueError(f'Check printed P number at line {i}')
            anchor = dict(printed_p_id=pid)
        elif kind.isdecimal():
            anchor = publication(cat, pid, int(kind), val)
        else:
            anchor = witness(cat, pid, kind, val).cite()
        at = f'p. {pg}, {ref}'
        record = out.setdefault(pid, dict(source='relations_such', source_id=pid, url=url(pg),
            status='asserted', basis='Printed tablet number and corresponding CDLI locator',
            details=dict(accessed='2026-12-26', citations=[]), publications=[], resources=[], issues=[]))
        record['details']['citations'].append(compact(dict(index_line=i, anchor=anchor,
            cited_as=label, reference=at, date=row['date'], component='a' if number == 34 else None)))
        record['publications'].append(dict(key=KEY, authors=AUTHOR, title=TITLE, year='2024',
            designation='Aula Orientalis 42/1', pages='77–98', reference=at, cited_as=label,
            url=url(pg), status='asserted', type='study'))
        if number is not None:
            record['url'] = url(pg)
            record['resources'].append(dict(kind='transliteration_excerpt', url=url(pg),
                credit=AUTHOR, rights='Consult the journal and the author', key=KEY,
                reference=at, cited_as=label, coverage='table_extract', status='asserted'))
            supplement(cat, record, number)
    if numbers != set(range(2, 45)):
        raise ValueError('Missing or unexpected row in table I.B')
    for pid in sorted(out):
        yield compact(out[pid])
