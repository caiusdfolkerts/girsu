"""Jagersma's published join and Ur III references, Bibliotheca Orientalis 64."""
from __future__ import annotations

from .relations_legal import witness
from .relations_notizia import RIGHTS, publication
from ..common import compact

SOURCE = 'relations_jagersma'
KEY = 'bdtns:B005892'
URL = 'https://www.academia.edu/7754751/The_calendar_of_the_funerary_cult_in_ancient_Lagash'
WORK = dict(key=KEY, authors='Bram Jagersma', year='2007',
            title='The Calendar of the Funerary Cult in Ancient Lagash',
            designation='Bibliotheca Orientalis 64, nos. 3–4', columns='289–307',
            url=URL, doi='10.2143/BIOR.64.3.2023945')

# Printed short name, column locator, CDLI publication and literal item number.
# The first item is a reading of BM 18352. A different record, TLB 3:54,
# reports one of its expenditures. The same distinction applies to MTBM 325.
ENTRIES = {
    'P102380': ('BM 18352', 'cols. 291–294, 296 n. 22', 9928, 'p. 325 1'),
    'P102541': ('BM 20004', 'col. 301 n. 42', 10070, 'p. 242 91'),
    'P107204': ('M. Sigrist MTBM 325', 'col. 296 and n. 22', 14388, '325'),
    'P108475': ('CT 3 pl. 48 BM 21340', 'col. 297 n. 25', 15906, 'pl. 48-50, BM 021340'),
    'P110600': ('RTC 401', 'col. 296, i 14–ii 9', 1648732, '401'),
    'P114704': ('MVN 6:255', 'col. 297 n. 25', 21834, '255'),
    'P116409': ('MVN 12:147', 'col. 290, line 2', 23579, '147'),
    'P116567': ('MVN 12:305', 'col. 297 n. 25', 23579, '305'),
    'P117152': ('MVN 13:380 + AAICAB I/2 pl. 161 Ashm. 1974-580',
                'cols. 297–298, 301–302', 53643, '297'),
    'P119710': ('MVN 17:105', 'cols. 294–295 and n. 18, 301', 26934, '105'),
    'P129776': ('SNAT 2', 'col. 299 n. 27, seal', 36935, '2'),
    'P134195': ('TLB 3:54', 'col. 292 n. 9, obv. 1–3', 110387, '54'),
    'P202698': ('BM 18292', 'cols. 299–300, 302', 53643, '299'),
    'P202733': ('MVN 22:81', 'cols. 294 n. 17, 297 and n. 24', 28140, '81'),
    'P204206': ('BM 18686', 'col. 294 and n. 17', 53643, '294'),
    'P204405': ('BM 23006', 'cols. 294 n. 17, 295, 298', 53643, '298'),
    'P206300': ('BM 20005', 'cols. 300–301, 302 and n. 44', 54456, '13'),
}

# Report where the author actually prints readings with English translations.
# Column numbers here refer to the journal. Roman numerals refer to tablet
# columns in the cited editions. Excerpt, gap or omission limits are explicit.
READINGS = {
    'P102380': ('cols. 291–293', 'excerpts including i 13–ii 17, iii 7, iii 11 and iv 1–3'),
    'P107204': ('col. 296', '1–8'),
    'P110600': ('col. 296', 'excerpt i 14–ii 9'),
    'P117152': ('cols. 298, 301–302',
                'excerpts from AAICAB obv. iii 3′–15′, i 9′–13′ and v 9–13, '
                'MVN ii 12–16 and viii 72–77'),
    'P119710': ('cols. 294–295', 'collation, obv. 1–9, rev. 1–8, 10–12 and left edge 13'),
    'P202698': ('cols. 299–300', '13–38 and left edge, lines 1–12 omitted due to damage (n. 28)'),
    'P202733': ('col. 297', 'excerpt, obv. 1–7, rev. 1–4 and 7–9'),
    'P204206': ('col. 294', '1–9'),
    'P204405': ('col. 298', '1–8'),
    'P206300': ('cols. 300–301', '9–46, lines 1–8 omitted due to damage (n. 38)'),
}

