"""Checked sale catalogue entries for eight Amherst tablets and two further links.

Run as python3 -m enrichment.acquire.edition_sales. The small reviewed table
can also be consulted by the standalone BDTNS resolver without package imports.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple


CHECKED = '2026-12-26'
INDEX = 'https://jegercatalogues.com/archives/content/CNY20231122.pdf#page=126'
BDTNS = 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS='
ARTEMIS = ('https://auctions.artemisgallery.com/auction-lot/'
           'old-babylonian-clay-tablet-dense-cuneiform-scri_e144f4688c')
ROCHESTER = ('https://www.sothebys.com/en/auctions/ecatalogue/2003/'
             'fine-books-and-manuscripts-including-americana-n07914/lot.42.html')


class Sale(NamedTuple):
    key: str
    url: str
    title: str
    issuer: str
    date: str
    lot: str
    sale: str


def christies(number, lot):
    return Sale('christies:'+number, 'https://www.christies.com/en/lot/lot-'+number,
                'Four Sumerian Clay Cuneiform Tablets', 'Christie’s', '2021-04-21', lot,
                'Antiquities, sale 19738')


SALES = {
    '27': christies('6312721', '27'),
    '28': christies('6312722', '28'),
    '94': Sale('artcurial:3851/94-a','https://www.artcurial.com/en/sales/3851/lots/94-a',
               'Petite tablette','Artcurial','2018-11-13','94',
               "Archéologie, Arts d'Orient & Art Précolombien, vente 3851"),
    '103': Sale('artemis:e144f4688c', ARTEMIS, 'Old Babylonian Clay Tablet - Dense Cuneiform Script',
                'Artemis Gallery', '2025-06-27', '103', 'Item 194837'),
}


class Item(NamedTuple):
    pid: str
    bid: str
    lot: str
    mvn: str
    amherst: str
    position: int = 0
    bdtns_item: int = 0

    @property
    def sale(self):
        return SALES[self.lot]

    @property
    def label(self):
        if self.position:
            return f"Christie's London 2021.04.21 Lot {self.lot} no. {self.bdtns_item}"
        if self.lot=='94':
            return 'Artcurial 2018.11.13 Lot 94 3851'
        return 'Artemis Gallery Lot 0103 #194837'

    @property
    def basis(self):
        if self.position:
            return 'Christie’s lot lists this BDTNS number, MVN 5 item and Amherst inventory together'
        if self.lot=='94':
            return 'BDTNS cites the same Artcurial sale, lot and catalogue URL'
        return 'Matching Artemis lot, item 194837 and year, with a period discrepancy'


# The first eight lines follow each gallery's stated left-to-right order.
# The BDTNS item number in the final column is a different numbering system.
ITEMS = (
    Item('P114464', '021030', '27', '244', '98',  1, 4),
    Item('P114432', '020999', '27', '212', '191', 2, 1),
    Item('P114456', '021022', '27', '236', '102', 3, 2),
    Item('P114473', '021039', '27', '253', '103', 4, 3),
    Item('P114466', '021032', '28', '246', '104', 1, 3),
    Item('P114470', '021036', '28', '250', '101', 2, 4),
    Item('P114463', '021029', '28', '243', '99',  3, 1),
    Item('P114465', '021031', '28', '245', '100', 4, 2),
    Item('P127994', '022588', '94', '', ''),
    Item('P114454', '021020', '103', '234', ''),
)
BY_BID = {a.bid:a for a in ITEMS}


def publication(item):
    s = item.sale
    return dict(key=s.key, url=s.url, title=s.title,
                citation=f'{s.issuer}, {s.sale}, {s.date}, lot {s.lot}, “{s.title}”')


def bind_auction(bid, ref):
    """Preserve the BDTNS label and original URL when linking a reviewed lot."""
    if (bid, ref.get('designation'), ref.get('year'), ref.get('type')) == (
            '034618', "Sotheby's 2003.06.20 N07914 L42 3", '2003', 'auction') and (
            ref.get('url') in (ROCHESTER,ROCHESTER.replace('https://','http://'))):
        if ref['url']!=ROCHESTER:
            ref['source_url'] = ref['url']
        title = 'Fine Books and Manuscripts including Americana'
        ref.update(key='sothebys:N07914/42',url=ROCHESTER,title=title,key_status='candidate',
                   citation='Sotheby’s, '+title+', sale N07914, New York, 20 June 2003, lot 42',
                   key_basis='Sotheby’s sale and lot page with date and place from BDTNS',
                   key_issues=['L42 3 does not securely identify catalogue item iii, described as Old Babylonian'],
                   key_evidence=dict(url=ROCHESTER,reference='Lot 42',scope='sale and lot only',
                                     checked='2026-12-27',
                                     note='The public page has no description. BDTNS reports the lot text.'))
        return
    if (bid, ref.get('designation'), ref.get('year'), ref.get('type')) == (
            '193917', 'Artcurial 2014.05.12 S. 2365 Lot 18', '2014', 'auction'):
        # The independent ePSD2 and catalogue check is in paris_babylone.
        url = 'https://www.artcurial.com/en/sales/2365/lots/18-a'
        if ref.get('url') and ref['url'] != url:
            ref['source_url'] = ref['url']
        title = 'Arts d’Orient et de l’Islam – Quatre collections privées'
        ref.update(key='artcurial:2365/18-a',title=title,url=url,key_status='candidate',
                   citation='Artcurial, '+title+', vente 2365, 12 May 2014, lot 18',
                   key_basis='P472718 ePSD2 sale number, date and lot match Artcurial. Object association uncertain.')
        return
    item = BY_BID.get(bid)
    if (item and ref.get('designation') == item.label and ref.get('type') == 'auction'
            and ref.get('year') == item.sale.date[:4]):
        pub = publication(item)
        if ref.get('url') and ref['url'] != pub['url']:
            ref['source_url'] = ref['url']
        ref.update(pub, key_status='candidate' if item.lot=='103' else 'confirmed', key_basis=item.basis)
        if item.lot=='103':
            ref['key_issues'] = ['Old Babylonian in the auction catalogue, Ur III in BDTNS']


def validate(item, catalogue, cdli):
    if (catalogue['source_id']!=item.pid or catalogue.get('status')!='confirmed'
            or catalogue.get('url')!=BDTNS+item.bid or cdli.get('id')!=int(item.pid[1:])):
        raise ValueError('Check BDTNS and CDLI assignment for '+item.pid)
    auction = [p for p in catalogue['publications'] if p.get('type')=='auction' and p['designation']==item.label]
    if len(auction)!=1 or auction[0].get('year')!=item.sale.date[:4]:
        raise ValueError('Check auction reference for '+item.pid)
    if item.amherst and catalogue['object'].get('museum_no') != '(=Amherst '+item.amherst+')':
        raise ValueError('Check Amherst inventory for '+item.pid)
    pub = (21545, item.mvn) if item.mvn else (35195, 'p. 27 5')
    designation = 'MVN 05 '+item.mvn if item.mvn else 'RA 73, p. 27 no. 5'
    if (not any((p['publication_id'],p.get('exact_reference'))==pub for p in cdli['publications'])
            or not any(p['designation']==designation for p in catalogue['publications'])):
        raise ValueError('Check edition concordance for '+item.pid)
    if item.lot=='94':
        atf = cdli.get('inscription',{}).get('atf','')
        if catalogue['object'].get('dimensions')!='26×22×11' or not all(
                cue in atf for cue in ('5(disz) sila3 kasz 3(disz)', 'lugal-dingir-mu sukkal',
                                       'szuszin{ki}-ta', '5(disz) sila3 zi3')):
            raise ValueError('Recheck Artcurial dimensions, opening and Susa itinerary')
    if item.lot=='103' and catalogue['details'].get('period')!='Ur III':
        raise ValueError('Check Artemis period discrepancy')


def evidence(item):
    s = item.sale
    pub = publication(item)
    reference = 'lot '+s.lot
    if item.position:
        reference += f', position {item.position} from left'
    if s.lot=='103':
        reference += ', item 194837'
    pub.update(designation=f'{s.issuer}, {s.sale}, {s.date}', reference=reference, type='auction',
               year=s.date[:4], key_status='confirmed', key_basis='auction house lot record')
    rights = 'Link to the auction catalogue. Reuse subject to the rights of the respective holders.'
    gallery = dict(kind='photo', url=s.url, credit=s.issuer, rights=rights,
                   url_basis='lot gallery', reference=reference, status='asserted')
    details = dict(checked=CHECKED, sale_date=s.date, lot=s.lot, bdtns_url=BDTNS+item.bid,
                   bdtns_designation=item.label)
    row = dict(source='edition_sales', source_id=item.pid, scope='historical', url=s.url,
               status='confirmed', basis=item.basis, publications=[pub],
               resources=[gallery], details=details)
    if item.position:
        details.update(sale_number='19738', catalogue_url='https://www.christies.com/en/auction/antiquities-28980/',
                       position_from_left=item.position, bdtns_item=item.bdtns_item,
                       lot_size=4, period='Third Dynasty of Ur', provenance='London art market, early 1980s',
                       sale_index=INDEX, sale_index_location='New York')
        row['object'] = dict(collection='Amherst collection (historical)', museum_no='Amherst '+item.amherst,
                             material='clay', provenience='Ĝirsu')
        row['identifiers'] = [dict(scheme='bdtns',value=item.bid,url=BDTNS+item.bid,
                                   basis='Christie’s literature list',status='asserted',scope='record')]
        row['publications'].append(dict(key='bdtns:B000522', type='cited_edition', designation='MVN 05 '+item.mvn,
                                        reference=item.mvn, year='1978', authors='Sollberger, E.',
                                        title='The Pinches Manuscript', url=s.url, key_status='confirmed',
                                        key_basis='title, series, author, date and item in the lot literature'))
        row['issues'] = [
            dict(kind='auction_numbering', detail='BDTNS item numbers differ from the stated gallery order.'),
            dict(kind='auction_location', detail='BDTNS uses London. The independent catalogue index lists '
                                                 'sale 19738 in New York. London is also in the provenance.'),
        ]
    elif s.lot=='94':
        details.update(sale_number='3851', catalogue_url='https://www.artcurial.com/en/sales/3851',
                       inscription_faces=2, translation_year='1976',
                       provenance='Sadi Barakat, Jerusalem, 24 March 1976. Former collection of Monsieur A.')
        row['basis'] += '. Dimensions agree with BDTNS. Opening quantities, messenger and Susa journey agree with CDLI.'
        row['object'] = dict(material='Argile crue', dimensions='26 x 22 11 mm.')
        row['resources'].append(dict(kind='translation',language='French',url=s.url,credit=s.issuer,
                                     rights=rights,reference='lot 94, translation dated 1976'))
        row['issues'] = [
            dict(kind='dimension_notation', detail='The auction omits a separator before 11. BDTNS gives 26×22×11.'),
            dict(kind='translation_difference', detail='The 1976 rendering and CDLI differ in names and quantities, '
                                                      'including the second grain quantity on obverse line 5.'),
        ]
    else:
        row['status']='candidate'
        gallery['status']='candidate'
        details.update(item_number='194837', period='Old Babylonian', period_range='ca. 2000 to 1600 BCE',
                       provenance='Reported Los Angeles gallery acquisition between the late 1990s and 2005')
        row['object'] = dict(material='clay', dimensions='1.2" W x 2" H (3 cm x 5.1 cm)',
                             preservation='Surface weathering, otherwise described as intact')
        row['issues'] = [dict(kind='period_conflict',detail='BDTNS describes an Ur III tablet. Artemis gives '
                                                            'Old Babylonian and supplies no matching edition number.')]
    return row


def build(bdtns, cdli):
    indexed = {r['url']:r for r in bdtns if r['url'].removeprefix(BDTNS) in BY_BID}
    ids = {int(i.pid[1:]) for i in ITEMS}
    raw = {r['id']:r for r in cdli if r['id'] in ids}
    rows = []
    for item in sorted(ITEMS,key=lambda t:t.pid):
        validate(item,indexed[BDTNS+item.bid],raw[int(item.pid[1:])])
        rows.append(evidence(item))
    return rows


def main():
    from ..common import ROOT, read, write
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdli',type=Path,required=True,help='CDLI API JSON Lines with inscription field')
    parser.add_argument('--bdtns',type=Path,default=ROOT/'evidence'/'bdtns.jsonl.gz')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence'/'edition_sales.jsonl.gz')
    args = parser.parse_args()
    print('Sale catalogue links', write(args.output, build(read(args.bdtns), read(args.cdli))))


if __name__ == '__main__':
    main()
