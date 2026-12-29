"""Publisher-checked page functions for the Manitoba and McGill articles."""
from __future__ import annotations

from .relations_legal import witness
from .relations_notizia import publication
from ..common import compact

SOURCE = 'relations_arrim'
BASE = 'https://oracc.museum.upenn.edu/arrim/'
RIGHTS = 'CC BY-SA 3.0, OIMEA digital archive of ARRIM'
LICENCE = 'https://creativecommons.org/licenses/by-sa/3.0/'
WORKS = {
    4: dict(key='bdtns:B000650', designation='ARRIM 4', authors='Celeste A. Peters',
            title='Cuneiform Tablets in the Collection of the Manitoba Museum of Man and Nature',
            year='1986', pages='1–26', url=BASE+'ARRIM41986/index.html'),
    7: dict(key='bdtns:B001013', designation='ARRIM 7',
            authors='Grant Frame, Douglas R. Frayne, Gilbert McEwan',
            title='Cuneiform Texts in the Collections of McGill University, Montreal',
            year='1989', pages='1–52', url=BASE+'ARRIM71989/index.html'),
}
# The reference is the exact CDLI string. In each case its first number
# locates the image rather than the beginning of the text edition.
RECORDS = {
    'P101768': (4, 7, '18 07', 'MMMN H3.5-50', '3.9 × 3.0 × 2.1 cm', 3, 18, '028739'),
    'P101773': (4, 12, '19 12', 'MMMN H3.5-33', '8.3 × 4.9 × 2.2 cm', 4, 19, '028744'),
    'P101826': (7, 6, '06 06', 'ML —', '4.3 × 4.2 cm', 7, 6, '031481'),
    'P101830': (7, 10, '12 10', 'ML 1.16', '14.7 × 12 cm', 13, 12, '031485'),
}


def page(vol, n):
    return BASE+f'downloads/arrim{vol}/arrim{vol}-2.pdf#page={n}'


def resource(row, kind, start, ref, **extra):
    v, n = row['details']['volume'], row['details']['number']
    work = WORKS[v]
    return dict(kind=kind, key=work['key'], url=page(v, start), status='asserted',
                reference=f'no. {n}, '+ref, credit=work['authors']+' · OIMEA / ORACC',
                rights=RIGHTS, license_url=LICENCE, **extra)


def mcgill(row, cat):
    pid = row['source_id']
    d = row['details']
    n = d['number']
    row['object'].update(collection='McLennan Library, McGill University, Montreal', material='clay')
    d.update(entry_author='Douglas R. Frayne', entry_credit_page=3, catalogue_page=2,
             concordance_page=52, catalogue_genre='economic')
    row['publications'].append(dict(**WORKS[7], type='catalogue', status='asserted',
        reference=f'pp. 2 and 52, no. {n}. See pp. 1 and 3 on origins and numbering.'))
    row['issues'].append(dict(kind='publication_page_range_difference',
        detail='The published digital article ends on p. 52. CDLI 9171 and BDTNS B001013 '
               'give pp. 1–54.', url=page(7, 52)))
    if n == 6:
        row['object'].update(object_type='tablet and envelope', provenience='Lagaš')
        d.update(inventory_status='number unknown', seal_impression='repeated',
                 catalogue_origin_basis='month name in line 5, p. 9, region of Lagaš',
                 date_as_printed='Šulgi 34', final_day=12,
                 seal_legend=dict(lines=3, owner_as_translated='UnabŠE', occupation='scribe',
                                  patronymic='damaged'))
        row['issues'].append(dict(kind='inventory_absent',
            detail='The catalogue uses ML with a dash for several objects. No. 6 is '
                   'identified through its article number and image page.'))
        for face in ('obverse', 'reverse', 'seal impression'):
            row['resources'].append(resource(row, 'photo', 6, 'p. 6', face=face))
        for kind in ('transliteration', 'translation'):
            row['resources'].append(resource(row, kind, 9, 'p. 9',
                coverage='obv. 1–6, rev. 7–9 and seal 1–3',
                language='English' if kind == 'translation' else 'Sumerian'))
    else:
        row['object'].update(object_type='tablet', preservation='broken, partly salt-encrusted')
        d.update(study_number='ML 1.16', study_number_year=1983,
                 date_as_printed='Amar-Suena 5', years_in_text=['Amar-Suena 4', 'Amar-Suena 5'],
                 published_origin=dict(value='Guʾaba', reference='pp. 2, 17, commentary to viii 7',
                   basis='inferred from a place name', status='asserted', url=page(7, 17)))
        for name, value in (('is_provenience_uncertain', True), ('provenience.provenience', 'Girsu (mod. Tello)')):
            d['cdli_anchors'].append(witness(cat, pid, name, value).cite())
        row['issues'].extend([
            dict(kind='study_number', url=page(7, 3),
                 detail='ML 1.16 is a study number assigned for the Toronto project. '
                        'The introduction distinguishes it from a museum inventory.'),
            dict(kind='provenience_difference', url=page(7, 17),
                 detail='The article assigns the text to Guʾaba. CDLI marks Girsu as uncertain. '
                        'The commentary on line viii 7 is an interpretation, with no excavation claim.')])
        for face in ('obverse', 'reverse'):
            row['resources'].append(resource(row, 'photo', 12, 'p. 12', face=face))
        row['resources'].extend([
            resource(row, 'transliteration', 13, 'pp. 13–14', language='Sumerian',
                     coverage='i–viii, with i–ii unreadable and further losses in iii–iv'),
            resource(row, 'translation', 15, 'pp. 15, 17', language='English',
                     coverage='preserved entries, resumes on p. 17 after the unrelated plate',
                     continuation_url=page(7, 17))])


