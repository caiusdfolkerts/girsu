"""Reviewed Girsu citations in Garcia Ventura's doctoral thesis, chapter 5."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

from ..common import ROOT, compact, read, write

KEY = 'handle:10803/97050'
PDF = 'https://fileserver-az.core.ac.uk/download/pdf/19932921.pdf'
WORK = dict(key=KEY, authors='Agnès Garcia Ventura', year='2012', designation='Garcia Ventura 2012, PhD',
            title='El trabajo y la producción textil en la Tercera Dinastía de Ur',
            entry_type='phdthesis', school='Universitat Pompeu Fabra', work_url=PDF,
            catalogue_url='https://www.tdx.cat/handle/10803/97050')
RIGHTS = 'Links and factual locators only. No permission to reproduce the thesis is inferred.'

# CDLI publication, BDTNS edition and width of its item number.
BOOKS = {'DAS': (16269, 'B000633', 3), 'TCTI 2': (39298, 'B000814', 5),
         'BPOA 1': (110425, 'B000966', 4), 'BPOA 2': (123683, 'B000967', 4),
         'MVN 22': (28140, 'B000972', 3)}
MONTHS = {'II': 131, 'III': 131, 'VIII': 131, 'X': 132, 'XI': 132, 'intercalary XI': 132, 'XII': 132}
YEARS = {'Šulgi 37': 138, 'Šulgi 44': 138, 'Amar-Suena 7': 140, 'Amar-Suena 8': 140,
         'Šu-Suen 1': 141, 'Šu-Suen 2': 141, 'Šu-Suen 5': 142, 'Šu-Suen 7': 142,
         'Šu-Suen 8': 143, 'Šu-Suen 9': 143, 'Ibbi-Suen 3': 143}
# Edition, full number as cited, BDTNS control, month and year-name headings,
# pages with Spanish translations of seal legends (one per occurrence).
ITEMS = {
    'P108987': ('DAS', '255', '028567', 'II', 'Šu-Suen 1', ()),
    'P132161': ('TCTI 2', '2547 + 2625', '043339', 'II', 'Šu-Suen 8', ()),
    'P132175': ('TCTI 2', '2561', '043353', 'XI', 'Šu-Suen 9', (146, 147)),
    'P132202': ('TCTI 2', '2588', '043380', 'II', 'Šu-Suen 2', (146, 147)),
    'P132239': ('TCTI 2', '2628', '043416', '', 'Ibbi-Suen 3', ()),
    'P132371': ('TCTI 2', '2771', '043548', '', 'Šu-Suen 2', ()),
    'P132460': ('TCTI 2', '3208', '043638', '', 'Amar-Suena 8', ()),
    'P132553': ('TCTI 2', '3308', '043732', '', 'Šulgi 44 or Ibbi-Suen 3', ()),
    'P132607': ('TCTI 2', '3368', '043787', 'X', 'Šu-Suen 5', ()),
    'P132692': ('TCTI 2', '3460', '043870', '', 'Šu-Suen 2', (147,)),
    'P132734': ('TCTI 2', '3506', '043912', '', 'Šu-Suen 1', ()),
    'P132939': ('TCTI 2', '3734', '044114', 'VIII', 'Šu-Suen 1', ()),
    'P133064': ('TCTI 2', '3868', '044239', 'X', 'Šu-Suen 5', (147,)),
    'P133288': ('TCTI 2', '4104', '044464', 'XII', 'Šu-Suen 7', ()),
    'P133490': ('TCTI 2', '4331', '044666', 'XI', 'Amar-Suena 7', (147,)),
    'P204898': ('BPOA 1', '134', '056902', 'III', 'Amar-Suena 7', ()),
    'P205133': ('MVN 22', '207', '051840', 'VIII', 'Amar-Suena 8', ()),
    'P205246': ('BPOA 1', '61', '056814', 'XII', 'Šu-Suen 1', ()),
    'P205498': ('MVN 22', '104', '051737', '', 'Šu-Suen 5', (147,)),
    'P205799': ('MVN 22', '111', '051744', 'intercalary XI', 'Šu-Suen 9', (147,)),
    'P206124': ('BPOA 1', '161', '056935', 'X', 'Šulgi 37', ()),
    'P340208': ('BPOA 1', '1553', '068630', 'II', 'Šu-Suen 5', (147,)),
    'P340488': ('BPOA 2', '1833', '066117', 'XI', 'Šu-Suen 7', ()),
}


def anchors(pid):
    book, ref, *_ = ITEMS[pid]
    cdli, bdtns, width = BOOKS[book]
    # BDTNS cites the first number but gives the complete pair in the inventory.
    short = '2547' if pid == 'P132161' else ref
    return ('cdli:' + str(cdli), ref), ('bdtns:' + bdtns, short.zfill(width))


def check(records, source, requested=ITEMS):
    """Require each full edition locator exactly once across the scoped source."""
    index = {'cdli': 0, 'bdtns': 1}[source]
    wanted = {anchors(pid)[index]: pid for pid in requested}
    if len(wanted) != len(requested):
        raise ValueError(f'Repeated {source} locator in the reviewed list')
    seen = defaultdict(list)
    for row in records:
        for pub in row.get('publications', ()):
            key = pub.get('key'), pub.get('reference')
            if key in wanted:
                seen[key].append((row, pub))
    checked = {}
    for key, pid in wanted.items():
        if len(seen[key]) != 1:
            raise ValueError(f'Absent or ambiguous {source} citation {key} for {pid}')
        row, pub = seen[key][0]
        if (row['source_id'] != pid or row['status'] != 'confirmed' or
                pub['type'] != ('primary' if source == 'cdli' else 'edition') or
                pub.get('status', 'asserted') not in ('asserted', 'confirmed') or
                [i['value'] for i in row['identifiers'] if i['scheme'] == 'bdtns'] != [ITEMS[pid][2]]):
            raise ValueError(f'Check {source} item or cross-reference at {pid}')
        checked[pid] = row
    return checked


def page(n):
    return PDF + '#page=' + str(n + 26)


def resource(kind, n, reference, scope, coverage):
    return dict(kind=kind, key=KEY, url=page(n), reference=reference, scope=scope,
                coverage=coverage, status='asserted', credit=WORK['authors'], rights=RIGHTS,
                language='Spanish' if kind == 'translation' else 'Sumerian')


def observation(pid):
    book, ref, bid, month, year, seals = ITEMS[pid]
    label = book + (' ' if book == 'DAS' else ', ') + ref
    cdli, bdtns = anchors(pid)
    d = dict(cited_as=label, cdli_key=cdli[0], cdli_reference=cdli[1], bdtns_control=bid,
             bdtns_key=bdtns[0], bdtns_reference=bdtns[1], rights=RIGHTS,
             access='Publicly indexed PDF pages checked on 2026-12-29.')
    pubs, resources = [], []

    def cite(role, n, where, **extra):
        loc = where + ', ' + label
        pubs.append(dict(**WORK, type=role, reference=loc, cited_as=label, url=page(n),
                         status='asserted', **extra))
        return loc

    if month:
        n = MONTHS[month]
        d['girsu_month_heading'] = month
        cite('mention', n, f'p. {n}, Girsu month {month}')
    d['year_name_headings'] = year.split(' or ')
    for y in d['year_name_headings']:
        n = YEARS[y]
        loc = f'p. {n}'
        if pid == 'P132553':
            loc = ('p. 138 n. 123' if n == 138 else 'pp. 143–144 n. 132') + ', alternative'
        cite('mention', n, loc + ', year name ' + y)
    d['date_note'] = ('Year-name alternatives ' if len(d['year_name_headings']) > 1
                      else 'Year-name list under ') + year
    if month:
        d['date_note'] += f'. Girsu month-name list under {month}'
    if len(seals) == 2:
        cite('discussion', 146, 'p. 146, two seals')
        d['seal_report'] = 'Two seals reported on p. 146'
        if pid == 'P132202':
            d['envelope_note'] = 'Garcia Ventura describes an unopened sealed envelope on p. 146.'
    for n in seals:
        where = 'p. 147 (entry marked n. 135)' if pid == 'P205799' else f'p. {n}'
        loc = cite('translation', n, where + ', seal legend', scope='seal legend only')
        resources.append(resource('translation', n, loc, 'seal legend only', 'One seal legend'))
    if pid in ('P340208', 'P132692'):
        d['seal_report'] = 'One seal legend entry on p. 147 cites BPOA 1, 1553 and TCTI 2, 3460 together.'
    if pid == 'P206124':
        cite('edition', 167, 'pp. 167–168, no. 29 (BM 98450)', formats=['transliteration', 'translation'])
        d.update(thesis_inventory='BM 98450', heading_date='Š 37')
        d['date_note'] += ('. On p. 168 the tablet month (rev. 5) corresponds to registered rev. 2, '
                           'and the envelope month (rev. 3, with supplied a) to registered rev. 9. '
                           'The ATF has one continuous reverse.')
        for n, loc, part, lines in [(167, 'pp. 167–168', 'envelope', 'obv. 1–3 and rev. 1–4'),
                                     (168, 'p. 168', 'tablet', 'obv. 1–3 and rev. 4–6')]:
            for kind in ('transliteration', 'translation'):
                resources.append(resource(kind, n, f'{loc}, no. 29, {part}', part, lines))
    return compact(dict(source='textiles', source_id=pid, url=pubs[0]['url'], status='asserted',
                        basis='Printed edition and item checked against CDLI and BDTNS',
                        details=d, publications=pubs, resources=resources))


def rows(folder):
    original = next(r for r in read(folder / 'girsu.jsonl.gz') if r['source_id'] == 'P206124')
    if original['details'].get('registered_sha256') != '284e8e741c848cec44d28f6096c1ac14ace52f8de4fdd247aafef3165fc8f664':
        raise ValueError('Recheck the tablet and envelope numbering at P206124')
    cdli = check(read(folder / 'cdli.jsonl.gz'), 'cdli')
    bdtns = check(read(folder / 'bdtns.jsonl.gz'), 'bdtns')
    for pid, pair in [('P132161', ('Ist L 02547 + 02625', 'L 02547 + L 02625')),
                      ('P206124', ('BM 098450 & BM 098450a', 'BM 098450+A')),
                      ('P205799', ('BM 013783', 'BM 013783'))]:
        if tuple(r[pid]['object']['museum_no'] for r in (cdli, bdtns)) != pair:
            raise ValueError(f'Check inventories for {pid}')
    for pid in sorted(ITEMS):
        yield observation(pid)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence-dir', type=Path, default=ROOT / 'evidence')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/textiles.jsonl.gz')
    args = parser.parse_args()
    print(write(args.output, rows(args.evidence_dir)), 'records')
