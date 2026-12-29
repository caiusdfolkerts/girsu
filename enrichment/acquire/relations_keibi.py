"""KeiBi 38:287. The register gives inventory and accession pairs only.

The distinct OCB order is preserved for checking. It never supplies a
number in Sollberger's article. The CDLI links to the British Museum
registers supply an independent check on the accession numbers.
"""
from __future__ import annotations

from ..common import compact

URL = 'https://ocb.uni-tuebingen.de/Record/KEI00077125'
KEY = 'keibi:38:287'
WORK = 'bdtns:B000498'
CREDIT = 'Keilschriftbibliographie, University of Tübingen, 38:287'
PAIRS = [
    ('14821', '96-4-8, 16'), ('15350', '96-11-10,76'), ('14440', '96-4-6,138'),
    ('19359', '95-10-14,7'), ('19360', '95-10-14, 8'), ('19356', '95-10-14,4'),
    ('15839', '96-6-12,59'), ('15798', '96-6-12,18'), ('13994', '96-4-2,94'),
    ('13994a', '96-4-2,94a'), ('14977', '96-4-8,172'), ('14985', '96-4-8, 180'),
    ('14909', '96-4-8,104'),
]


def bm_key(accession):
    dat, item = accession.split(',')
    y, m, d = map(int, dat.split('-'))
    suffix = '-a' if item.endswith('a') else ''
    return f'W_18{y}-{m:02d}{d:02d}-{int(item.removesuffix("a"))}{suffix}'


def rows(cat):
    out = {}
    for i, (num, acc) in enumerate(PAIRS, 1):
        inv = 'BM ' + num
        if num == '13994a':
            # Indexed under two entries in the bibliography. The catalogue
            # has one P record with a suffixed external museum identifier.
            pid = 'P129971'
            if bm_key(acc) not in cat.bm.get(pid, ()) or cat.types[pid] != 'tablet & envelope':
                raise ValueError('Recheck the suffix on the BM 13994 pair')
            row = out[pid]
            row['relations'] = [dict(kind='suffixed_inventory_reference', status='candidate',
                target_scheme='inventory', target=inv, identity_merge=False, ordinal=i,
                accession_no=acc, evidence=f'{inv} = {acc}', reference='KeiBi 38:287, Summary',
                basis='Suffixed register number on a combined tablet and envelope record')]
            row['details']['suffixed_reference'] = dict(museum_no=inv, accession_no=acc,
                                                        cdli_bm_key=bm_key(acc))
            continue
        pid, = cat.by_inventory['BM ' + num.zfill(6)]
        pub, = [f for f in cat.by_id[pid] if f.publication_id == 9102 and
                f.name == 'publications.exact_reference' and f.value.endswith(' '+inv)]
        actual, = cat.bm[pid]
        expected = bm_key(acc)
        if pid == 'P129971':
            expected += '-a'
        issues = []
        if expected != actual:
            if pid != 'P101744' or actual != 'W_1896-0410-76' or cat.lookup(pid, 'accession_no') != '1896-04-10, 0076':
                raise ValueError(f'Recheck the accession for {pid}')
            issues.append(dict(kind='keibi_accession_disagreement', status='candidate',
                detail='KeiBi gives 96-11-10,76. CDLI gives 1896-04-10, 0076. '
                       'British Museum registration 1896,0410.76 agrees with CDLI.',
                url='https://www.britishmuseum.org/collection/object/'+actual))
        at = f'KeiBi 38:287, Summary, {inv}'
        loc = dict(key=WORK, title='Some Legal Documents of the Third Dynasty of Ur',
            authors='Edmond Sollberger', year='1976', designation='AOAT 25',
            reference=inv, pages='435–450', reported_by=KEY, reported_at=at,
            type='reported_reference', status='asserted', url=URL)
        out[pid] = dict(source='relations_keibi', source_id=pid, url=URL,
            status='asserted' if issues or pid == 'P129971' else 'confirmed',
            basis='Same BM number and AOAT 25 locator' + ('' if issues else ' with matching register number'),
            publications=[loc], object=compact(dict(museum_no=inv, accession_no=acc if not issues else None)),
            issues=issues, details=dict(credit=CREDIT, reference=at, ordinal=i, key=KEY,
                accessed='2026-12-26', access='publicly indexed summary',
                cdli_edition=pub.cite(), cdli_bm_key=actual, accession_as_given=acc,
                accession_status='candidate' if issues else 'asserted'))
    for pid in sorted(out):
        yield compact(out[pid])