# Literal accession and measurement sequence, as published. No axis assumed.
MEASUREMENTS = {
    'P202698': ('94-12-22,9', '105×46×26 mm', '1894-12-22, 0009'),
    'P204206': ('95-3-29,344', '30×28×16 mm', '1895-03-29, 0344'),
    'P204405': ('97-5-12,42', '33×30×18 mm', '1897-05-12, 0042'),
    'P206300': ('95-10-17,45', '108×50×29 mm', '1895-10-17, 0045a ?'),
}
DATES = {
    'P107204': 'Amar-Suena 1, IX', 'P110600': 'Ibbi-Suen 2',
    'P116409': 'Shulgi 46', 'P119710': 'Amar-Suena 1, X–XII',
    'P129776': 'Shulgi 31', 'P202698': 'Shulgi 34, VII to Shulgi 35, XII',
    'P202733': 'Shulgi 37, VI', 'P204206': 'Amar-Suena 1, IX',
    'P204405': 'Amar-Suena 2, VI', 'P206300': 'Shulgi 36 (?), I–XII with one intercalary month',
}
PARTS = (
    ('top', 'MVN 13', '380', '1984', 24089, 'no. 380', 'FLP 1211'),
    ('bottom', 'AAICAB I/2', 'pl. 161, Ashm. 1974-580', '2000', 35043,
     'pl. 161, 1974-580', 'Ashm 1974-0580'),
)
# Textual and administrative relationships, separate from the physical join.
PAIRS = [
    ('P102380', 'P134195', 'same_expenditure', 'col. 292 n. 9',
     'BM 18352 iv 1–3 and TLB 3:54 obv. 1–3'),
    ('P102380', 'P107204', 'parallel_passages', 'col. 296 n. 22',
     'BM 18352 rev. i 20–23, partly damaged, and MTBM 325 lines 1–4'),
    ('P117152', 'P202698', 'parallel_passages', 'col. 302',
     'AAICAB i 9′–13′ and BM 18292 lines 25–26'),
    ('P117152', 'P206300', 'parallel_passages', 'col. 302',
     'AAICAB i 9′–13′ and BM 20005 lines 23–25'),
    ('P202698', 'P206300', 'accounts_of_same_brewer', 'cols. 299–301',
     'Awilum, first and second accounts, with different spans'),
]


def report(book, name, reference, loc, **extra):
    return dict(key='cdli:'+str(book), designation=name, type='reported_reference',
                reference=reference, reported_by=KEY, reported_at=loc, url=URL,
                status='asserted', **extra)


def join(cat, row):
    pid = row['source_id']
    anchor = row['details']['cdli_anchors']
    anchor.append(witness(cat, pid, 'museum_no', 'Ashm 1974-0580 + FLP 1211').cite())
    anchor.append(witness(cat, pid, 'accounting_period',
                          'Šulgi.35.01.00 (us2 year) to Šulgi.35.12.00 (us2 year)').cite())
    row['details'].update(joined_columns=8, monthly_sections=12, join_components=[])
    loc = 'cols. 297, 301'
    for pos, work, ref, year, book, value, inventory in PARTS:
        anchor.append(publication(cat, pid, book, value))
        row['details']['join_components'].append(dict(position=pos, key='cdli:'+str(book),
            designation=work, reference=ref, status='asserted', reported_by=KEY, reported_at=loc))
        row['publications'].append(report(book, work, ref, loc, year_as_cited=year))
        # Jagersma identifies the upper half by publication only. CDLI gives
        # both inventory numbers and both publications on the combined record.
        row['relations'].append(dict(kind='join_component', position=pos, key=KEY,
            target=inventory, target_scheme='inventory', identity_merge=False,
            status='candidate' if pos == 'top' else 'asserted', reference=loc, url=URL,
            published_as=work+' '+ref, evidence='Explicit join in Jagersma',
            inventory_basis='Other member of the CDLI pair' if pos == 'top' else 'Printed inventory'))
    row['issues'].append(dict(kind='published_date_difference', key=KEY,
        detail='The same joined account is assigned to Shulgi 37 in col. 298 and Shulgi 35 '
               'in cols. 301–302. The latter agrees with the CDLI accounting period.',
        references=[dict(reference='col. 298', year='Shulgi 37'),
                    dict(reference='cols. 301–302, MVN 13:380 viii 75–77', year='Shulgi 35')]))


