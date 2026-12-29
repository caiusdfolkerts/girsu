"""Reviewed identifications of works *cited by* a catalogue or an edition.

These keys identify a work. They do not authenticate its contents or promote
a source's tablet assignment. A changed citation fails closed.
"""
from __future__ import annotations

import csv
from pathlib import Path
import re

from ..publications import citation_key


def load_reviews():
    matches = {}
    conflicts = {}
    with Path(__file__).with_suffix('.tsv').open(encoding='utf-8', newline='') as f:
        for i, row in enumerate(csv.DictReader(f, delimiter='\t'), 2):
            anchor = tuple(row[k] for k in ('source', 'P', 'literal', 'reference'))
            if (anchor in matches or not all(anchor) or not row['target_key'] or
                    row['key_status'] not in ('asserted', 'candidate') or not row['basis']):
                raise ValueError(f'Check reported work at line {i}')
            if conflict := row.get('coordinate_conflict'):
                if row['key_status'] != 'candidate' or conflict not in ('item', 'page', 'volume'):
                    raise ValueError(f'Check disputed locator at line {i}')
                conflicts[anchor] = conflict
            matches[anchor] = dict(key=row['target_key'], key_status=row['key_status'],
                                   key_basis=row['basis'])
    return matches, conflicts


REVIEWS, CONFLICTS = load_reviews()


def disputed_locator(row, pub):
    """A historical report can be certain while its printed coordinate is disputed."""
    if pub.get('key_status') != 'candidate':
        return False
    anchor = (row['source'], row['source_id'], pub.get('designation'), pub.get('reference'))
    return anchor in CONFLICTS and REVIEWS[anchor].items() <= pub.items()


def apply_review(source, pid, pub):
    """Use only the exact citation on this tablet, after native evidence."""
    if not pub.get('key'):
        anchor = (source, pid, pub.get('designation'), pub.get('reference'))
        if review := REVIEWS.get(anchor):
            pub.update(review)


HALLO = 'https://isac.uchicago.edu/publications/studies-presented-leo-oppenheim-june-7-1964'
DOSSIN = 'W. W. Hallo, The Slandered Bride, pp. 95 n. 8 and 96 n. 16, distinguishes the two 1948 articles.'
ARTICLES = {
    'Mercer': dict(
        authors='Mercer, Samuel A. B.', year='1913', title='The Oath in Cuneiform Inscriptions',
        journal='Journal of the American Oriental Society', volume='33', pages='33-50',
        doi='10.2307/592815', work_url='https://www.jstor.org/stable/592815',
        authority_urls=['https://www.jstor.org/stable/i225080'],
        key_basis='Culbertson cites the judicial oath in Mercer 1913. The JSTOR contents match the author, year and cited pages.'),
    'AHDO 3': dict(
        authors='Dossin, Georges', year='1948',
        title='Un procès de répudiation sous le règne de Samsu-iluna (1960-1923 av. C.)',
        journal='Archives d’histoire du droit oriental', volume='3', pages='145-159',
        authority_urls=[HALLO, 'https://rw.be/archief/1310/pdf#page=23'],
        key_basis=DOSSIN + ' The title follows the volume review in Rechtskundig Weekblad, cols. 413–414.',
        key_issues=['Hallo has “en répudiation” and omits the parenthetical dates. Original title page not inspected.']),
    'RA XLII': dict(
        authors='Dossin, Georges', year='1948', title='L’article 142/143 du Code de Ḫammurabi',
        journal='Revue d’assyriologie et d’archéologie orientale', volume='42',
        issue='3/4', pages='113-124',
        authority_urls=[HALLO, 'https://avarjournal.com/avar/article/download/2838/2066/9288#page=15'],
        key_basis=DOSSIN + ' Cohen, The Iltani Archive and the Messiness of Spousal Violence, n. 40, confirms title, issue and span.'),
}


def legal_article(name, reference, year=None):
    """Resolve the same short citations in Culbertson and Falkenstein."""
    article = ARTICLES.get('AHDO 3' if name == 'AHDO III' else name)
    if not article or (year and year != article['year']) or (name == 'Mercer' and not year):
        return {}
    m = re.fullmatch(r'(?:p\.\s*)?(\d+)(?:\s*(f)\.?)?(?: no\. \d+)?', reference)
    lo, hi = map(int, article['pages'].split('-'))
    if not m or not lo <= int(m[1]) <= hi - bool(m[2]):
        return {}
    if article.get('doi'):
        return dict(article, key='doi:' + article['doi'], key_status='asserted', url=article['work_url'])
    citation = '{authors} ({year}), “{title}”, {journal} {volume}, {pages}.'.format(**article)
    return dict(article, key=citation_key(citation), citation=citation, key_status='asserted')
