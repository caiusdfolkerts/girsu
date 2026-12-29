"""Printed tablet references in Notizia's Studi Mayer chapter and its addendum.

The index contains bibliographic facts. A reference in a table often
leads to just a phrase. These links are separate from editions of a text.
"""
from __future__ import annotations

from .relations_ast_index import url as ast_url
from .relations_legal import table, witness
from ..common import compact, normalize

MAYER = 'bdtns:B005858'
NISABA = 'bdtns:B005859'
NABU = 'bdtns:B006246'
AUTHOR = 'Palmiro Notizia'
TITLE = 'Ḫulibar, Duḫduḫ(u)NI e la frontiera orientale'
CHAPTER = 'https://www.academia.edu/332179/Hulibar_Duhduh_u_NI_e_la_frontiera_orientale'
CATALOGUE = 'https://cris.unibo.it/handle/11585/796241'
ISSUE = 'https://sepoa.fr/wp/wp-content/uploads/2012/06/2011-4.pdf'
BRISCH = 'https://www.academia.edu/2765868/Messenger_Texts_in_the_Kelsey_Museum'
RIGHTS = 'Rights retained by the author and other rights holders'
WORK = dict(key=MAYER, authors=AUTHOR, title=TITLE, year='2010', designation='Studi Mayer',
            pages='269–291', url=CHAPTER, catalogue_url=CATALOGUE)
ADDENDA = dict(key=NABU, authors=AUTHOR, title='Addenda a “' + TITLE + '.”', year='2011',
               designation='N.A.B.U. 2011/72', pages='86–88', url=ISSUE+'#page=8')

# BM numbers, BDTNS link, date and dimensions as given by Notizia.
# The two numbers in the last column specify the line ranges by face.
TEXTS = {
    'P316131': (1, '14794', '063570', '-/IX/-', '29 × 31 × 15 mm', 'r. 1–6, v. 1–7'),
    'P316207': (2, '14931', '063646', '-/VII/-', '30 × 44 × 15 mm', 'r. 1–8, v. 1–7'),
    'P317746': (3, '18000', '039630', '-/II/-', '31 × 39 × 18 mm', 'r. 1–9, v. 1–7'),
}
TABLES = {282: 3, 283: 3, 284: 5, 285: 5, 286: 6, **dict.fromkeys(range(287, 292), 7)}


def locator(pid, number):
    if pid == 'P234806':
        return 'p. 289, table 7, Brisch, Fs. Sigrist, 1'
    if pid == 'P204462':
        return 'p. 278, Appendix 1'
    if pid == 'P207719':
        return 'p. 270 n. 3'
    if pid == 'P406664':
        return 'p. 274 n. 27'
    return ('pp. ' if ',' in number else 'p. ') + number.replace(',', ', ')


def publication(cat, pid, publication_id, value):
    f, = [item for item in cat.by_id[pid] if item.name == 'publications.exact_reference'
          and item.publication_id == publication_id and item.value == value]
    return f.cite()


def anchor(cat, row):
    pid, label = row['cdli_id'], row['cited_as']
    kind, value = row['anchor'], row['value']
    if kind.startswith('bdtns:'):
        # WMAH / OBTR labels are printed in the historical BDTNS edition.
        # Also require the exact BDTNS identifier in the CDLI record.
        bid = kind.split(':')[1]
        if cat.bdtns.get(pid) != {bid} or normalize(value) != normalize(label):
            raise ValueError(f'Check BDTNS heading for {pid} {label}')
        return dict(bdtns=bid, ast_heading=value,
                    url=ast_url('bdtns', page=int(row['ast_pdf_page'])))
    if kind.isdecimal():
        return publication(cat, pid, int(kind), value)
    f = witness(cat, pid, kind, value)
    if kind == 'museum_no' and cat.by_inventory[value] != {pid}:
        raise ValueError(f'Ambiguous inventory {value}')
    if kind == 'designation' and cat.by_designation[value] != {pid}:
        raise ValueError(f'Ambiguous edition {value}')
    if kind == 'accession_no':
        # HSM numbers appear before the separate SM catalogue number.
        if not (cat.lookup(pid, 'museum_no').startswith('SM ') and
                normalize('HSM ' + value.split()[0]) == normalize(label)):
            raise ValueError(f'Check HSM number {label}')
    if pid == 'P234806':
        return dict(**f.cite(), cross_reference='Brisch, Fs. Sigrist, catalogue no. 1',
                    url=BRISCH, key='cdli:78504')
    return f.cite()


def reading(key, reference, url, coverage, **extra):
    return dict(kind='transliteration' if coverage == 'edition' else 'transliteration_excerpt',
                url=url, credit=AUTHOR, rights=RIGHTS, key=key, reference=reference,
                coverage=coverage, status='asserted', **extra)


