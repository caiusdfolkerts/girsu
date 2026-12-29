"""Published comparisons with Yale, British Museum, Istanbul, Louvre and Iraq seals."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, read, write

DOI = '10.34780/wagt-71b3'
ARTICLE = 'https://publications.dainst.org/journals/zora/article/download/4468/8613'
BODO = 'https://bodo.unifr.ch/bodo/id/294'
ENES, ITT, PARROT = 'cdli:1645589', 'cdli:18567', 'cdli:1663095'
FISCHER_96, FISCHER_97 = 'cdli:1645084', 'cdli:1645075'


class Drawing(NamedTuple):
    fig: str
    page: int
    fischer: str
    reference: str
    cdli_reference: str
    seal: str
    carriers: tuple[tuple[str, str], ...]


# Figure credits on PDF page 42. A single drawing may be based on several
# impressions. Retain the component suffix even when it cannot be verified.
DRAWINGS = (
    Drawing('6', 16, FISCHER_97, '174 no. 4', '155 04', 'P464009',
            (('P202238', '18207,a'),)),
    Drawing('7a', 16, FISCHER_97, '174 no. 3', '155 03', 'P454571',
            (('P202328', '21112,a'), ('P202343', '21878,a'))),
    Drawing('7b', 16, FISCHER_97, '176 no. 24', '162 24', 'P458510',
            (('P101967', '12967,a'), ('P202241', '18772,a'), ('P202340', '21841,a'))),
    Drawing('8a', 17, FISCHER_97, '175 no. 12', '158 12', 'P455013',
            (('P202347', '22891'),)),
    Drawing('8b', 17, FISCHER_96, '227 fig. 6', '220 n. 25, fig. 6', 'P464001',
            (('P202211', '13354'),)),
    Drawing('9a', 18, FISCHER_97, '175 no. 10', '157 10', 'P454572',
            (('P202253', '19351,a'),)),
    Drawing('9b', 18, FISCHER_97, '175 no. 11', '157 11', 'P454912',
            (('P202251', '19341,a'),)),
)

# Footnotes to the same study. The page reports comparisons, with no
# identity assertion between any pair of objects.
NOTES = {
    'P274425': (51, ITT, '10075', 'de Genouillac 1921, pl. V, 10075'),
    'P455335': (53, ENES, '0590', 'Buchanan 1981, no. 590'),
    'P274416': (53, ITT, '10063', 'de Genouillac 1921, pl. V, 10063'),
    'P274407': (57, ITT, '10056', 'de Genouillac 1921, pl. IV, 10056'),
}

# BODO's Fribourg seal VR 1981.64 is the subject of the entry. Only the
# specific comparanda below have been identified in the Girsu corpus.
COMPARISONS = {
    'P477993': (ENES, '538', 'Buchanan 1981, no. 538'),
    'P511545': (PARROT, '131', 'Parrot 1954, no. 131'),
    'P511852': (PARROT, '145', 'Parrot 1954, no. 145'),
    'P511409': (PARROT, '148', 'Parrot 1954, no. 148'),
    'P464009': (FISCHER_97, '155 04', 'Fischer 1997, no. 4'),
    'P455884': (FISCHER_97, '160 20', 'Fischer 1997, no. 20'),
}


def verify(row, key, reference):
    if not any((r['key'], r.get('reference')) == (key, reference)
               for r in row.get('publications', ())):
        raise ValueError(f'Check {key} {reference} at {row["source_id"]}')


def comparison(row):
    p = row['source_id']
    key, reference, label = COMPARISONS[p]
    verify(row, key, reference)
    section = 'Diskussion' if p == 'P477993' else 'Parallelen'
    details = dict(section=section, cited_as=label, cited_key=key,
                   comparison_object='Fribourg, VR 1981.64')
    issues = []
    if p == 'P477993':
        details['reported_source'] = 'C. Fischer, BagM 27 (1996), p. 216 n. 3'
        issues.append(dict(
            kind='authenticity_question', status='asserted',
            detail=('The BODO discussion of ENES 538 reports a question about authenticity and '
                    'cites Fischer 1996. The original footnote has not been checked here.'),
        ))
    pub = dict(key='bodo:294', designation='BODO 294', type='comparison', url=BODO,
               reference=f'{section}, {label}', title='BIBEL+ORIENT Datenbank Online')
    return compact(dict(
        source='yale_bodo', source_id=p, url=BODO, status='confirmed',
        basis='Published comparison cites the same work and item number as CDLI',
        scope='comparison', details=details, issues=issues, publications=[pub],
    ))


def article(p, page, reference, basis):
    url = f'{ARTICLE}#page={page - 5}'
    pub = dict(
        key='doi:' + DOI, doi=DOI, designation='ZOrA 16 (pp. 8–48)',
        authors='Elisabeth von der Osten-Sacken', year='2023',
        title=('Die Göttin auf dem Gänsethron: Überlegungen zur Uneindeutigkeit '
               'mesopotamischer Vogeldarstellungen anhand der Beziehungen weiblicher Gottheiten zu Vögeln'),
        type='seal_study', reference=f'p. {page}, {reference}', url=url,
    )
    return dict(source='yale_zora', source_id=p, status='confirmed', basis=basis,
                url=url, publications=[pub])


def note(row):
    p = row['source_id']
    number, key, reference, label = NOTES[p]
    verify(row, key, reference)
    if key == ITT and row['object']['museum_no'] != 'Ist L ' + reference:
        raise ValueError(f'Check ITT inventory {p}')
    out = article(p, 17, f'n. {number}', 'Exact cited item in the published comparison and CDLI')
    out.update(scope='comparison', details=dict(cited_as=label, cited_key=key))
    if p == 'P274416':
        out['issues'] = [dict(kind='reported_impression', detail=(
            'Note 53 cites ITT 5, 10063 among seal impressions. No seal identifier is given here.'))]
    return out


def drawing(p, entry):
    locator = 'fig. ' + entry.fig
    out = article(p, entry.page, locator,
                  'Published seal number and reciprocal CDLI links to the listed carriers')
    out['details'] = dict(
        figure=entry.fig, figure_credits_url=ARTICLE + '#page=42',
        drawing_source=entry.fischer, drawing_source_reference=entry.reference,
        listed_carriers=['BM ' + m for _, m in entry.carriers],
    )
    out['resources'] = [dict(
        kind='drawing', url=out['url'], locator=locator, face='seal impression',
        credit='Claudia Fischer, reproduced in E. von der Osten-Sacken, ZOrA 16',
        rights='© 2025 Deutsches Archäologisches Institut, digital edition. See individual credits.',
    )]
    if entry.fig == '8b':
        out['details']['reuse_note'] = (
            'Page 17 n. 52 reports later insertion of the legend, with the date of recutting unknown.')
    return out


def check_link(row, relation, other):
    if not any(r['target'] == other and r['kind'] == relation and r.get('reciprocal')
               for r in row.get('relations', ())):
        raise ValueError(f'Check impression link from {row["source_id"]} to {other}')


def figures(entry, cdli, bm):
    seal = cdli[entry.seal]
    verify(seal, entry.fischer, entry.cdli_reference)
    out = drawing(entry.seal, entry)
    out['scope'] = 'composite_seal'
    out['details']['listed_carrier_records'] = [p for p, _ in entry.carriers]
    yield out
    for p, mark in entry.carriers:
        check_link(seal, 'impressed_on', p)
        check_link(cdli[p], 'impression_of', entry.seal)
        number = mark.split(',')[0]
        if cdli[p]['object']['museum_no'] != 'BM ' + number.zfill(6):
            raise ValueError(f'Check carrier {p}')
        result = drawing(p, entry)
        result['scope'] = 'impression_on_carrier'
        result['basis'] = 'Figure credit matches the BM inventory and CDLI links the corresponding seal'
        result['details'].update(credit_inventory='BM ' + mark, composite_record=entry.seal)
        item = bm[p]
        if item['status'] != 'confirmed' or item['object']['museum_no'] != mark:
            if p not in {'P101967', 'P202241'} or item['object']['museum_no'] != number:
                raise ValueError(f'Check BM attribution at {p}')
            result.update(status='candidate', basis='Matching base number and seal, unverified component')
            result['issues'] = [dict(kind='component_suffix', detail=(
                f'The drawing credit gives BM {mark}. The museum evidence gives BM {number}.'))]
        yield result


def extract(cdli_path, bm_path):
    carriers = {p for e in DRAWINGS for p, _ in e.carriers}
    targets = carriers | {e.seal for e in DRAWINGS} | set(NOTES) | set(COMPARISONS)
    cdli = {r['source_id']: r for r in read(cdli_path) if r['source_id'] in targets}
    bm = {r['source_id']: r for r in read(bm_path) if r['source_id'] in carriers}
    rows = [comparison(cdli[p]) for p in COMPARISONS]
    rows.extend(note(cdli[p]) for p in NOTES)
    for entry in DRAWINGS:
        rows.extend(figures(entry, cdli, bm))
    return sorted(rows, key=lambda row: (row['source_id'], row['source']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli', type=Path, default=ROOT / 'evidence/cdli.jsonl.gz')
    parser.add_argument('--bm', type=Path, default=ROOT / 'evidence/bm.jsonl.gz')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/yale_seal_studies.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, extract(args.cdli, args.bm)), 'seal study references')