def rows(cat):
    out = {}
    for pid, (label, loc, book, value) in sorted(ENTRIES.items()):
        anchors = [publication(cat, pid, book, value)]
        if label.startswith('BM '):
            number = 'BM '+label[3:].zfill(6)
            anchors.append(witness(cat, pid, 'museum_no', number).cite())
        kind = 'join' if pid == 'P117152' else 'reading' if pid in READINGS else 'discussion'
        row = out[pid] = dict(source=SOURCE, source_id=pid, url=URL, status='asserted',
            basis='Specific published work and item or matching British Museum inventory',
            publications=[dict(**WORK, type=kind, reference=loc+', '+label, status='asserted')],
            details=compact(dict(snapshot='update' if pid in cat.current else 'base',
                         cdli_anchors=anchors, cited_as=label, date_as_printed=DATES.get(pid))),
            relations=[], issues=[])
        if pid in READINGS:
            ref, span = READINGS[pid]
            row['resources'] = [dict(kind=kind, reference=ref+', '+label, key=KEY, url=URL,
                status='asserted', credit=WORK['authors'], rights=RIGHTS, coverage=span,
                language='English' if kind == 'translation' else 'Sumerian')
                for kind in ('transliteration', 'translation')]
        if pid in MEASUREMENTS:
            accession, dims, current = MEASUREMENTS[pid]
            anchors.append(witness(cat, pid, 'accession_no', current).cite())
            row['object'] = dict(museum_no=label, accession_no=accession, dimensions=dims)
            row['details'].update(lineated=True, sealed=False)
        if pid in ('P202733', 'P204206', 'P204405'):
            row['details']['collation'] = dict(credit='Mark Geller', reference='col. 294 n. 17')
        if pid == 'P117152':
            join(cat, row)
        elif pid == 'P102380':
            row['publications'].append(report(book, 'ASJ 9', 'pp. 325–326, Text 1',
                                               'col. 291 n. 6 and col. 296 n. 22'))
        elif pid == 'P102541':
            row['publications'].append(report(book, 'ASJ 14', 'p. 242, Text 91', loc))
        elif pid == 'P116409':
            row['resources'] = [dict(kind='transliteration', key=KEY, status='asserted',
                reference=loc+', '+label, url=URL, credit=WORK['authors'], rights=RIGHTS,
                coverage='excerpt, line 2', language='Sumerian')]
        elif pid == 'P119710':
            row['issues'].append(dict(kind='line_numbering', reference='col. 295 n. 18',
                detail='The collation rejects the earlier rev. 9. Rev. 10 follows rev. 8.'))
        elif pid == 'P202733':
            row['issues'].append(dict(kind='proposed_emendation', reference='col. 297 n. 24',
                detail='The author proposes a scribal error at obv. 4 and rev. 3 despite '
                       'confirmation of the written form by collation.'))
        elif pid == 'P204405':
            anchors.append(witness(cat, pid, 'thickness', '19.0').cite())
            row['issues'].append(dict(kind='dimension_difference', reference='col. 298',
                detail='The third printed measurement is 18 mm. CDLI gives 19 mm thickness.'))
        elif pid == 'P206300':
            row['publications'].append(report(book, 'Nisaba 7', '13', 'col. 300 n. 37'))
            for name, val in [('height', '50.0'), ('width', '109.0'), ('thickness', '30.0')]:
                anchors.append(witness(cat, pid, name, val).cite())
            row['issues'].extend([
                dict(kind='dimension_difference', reference='col. 300',
                     detail='Jagersma gives 108×50×29 mm. CDLI gives 50×109×30 in height, width, thickness order.'),
                dict(kind='accession_difference', reference='col. 300',
                     detail='Jagersma gives 95-10-17,45. CDLI qualifies the number with a possible a suffix.'),
                dict(kind='variant_readings', reference='col. 300 n. 37', other_key='cdli:54456',
                     lines_in_jagersma=[18, 26, 29, 35, 37, 39, 44],
                     detail='Jagersma identifies differences from Nisaba 7 no. 13. He retains his readings.'),
                dict(kind='uncertain_date', reference='col. 301 n. 42',
                     detail='The year name is damaged. Jagersma proposes Shulgi 36 tentatively.')])
    for a, b, kind, loc, evidence in PAIRS:
        for src, dst in ((a, b), (b, a)):
            out[src]['relations'].append(dict(kind=kind, target=dst, status='asserted', key=KEY,
                identity_merge=False, target_scheme='cdli', reference=loc, url=URL, evidence=evidence))
    for row in out.values():
        yield compact(row)