def addendum(record, pid):
    no, num, bid, date, dims, lines = TEXTS[pid]
    loc = ('pp. 87–88' if no == 3 else 'p. 87') + f', Testo {no}'
    record['object'] = dict(museum_no='BM '+num, dimensions=dims, provenience='Ĝirsu-Lagaš')
    record['publications'].append(dict(**ADDENDA, type='edition', reference=loc, status='asserted'))
    record['resources'].append(reading(NABU, loc, ISSUE+'#page=9', 'edition', lines=lines,
        pdf_pages=[9, 10] if no == 3 else [9], collation='Noemi Borrelli'))
    record['details']['addendum'] = dict(date=date, genre='messenger text', cdli_bdtns=bid,
        key=NABU, reference=loc, source_rights='https://sepoa.fr/nabu/')
    if no == 3:
        record['publications'].append(dict(key='bdtns:B000397', designation='Amorites',
            authors='Giorgio Buccellati', title='The Amorites of the Ur III Period', year='1966',
            reference='p. 38', type='reported_reference', status='asserted', reported_by=NABU,
            reported_at='p. 87, discussion before Testo 1', url=ISSUE+'#page=9'))
        record['issues'].append(dict(kind='published_reading_correction', status='asserted',
            detail='Notizia 2011 p. 87 corrects the place name cited in Buccellati 1966 p. 38 '
                   'for BM 18000, obverse lines 7 and 9. See also Notizia 2010 p. 271 n. 6.',
            url=ISSUE+'#page=9'))


def rows(cat):
    out = {}
    for i, row in table('notizia'):
        pid, label, pp = row['cdli_id'], row['cited_as'], row['printed_pages']
        pages = [int(p) for p in pp.split(',')]
        if pages != sorted(set(pages)) or pages[0] < 269 or pages[-1] > 291:
            raise ValueError(f'Invalid printed pages at line {i}')
        a = anchor(cat, row)
        status = 'candidate' if label == 'TCT 1, 786' else 'asserted'
        record = out.setdefault(pid, dict(source='relations_notizia', source_id=pid,
            status=status, basis='Inventory or numbered text in Notizia 2010', url=CHAPTER,
            details=dict(accessed='2026-12-26', citations=[]), publications=[], resources=[], issues=[]))
        record['details']['citations'].append(dict(cited_as=label, printed_pages=pages,
            anchor=a, index_line=i, key=MAYER, status=status))
        at = locator(pid, pp)
        record['publications'].append(dict(**WORK, type='edition' if pid == 'P204462' else 'study',
            reference=at, cited_as=label, status=status))
        if status == 'candidate':
            record['issues'].append(dict(kind='abbreviation_variant', status='candidate',
                detail='Notizia 2010 p. 274 n. 25 prints TCT 1, 786. CDLI gives TCTI 1, 786.'))
        if n := row['nisaba_22']:
            field = publication(cat, pid, 110576, n)
            a['nisaba_22'] = field
            record['publications'].append(dict(key=NISABA, designation='Nisaba 22', year='2009',
                authors=AUTHOR, reference=n, type='reported_reference', status='asserted',
                reported_by=MAYER, reported_at='p. 269, introductory note, '+label, url=CHAPTER))
        if pid in TEXTS:
            if label != 'BM '+TEXTS[pid][1] or cat.bdtns.get(pid) != {TEXTS[pid][2]}:
                raise ValueError(f'Recheck N.A.B.U. 72 inventory {pid}')
            addendum(record, pid)
        if pid in ('P204462', 'P207719'):
            if pid == 'P204462':
                dims, date, lines, extent = '38 × 34 × 18 mm', 'AS 3/-/-', 'r. 1–5, v. 6–8', 'edition'
            else:
                dims, date, lines, extent = '53 × 36 × 20 mm', '-/I/-', 'r. 1–10', 'excerpt'
            record['object'] = dict(museum_no=label, dimensions=dims, provenience='Ĝirsu-Lagaš')
            record['details']['chapter_text'] = dict(key=MAYER, reference=at, date=date)
            record['resources'].append(reading(MAYER, at, CHAPTER, extent, lines=lines))
        if pid == 'P406664':
            record['resources'].append(reading(MAYER, at, CHAPTER, 'excerpt'))
        for page in pages:
            if num := TABLES.get(page):
                ref = f'p. {page}, table {num}, {label}'
                record['resources'].append(reading(MAYER, ref, CHAPTER, 'table_extract'))
    if set(TEXTS) - out.keys():
        raise ValueError('Missing N.A.B.U. 72 references')
    for pid in sorted(out):
        yield compact(out[pid])
