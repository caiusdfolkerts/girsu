"""Sale record checks use only the reviewed table and local source observations."""
import unittest

from enrichment.acquire.edition_sales import BDTNS, ITEMS, ROCHESTER, bind_auction, evidence, validate


class SaleCatalogueTests(unittest.TestCase):
    def test_explicit_inventory_orders(self):
        for lot, marks in [('27', ['98','191','102','103']), ('28', ['104','101','99','100'])]:
            items = [i for i in ITEMS if i.lot==lot]
            self.assertEqual([i.position for i in items], [1,2,3,4])
            self.assertEqual([i.amherst for i in items],marks)
            self.assertEqual(sorted(i.bdtns_item for i in items), [1,2,3,4])
            for i in items:
                row = evidence(i)
                self.assertEqual(row['identifiers'][0]['value'], i.bid)
                self.assertNotEqual(row['details']['position_from_left'],row['details']['bdtns_item'])
                self.assertNotIn('dimensions',row['object'])
                self.assertEqual(row['publications'][1]['reference'],i.mvn)

    def test_source_reference_is_preserved(self):
        for i in ITEMS:
            pub = dict(type='auction',year=i.sale.date[:4],designation=i.label,url='https://example.org/lot')
            bind_auction('000000',pub)
            self.assertNotIn('key',pub)
            bind_auction(i.bid,pub)
            self.assertEqual((pub['key'],pub['url']), (i.sale.key,i.sale.url))
            self.assertEqual(pub['source_url'],'https://example.org/lot')
            self.assertEqual(pub['designation'],i.label)

    def test_reject_switched_inventory(self):
        i = ITEMS[0]
        record = dict(url=BDTNS+i.bid, status='confirmed', source_id=i.pid, object=dict(museum_no='(=Amherst 98)'),
                      publications=[dict(type='auction',designation=i.label,year='2021'),
                                    dict(designation='MVN 05 244')])
        cdli = dict(id=int(i.pid[1:]),publications=[dict(publication_id=21545,exact_reference='244')])
        validate(i,record,cdli)
        record['object']['museum_no']='(=Amherst 191)'
        with self.assertRaisesRegex(ValueError,'Amherst inventory'):
            validate(i,record,cdli)

    def test_rochester_lot_scope(self):
        pub = dict(type='auction',year='2003',designation="Sotheby's 2003.06.20 N07914 L42 3",
                   url=ROCHESTER.replace('https://','http://'))
        bind_auction('034601',pub)
        self.assertNotIn('key',pub)
        bind_auction('034618',pub)
        self.assertEqual((pub['key'],pub['key_status']),('sothebys:N07914/42','candidate'))
        self.assertEqual(pub['url'],ROCHESTER)
        self.assertTrue(pub['source_url'].startswith('http://'))
        self.assertEqual(pub['key_evidence']['scope'],'sale and lot only')
        self.assertIn('Old Babylonian',pub['key_issues'][0])

    def test_unverified_period_and_translation_disagreement(self):
        rows = {i.pid:evidence(i) for i in ITEMS}
        artemis = rows['P114454']
        self.assertEqual(artemis['status'], 'candidate')
        self.assertEqual(artemis['issues'][0]['kind'], 'period_conflict')
        artcurial = rows['P127994']
        self.assertEqual(artcurial['object']['dimensions'],'26 x 22 11 mm.')
        self.assertEqual(artcurial['resources'][1]['kind'],'translation')
        self.assertEqual({q['kind'] for q in artcurial['issues']},{'dimension_notation','translation_difference'})
