"""The in-corpus links in Englund's CDLN 2010:4 concordance note."""
from __future__ import annotations

import gzip
from hashlib import sha256
import re

from .relations_casts import Article
from .relations_legal import witness
from .relations_notizia import publication
from ..common import compact

SOURCE = 'relations_englund'
WORK = dict(key='cdln:2010:4', authors='Robert K. Englund', year='2010',
            title='Recently Published Catalogues of Cuneiform Collections',
            designation='CDLN 2010:4', url='https://cdli.earth/articles/cdln/423')
SHA = 'f5cd3614f197dbd1dd64ce6141a968fbce59980eb5ff4cc7574c7914e1cbb524'
OTR = {'P122977': (42, 125), 'P123134': (199, 121)}
# Table data row, number in YOS 15, reported earlier publication(s), 2010
# collection and inventory as printed, current catalogue inventory.
YOS = {
    'P381724': (41, 105, [(4, 'Cooks and Kitchens', '234, 1'),
                         (161726, 'Fs Sigrist', '16, no. 4')],
                'private: Garrett, Robert, Baltimore, Maryland, USA', 'Garrett 1', 'Garrett 001'),
    'P274567': (45, 124, [(57707, 'StLouis', '156')],
                'Kenrick-Glennon Seminary, St. Louis, Missouri, USA (Kenrick)', 'Kenrick 13', 'Souvay 13'),
    'P332626': (46, 127, [(57707, 'StLouis', '155')],
                'Saint Louis City Art Museum, Saint Louis, Missouri, USA (SLCAM)',
                'StLCAM 131:22', 'SLAM 131:1922'),
    'P332627': (47, 128, [(57707, 'StLouis', '148')], 'SLCAM', 'StLCAM 132:22', 'SLAM 132:1922'),
    'P128343': (81, 195, [(35297, 'Rochester', '239')], 'sold; was CRCDS', 'was Crozer 88', 'Crozer 088'),
}


def verify(cache, cat):
    raw = gzip.decompress((cache/'cdln-2010-4.gz').read_bytes())
    if sha256(raw).hexdigest() != SHA:
        raise ValueError('Recheck CDLN 2010:4')
    parser = Article()
    doc = raw.decode()
    parser.feed(doc)
    parser.close()
    text = ' '.join(''.join(parser.words).split())
    links = re.findall(r'<a href="/(P\d{6})"[^>]*>(\d+)\s*</a>', doc)
    observed = {(p, int(n)) for p, n in links if p in cat.by_id}
    expected = {(p, r[0]) for p, r in OTR.items()} | {(p, r[1]) for p, r in YOS.items()}
    if observed != expected or WORK['title'] not in text:
        raise ValueError('Recheck CDLN 2010:4 links')
    for pid, (otr, cusas) in OTR.items():
        if not re.search(f'OTR {otr} (is apparently|appears to be) CUSAS 16, no. {cusas}', text):
            raise ValueError(f'Check CDLN 2010:4 body at {pid}')
    for pid, (i, n, refs, coll, inv, _) in YOS.items():
        number, cites, name, no = parser.lines[i]
        if ((number, name, no) != (str(n), coll, inv) or
                any(f'{title} {ref}' not in cites for _, title, ref in refs) or
                ('not noted in YOS 15' in cites) != (n != 195)):
            raise ValueError(f'Check CDLN 2010:4 table at {pid}')


def rows(cat, cache=None):
    if cache:
        verify(cache, cat)
    for pid in sorted(set(OTR) | set(YOS)):
        details = dict(article_link='/'+pid, snapshot='update' if pid in cat.current else 'base')
        if pid in OTR:
            no, proposal = OTR[pid]
            loc = f'body paragraph 1, OTR {no}'
            anchors = [publication(cat, pid, 30383, str(no)), publication(cat, pid, 172553, str(proposal))]
            refs = [(172553, 'CUSAS 16', str(proposal))]
            details['qualification'] = 'Englund proposes the concordance tentatively. CDLI now lists both references.'
        else:
            i, no, refs, coll, inv, current = YOS[pid]
            loc = f'table, YOS 15 no. {no}'
            anchors = [publication(cat, pid, 101056, str(no)),
                       witness(cat, pid, 'museum_no', current).cite()]
            details['historical_catalogue'] = dict(collection=coll, museum_no=inv, data_row=i, year=2010)
            if no != 195:
                details['earlier_references_reported_omitted_from'] = 'YOS 15'
            if no != 124:
                for book, _, ref in refs:
                    anchors.append(publication(cat, pid, book, '4' if book == 161726 else ref))
            else:
                details['qualification'] = 'The StLouis 156 reference comes from Englund. CDLI supplies only YOS 15.'
        details['cdli_anchors'] = anchors
        pubs = [dict(**WORK, type='concordance', reference=loc, status='asserted')]
        for book, title, ref in refs:
            pubs.append(dict(key='cdli:'+str(book), designation=title, reference=ref,
                        type='reported_reference', reported_by=WORK['key'], reported_at=loc,
                        url=WORK['url'], status='candidate' if pid in OTR else 'asserted'))
        yield compact(dict(source=SOURCE, source_id=pid, url=WORK['url'], status='asserted',
                           basis='Explicit article link and matching numbered publication in CDLI',
                           publications=pubs, details=details))
