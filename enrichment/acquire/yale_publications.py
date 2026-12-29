"""Reproduce checked references to Yale collations, hand copies and Morgan records."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, read, write

NABU = 'https://sepoa.fr/wp/wp-content/uploads/2023/04/NABU-2011-3.pdf'
YOS = ('https://upload.wikimedia.org/wikipedia/commons/a/a3/'
       'Selected_temple_documents_of_the_Ur_dynasty_%28IA_selectedtempledo00keis%29.pdf')
JOHNS = ('https://upload.wikimedia.org/wikipedia/commons/3/30/'
         'Cuneiform_inscriptions_-_Chaldean%2C_Babylonian_and_Assyrian_collections_'
         'contained_in_the_library_of_J._Pierpont_Morgan_%28IA_cuneiforminscrip00morg%29.pdf')
RT22 = 'https://archive.org/download/recueildetravaux22masp/recueildetravaux22masp_bw.pdf'
# Manually checked against the printed headings, not assigned by numerical
# sequence. No entry for 531. No line counts in the entry for 544.
# McNeil -> (MLC, three measurements in mm, obv., rev., left edge, reading loci)
COLLATIONS = {
    528: (676, (46, 36, 18), 12, 3, None, 'r.3'),
    529: (677, (43, 31, 18), 8, 10, None, 'o.3,8 r.5–9'),
    530: (1020, (47, 29, 17), 10, 11, None, 'o.1,7,10 r.1,9'),
    532: (1061, (50, 28, 18), 11, 11, 1, 'o.6 r.7'),
    533: (1054, (49, 27, 16), 9, 10, 1, 'o.3,5'),
    534: (1050, (40, 27, 15), 11, 12, 1, 'o.6 r.4,11,12'),
    535: (1062, (28, 20, 13), 6, 11, None, 'r.5'),
    536: (1071, (34, 25, 15), 7, 8, 1, 'o.3,6,7 r.6 left edge'),
    537: (1077, (37, 30, 15), 6, 1, None, 'o.4,5 r.1'),
    538: (1078, (32, 24, 14), 7, 8, None, 'r.2'),
    539: (1130, (44, 27, 18), 10, 9, 1, 'left edge'),
    540: (1132, (39, 30, 17), 6, 6, None, None),
    541: (1133, (38, 29, 16), 7, 7, None, 'o.1 r.1,4,6,7'),
    542: (1163, (33, 27, 15), 5, 4, None, 'o.3 r.4'),
    543: (1162, (30, 20, 14), 6, 4, None, 'o.2,3 r.1,2,4'),
    544: (1164, (33, 28, 16), None, None, None, 'r.5'),
    545: (1165, (29, 25, 13), 4, 2, None, 'o.4'),
}
LAYOUT = {
    528: 'Blank line after o.2',
    536: 'Insert a line after McNeil o.5',
    537: 'Blank line after o.5 and space before the year name',
    539: 'Remove McNeil o.5',
    542: 'Blank line after r.3',
    543: 'Blank line after r.2 and month line after r.3',
    545: 'Blank space after r.1',
}
YOS_ITEMS = {
    # Text -> (inventory, catalogue page, plate, scan page, historical date)
    17: (1490, 45, 'V', 71, '52 Dungi'),
    116: (909, 48, 'XXV', 113, 'Undated'),
}
# Morgan catalogue entries verified on pp. 44–45 of the 1920 Yale imprint.
# RT references are Johns's own page locators, not CDLI's start pages.
MORGAN = {
    # M. no. -> (CDLI reference, Johns's RT citation, lines, dimensions, date, subject)
    70: ('062 1', 'RT XIX, 63', 35, '4⅜ × 2 in', None, 'Sale'),
    71: ('062 2', 'RT XIX, 63', 20, '2⅞ × 1⅞ in', 'Dungi 37', 'House sale'),
    78: ('152 2', 'RT XXII, 153', 9, '1⅞ × 1¼ in', 'Bur-Sin 6', 'Susa–Telloh shipping'),
    103: ('153 3', 'RT XXII, 153', 9, '1⅝ × 1⅜ in', 'Gan-mash', 'Rations for an official of Susa'),
    107: ('151 1', 'RT XXII, 151', 13, '2 × 1⅝ in', 'Bur-Sin 2', 'Hire of 123 workers'),
}


def notizia(row, number):
    mlc, dimensions, obverse, reverse, left, loci = COLLATIONS[number]
    page = 51 if number <= 529 else 52 if number <= 538 else 53
    printed = 'pp. 51–52' if number == 529 else f'p. {page}'
    url = f'{NABU}#page={page - 48}'
    physical = dict(museum_no=f'MLC {mlc}', dimensions=' × '.join(map(str, dimensions)) + ' mm')
    details = compact(dict(
        messenger_text=number, line_counts=compact(dict(obverse=obverse, reverse=reverse, left_edge=left)),
        reading_loci=loci, layout_note=LAYOUT.get(number),
    ))
    issues = []
    cdli = row['object']['museum_no']
    if number in (532, 534, 542, 543):
        observed = {532: 1050, 534: 1061, 542: 1162, 543: 1163}
        if cdli != f'MLC {observed[number]:05d}':
            raise ValueError(f'Check updated CDLI mark for Yale Messenger {number}')
    if number in (532, 534):
        alt = {532: 'MLC 01061 = BC 001066', 534: 'MLC 01050 = BC 001055'}[number]
        physical['museum_no_status'] = 'candidate'
        issues.append(dict(
            kind='source_inventory_conflict', value=alt,
            detail=(f'Notizia p. 52 and ePSD2 give MLC {mlc}. CDLI gives {cdli}. '
                    'The Yale image scale and numeral patterns support the CDLI mark. '
                    'The collated dimensions belong to the cited text.'),
        ))
    elif number in (542, 543):
        details['correction_url'] = NABU + '#page=3'
        issues.append(dict(
            kind='cdli_inventory_conflict', value=cdli,
            detail=(f'Notizia p. 51 reports interchanged numbered lids and assigns Yale Messenger '
                    f'{number} to MLC {mlc}. See also p. 53 and the Yale photograph.'),
        ))
    elif cdli != f'MLC {mlc:05d}':
        raise ValueError(f'Check McNeil {number}, {cdli}')
    if number == 544:
        details['prior_edition'] = 'Delaporte, ZA 18 (1904/1905), p. 253 no. 8'
    pub = dict(
        key='bdtns:B006256', designation='N.A.B.U. 2011/50', authors='Palmiro Notizia',
        title=('Collations to R. C. McNeil, The “Messenger Texts” of the Third Ur Dynasty, '
               'University of Pennsylvania, Ph.D. Dissertation, 1970'),
        year='2011', type='collation', reference=f'{printed}, Yale Messenger {number}', url=url,
    )
    return compact(dict(
        source_id=row['source_id'], source='yale_messenger', url=url, status='confirmed',
        basis='Exact McNeil 1970 text number in CDLI and the published collation',
        object=physical, details=details, issues=issues, publications=[pub],
    ))


def keiser(row, number):
    ybc, page, plate, scan, old_date = YOS_ITEMS[number]
    if row['object']['museum_no'] != f'YBC {ybc:05d}':
        raise ValueError(f'Check YOS 4 no. {number}')
    url = f'{YOS}#page={page + 6}'
    drawing = f'{YOS}#page={scan}'
    pub = dict(
        key='cdli:49050', designation='YOS 4', authors='Clarence Elwood Keiser',
        title='Selected Temple Documents of the Ur Dynasty', year='1919', type='edition',
        url=url, reference=f'Catalogue p. {page}, pl. {plate}, no. {number}',
    )
    return dict(
        source_id=row['source_id'], source='yale_yos', url=url, status='confirmed',
        basis='Catalogue inventory and text number agree with CDLI, hand copy checked on the plate',
        object=dict(museum_no=f'YBC {ybc}'), publications=[pub],
        details=dict(catalogue_date_as_printed=old_date, plate=plate, text_number=number),
        resources=[dict(kind='hand_copy', url=drawing, face='obverse and reverse',
                        locator=f'Plate {plate}, no. {number}', credit='C. E. Keiser, Yale University Press',
                        rights='1919 edition, public domain in the United States')],
    )


def johns(row, number):
    _, rt, lines, dimensions, old_date, subject = MORGAN[number]
    page = 44 if number in (70, 71, 78) else 45
    url = f'{JOHNS}#page={page + 10}'
    pub = dict(
        key='yale:johns-1920', designation='Cuneiform Inscriptions', authors='C. H. W. Johns',
        title=('Cuneiform Inscriptions. Chaldean, Babylonian and Assyrian Collections '
               'Contained in the Library of J. Pierpont Morgan'),
        year='1920', type='catalogue', url=url, reference=f'p. {page}, M. {number}',
    )
    obj = dict(museum_no=f'M. {number}', dimensions=dimensions,
               collection='Library of J. Pierpont Morgan (historical)')
    details = compact(dict(
        catalogue_date_as_printed=old_date, catalogue_lines=lines, subject=subject,
        cited_publication=rt, title_page_url=JOHNS + '#page=11',
    ))
    issues = []
    if number in (70, 71):
        obj['provenience'] = 'Jokha'
        details.update(discussion_url=JOHNS + '#page=35', reported_find_date='April 1894',
                       reported_finder='V. Scheil', place_as_discussed='Jocha')
        issues.append(dict(
            kind='provenience_difference',
            detail=('Johns p. 25 reports a find at Jocha in April 1894. His register gives '
                    'Jokha on p. 44. CDLI lists Girsu (mod. Tello).'),
        ))
    if number in (78, 103):
        details['discussion_url'] = JOHNS + '#page=37'
    if number == 78:
        issues.append(dict(
            kind='publication_difference',
            detail=('Johns p. 27 mentions six ships with corn. The p. 44 entry describes one with '
                    'sesame. Scheil RT 22 pp. 152–153 describes six boats and sesame.'),
        ))
    return compact(dict(
        source_id=row['source_id'], source='yale_morgan', url=url, status='confirmed',
        basis='Morgan number in ePSD2 and the Johns register, checked against the RT item in CDLI',
        object=obj, publications=[pub], details=details, issues=issues,
    ))


def scheil(row, number):
    start, locator, subject = {
        1: (151, 'pp. 151–152', 'Louage d’ouvriers'),
        2: (152, 'pp. 152–153', 'Louage de barques entre Sirpurla et Suse'),
        3: (153, 'p. 153', 'Official of Susa'),
        4: (153, 'pp. 153–154', 'Acte de mariage'),
    }[number]
    url = f'{RT22}#page={start + 26}'
    pub = dict(
        key='cdli:35565', designation='RT 22', authors='V. Scheil',
        title='Notes d’épigraphie et d’archéologie assyriennes', year='1900', type='edition',
        url=url, reference=f'LI, no. {number}, {locator}',
    )
    obj = {}
    details = dict(section='LI. Tablettes babyloniennes diverses', number=number, subject=subject)
    if number == 1:
        obj.update(provenience='Bibliothèque de Telloh', collection='V. Scheil (reported in 1900)')
    if number in (2, 3):
        details.update(provenience_note='Scheil reports the same origin as the preceding item.',
                       first_item_url=RT22 + '#page=177')
    if number == 4:
        details['continuation_url'] = RT22 + '#page=180'
    # No. 2 starts on p. 152 but the copy is on p. 153, as cited by Johns.
    # No. 3 is printed in cuneiform type. No. 4 begins a different entry
    # and Scheil gives no Morgan attribution for it.
    body = 151 if number == 1 else 153
    kinds = {1: ['hand_copy', 'transliteration', 'translation'],
             2: ['hand_copy', 'transliteration', 'translation'],
             3: ['typeset_cuneiform'], 4: ['transliteration', 'translation']}[number]
    pages = 'pp. 153–154' if number == 4 else f'p. {body}'
    resources = [
        compact(dict(kind=kind, url=f'{RT22}#page={body + 26}',
                     locator=f'RT 22, {pages}, LI no. {number}',
                     language='French' if kind == 'translation' else None,
                     credit='V. Scheil', rights='1900 edition, public domain in the United States'))
        for kind in kinds
    ]
    return compact(dict(
        source_id=row['source_id'], source='yale_scheil', url=url, status='confirmed',
        basis='CDLI publication, page and item checked in the printed RT 22 section LI',
        object=obj, publications=[pub], details=details, resources=resources,
    ))


def extract(cdli, oracc):
    refs = {('cdli:1660071', str(n)): notizia for n in COLLATIONS}
    refs.update({('cdli:49050', str(n)): keiser for n in YOS_ITEMS})
    refs.update({('cdli:35565', s): scheil for s in ('151 1', '152 2', '153 3', '153 4')})
    marks = {f'M(organ) {n:03}': n for n in MORGAN}
    morgan = {r['source_id']: marks[name] for r in read(oracc)
              if (name := r.get('object', {}).get('museum_no')) in marks}
    if sorted(morgan.values()) != sorted(MORGAN):
        raise ValueError('Check Morgan concordance in ePSD2')
    seen = set()
    for row in read(cdli):
        if row['source_id'] in morgan:
            number = morgan.pop(row['source_id'])
            key = 'cdli:35561' if number in (70, 71) else 'cdli:35565'
            if not any((p.get('key'), p.get('reference')) == (key, MORGAN[number][0])
                       for p in row.get('publications', [])):
                raise ValueError(f'Check RT reference for M. {number}')
            yield johns(row, number)
        for item in row.get('publications', []):
            key = item.get('key'), item.get('reference')
            if key in refs:
                if key in seen:
                    raise ValueError(f'Non-unique Yale text: {key}')
                seen.add(key)
                yield refs[key](row, int(key[1].split()[-1]))
    if set(refs) != seen:
        raise ValueError(f'Missing Yale references: {set(refs) - seen}')
    if morgan:
        raise ValueError(f'Missing Morgan records: {morgan}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--oracc', type=Path, default=ROOT / 'evidence/oracc.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_publications.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.oracc)), 'Yale publication entries')
