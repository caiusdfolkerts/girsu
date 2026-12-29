"""Lance Allred on Girsu labor assignments, 2006, 2008 and 2014.

The two author files use their own pagination. Distinguish the 38-item
opening list in the 2008 paper from the six numbered editions below it.
"""
from __future__ import annotations

import gzip
from hashlib import sha256
import re

from .relations_casts import Article
from .relations_expenses import locators
from .relations_legal import table, witness
from .relations_notizia import RIGHTS, anchor, publication
from ..common import compact

SOURCE = 'relations_allred'
AUTHOR = 'Lance B. Allred'
DISS = dict(key='bdtns:B000950', authors=AUTHOR, year='2006', designation='Cooks and Kitchens',
    title='Cooks and Kitchens: Centralized Food Production in Late Third Millennium Mesopotamia',
    url='https://www.academia.edu/5400006/Cooks_and_Kitchens')
LABOR = dict(key='bdtns:B005762', authors=AUTHOR, year='2008', designation='Studies Sigrist',
    title='Labor Assignments from the City of Girsu', pages='11–19',
    url='https://www.academia.edu/5400224/Labor_Assignments_from_the_City_of_Girsu')
REVISITED = dict(key='bdtns:B006503', authors=AUTHOR, year='2014', designation='CDLN 2014:12',
    title='Girsu Labor Assignments Revisited', url='https://cdli.earth/articles/cdln/2014-12')
SHA = 'ec4efc0374beaf6919021f08c6679a9d6553ee713bafa4b60f01ac054cff7fb5'
NOTICE = '© Cuneiform Digital Library Initiative, CC BY 4.0 for the article'
COPY = 'https://cdli.earth/dl/lineart/P381724_l.jpg'
# Number in the six-text edition, author-file pages, last line label.
EDITIONS = {
    'P102668': (1, '5', 32), 'P102669': (2, '6–7', 32), 'P102666': (3, '7–8', 39),
    'P381724': (4, '9–10', 52), 'P102667': (5, '10–11', 41), 'P102670': (6, '12', 20),
}
NOTE_LINKS = {
    'P102672': (5, 'ASJ 18, 224 [HSM 6434]'), 'P116099': (5, 'MVN 11, 85'),
    'P102667': (5, 'Fs. Sigrist 17, no. 5'), 'P102666': (6, 'Fs. Sigrist 16, no. 3'),
}


def verify(cache):
    raw = gzip.decompress((cache/'cdln-2014-12.gz').read_bytes())
    if sha256(raw).hexdigest() != SHA:
        raise ValueError('Check the current article at CDLN 2014:12')
    doc = raw.decode()
    parser = Article()
    parser.feed(doc)
    parser.close()
    if REVISITED['title'] not in doc or '/dl/lineart/P381724_l.jpg' not in doc:
        raise ValueError('Check CDLN 2014:12 title and hand copy link')
    for pid in [*NOTE_LINKS, 'P381724']:
        if '/'+pid not in doc:
            raise ValueError(f'Check CDLN 2014:12 link to {pid}')
    rows = parser.lines
    if (rows[1][0], rows[6][0], rows[28][0]) != ('obverse', 'blank line', 'reverse'):
        raise ValueError('Recheck CDLN 2014:12 table')
    for left, right, count in [(2, 28, 25), (29, 56, 27)]:
        numbers = [int(cells[0].split('.')[0]) for cells in rows[left:right]
                   if cells[0] != 'blank line' and cells[-1]]
        if numbers != list(range(1, count+1)):
            raise ValueError('Recheck CDLN 2014:12 translation labels')


def resource(work, ref, kind='transliteration', **values):
    return dict(kind=kind, key=work['key'], reference=ref, url=work['url'],
                credit=AUTHOR, rights=NOTICE if work == REVISITED else RIGHTS,
                status='asserted', **values)