def manitoba(row, cat):
    pid = row['source_id']
    d = row['details']
    n, heading, plate = d['number'], d['heading_page'], d['image_page']
    row['object'].update(collection='Manitoba Museum of Man and Nature, Winnipeg',
                         museum_no='H3.5-50' if n == 7 else 'H3.5-33')
    d['collection_history'] = dict(scope='group of clay tablets', reference='p. 1', url=page(4, 1),
        acquisition='donations before 1940', source_collections=['James McDiarmid', 'Gordon H. Hoover',
        'Homer E. Bissel'], individual_donor='unspecified')
    if n == 7:
        d.update(date_as_printed='Šulgi 44', city_mentioned=dict(value='Girsu', line=4))
        d['cdli_anchors'].append(witness(cat, pid, 'dates_referenced', 'Šulgi.46.00.00').cite())
        row['issues'].append(dict(kind='published_date_difference', url=page(4, 3),
            detail='Peters gives Šulgi 44 in the note to line 6. CDLI gives Šulgi 46.'))
    row['resources'].append(resource(row, 'hand_copy', plate, f'p. {plate}', face='obverse and reverse'))
    for kind in ('transliteration', 'translation'):
        row['resources'].append(resource(row, kind, heading, f'p. {heading}',
            language='English' if kind == 'translation' else 'Sumerian',
            coverage='lines 1–6' if n == 7 else 'lines 1–27'))


def rows(cat):
    for pid, (v, n, exact, inventory, dimensions, heading, plate, number) in sorted(RECORDS.items()):
        if cat.bdtns.get(pid) != {number} or exact != f'{plate:02} {n:02}':
            raise ValueError(f'Check ARRIM source links at {pid}')
        anchors = [publication(cat, pid, 9122 if v == 4 else 9171, exact),
                   witness(cat, pid, 'museum_no', inventory).cite()]
        ref = f'no. {n}, heading p. {heading}, '+('hand copy' if v == 4 else 'photographs')+f' p. {plate}'
        row = dict(source=SOURCE, source_id=pid, url=page(v, heading), status='confirmed',
            basis='Exact article identifier, numbered item, image page and BDTNS cross-reference',
            details=dict(snapshot='update' if pid in cat.current else 'base', volume=v,
                         number=n, heading_page=heading, image_page=plate, cdli_anchors=anchors,
                         cdli_bdtns=number, checked='2026-12-27'),
            object=dict(dimensions=dimensions), resources=[], issues=[],
            publications=[dict(**WORKS[v], reference=ref, status='asserted', type='edition')])
        (manitoba if v == 4 else mcgill)(row, cat)
        yield compact(row)