def earlier(row, r, pid):
    """The suggested year in the thesis is not supplied in the 2008 list."""
    if not r['table_page']:
        return
    page = r['table_page']
    title = f'p. {page}, Table 3.1'
    n = int(r['list_number'])
    ref = title
    if n == 16:
        ref += ', n. 195'
    if n == 34:
        ref += ', n. 196 and Appendix Text 1, pp. 234–235'
    row['publications'].append(dict(**DISS, reference=ref, status='asserted',
                            type='edition' if n == 34 else 'discussion'))
    # Parentheses and question marks signal tentative date components.
    year = {16:'Š46?', 21:'AS1', 35:'(AS1)?'}.get(n, '(AS1)')
    row['details']['table_3_1'] = dict(reference=title, assigned_to_kitchen=int(r['workers']),
                                      year_as_printed=year, source=DISS['key'])
    if n == 6:
        row['issues'].append(dict(kind='inventory_difference',
             detail='Allred 2006 p. 113 gives BM 1775 for CT 7 47. The 2008 list and CDLI give BM 17775.'))
    if n in (4, 34, 35):
        row['issues'].append(dict(kind='qualified_date',
            detail='The 2008 author copy p. 5 explicitly allows a different year for this proposed AS 1 group.'))


def update_2014(row, cat, pid):
    if pid in NOTE_LINKS:
        paragraph, label = NOTE_LINKS[pid]
        loc = f'body paragraph {paragraph}, {label}'
        row['publications'].append(dict(**REVISITED, status='asserted', type='discussion',
                                        reference=loc))
        row['details']['cdln_2014_link'] = '/'+pid
        if pid == 'P102666':
            row['details']['cdln_2014_counts'] = dict(reference=loc, total=141, assigned=116,
                                                       remaining=25)
        return
    if pid != 'P381724':
        return
    for book, value in [(4, '234, 1'), (101056, '105')]:
        row['details']['cdli_anchors'].append(publication(cat, pid, book, value))
    loc = 'Table, obverse 1–25 and reverse 1–27'
    row['publications'].extend([
        dict(**REVISITED, type='corrected_edition', reference=loc, status='asserted'),
        dict(key='cdli:101056', designation='YOS 15', reference='105', type='reported_reference',
             reported_by=REVISITED['key'], reported_at='body paragraph 2', status='asserted',
             url=REVISITED['url']),
    ])
    for kind in ('transliteration', 'translation'):
        if kind == 'translation':
            values = dict(language='English')
        else:
            values = {}
        row['resources'].append(resource(DISS, 'Appendix Text 1, pp. 234–235', kind,
                                          coverage='edition', **values))
        row['resources'].append(resource(REVISITED, loc, kind, coverage='corrected edition', **values))
    row['resources'].append(dict(kind='hand_copy', key=REVISITED['key'], reference=loc,
         status='asserted', url=REVISITED['url'], media_url=COPY,
         credit='YOS 15 no. 105, reproduced by Lance Allred in CDLN 2014:12',
         rights='See article and underlying publication for the rights to the hand copy',
         verification='Article image and link. The image file is not included.'))
    row['details']['edition_history'] = [
        dict(key=DISS['key'], reference='p. 234, Text 1 lines 2 and 5, n. 418',
             line_2_components=[70, -2], line_2_english=69, written_total=197, proposed_total=207),
        dict(key=LABOR['key'], reference='author copy pp. 9–10, Text 4 lines 2 and 5 and notes',
             line_2_components=[70, -2], written_total=197, proposed_total=207),
        dict(key=REVISITED['key'], reference='obverse 2, 5 and reverse 23, body paragraph 4',
             line_2_components=[60, -2], written_total=197, assigned_total=188, proposed_assigned=189),
    ]
    row['details']['custody_report'] = dict(key=REVISITED['key'], reference='body paragraph 2',
        reported_by='Allred, citing YOS 15', former_collection='Robert Garrett, Baltimore',
        whereabouts='reported unknown in 2014')
    row['issues'].extend([
        dict(kind='revised_reading',
             detail='Allred revises the second supervisor’s count from 70 minus 2 to 60 minus 2. '
                    'The English in the 2006 appendix gives 69. The 2014 reading agrees with the total 197.'),
        dict(kind='published_total_check',
             detail='Allred 2014 reports 188 assigned workers at reverse 23 and a sum of 189.'),
    ])


def rows(cat, cache=None):
    if cache:
        verify(cache)
    out = {}
    seen = set()
    for i, r in table('allred'):
        pid = r['cdli_id']
        n = int(r['list_number']) if r['list_number'] else None
        if pid in out or (n is not None and n in seen):
            raise ValueError(f'Check duplicate Allred citation at line {i}')
        if n is not None:
            seen.add(n)
        if pid == 'P123097':
            r['ast_pdf_page'] = '16059'
        anchors = [anchor(cat, r)]
        label = r['cited_as']
        if marker := re.search(r'\((BM|HSM) (\d+)\)', label):
            kind, number = marker.groups()
            column = 'museum_no' if kind == 'BM' else 'accession_no'
            value = 'BM '+number.zfill(6) if kind == 'BM' else number.zfill(5)
            anchors.append(witness(cat, pid, column, value).cite())
        pages = [int(k) for k in r['author_pages'].split(',')]
        loc = 'author copy '+locators(pages[:3] if pid == 'P102673' else pages)
        if n:
            if (1 if n<22 else 2) not in pages:
                raise ValueError(f'Check Allred list page at {pid}')
            loc += f', list no. {n}'
        row = dict(source=SOURCE, source_id=pid, url=LABOR['url'], status='asserted',
            basis='Numbered edition, inventory or catalogue locator in the author copy',
            publications=[], resources=[], issues=[],
            details=compact(dict(index_line=i, cdli_anchors=anchors, cited_as=label, list_number=n,
                list_date=r['list_date'], author_copy_pages=pages,
                snapshot='update' if pid in cat.current else 'base')))
        earlier(row, r, pid)
        if pid in EDITIONS:
            num, pg, last = EDITIONS[pid]
            if str(num) != r['value'] or num+30 != n:
                raise ValueError(f'Check Allred text number at {pid}')
            where = ('pp. ' if '–' in pg else 'p. ') + pg
            loc += f', Text {num}, {where}'
            row['resources'].append(resource(LABOR, f'author copy {where}, Text {num}',
                                           last_numbered_line=last, coverage='edition'))
            if num == 4:
                row['details']['earlier_source'] = 'Herbert Sauren, supplied through David I. Owen'
            else:
                row['details']['earlier_source'] = 'Marcel Sigrist, supplied through Bram Jagersma'
        else:
            key = 'bdtns:B000038' if pid == 'P123097' else 'cdli:'+r['anchor']
            row['publications'].append(dict(key=key, type='reported_reference', designation=label,
                reference=r['value'], status='asserted', url=LABOR['url'], reported_by=LABOR['key'],
                reported_at=loc))
        row['publications'].append(dict(**LABOR, reference=loc, status='asserted',
                              type='edition' if pid in EDITIONS else 'discussion'))
        if pid == 'P102673':
            row['publications'].append(dict(**LABOR, reference='author copy pp. 10–12, ASJ 18 p. 225',
                                            status='candidate', type='discussion'))
            row['issues'].append(dict(kind='inventory_difference',
                detail='The author copy gives ASJ 18 p. 225 as HSM 6435 on pp. 1, 4 and 5, '
                       'and as HSM 6335 on pp. 10–12. The CDLI item at HSM 6335 is a different record.',
                other_record='P116086', other_accession=witness(cat,'P116086','accession_no','06335').value))
        update_2014(row, cat, pid)
        out[pid] = compact(row)
    if seen != set(range(1, 39)):
        raise ValueError('Incomplete 38-item labor list')
    return (out[pid] for pid in sorted(out))
