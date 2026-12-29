"""Source and scope checks for Garcia Ventura 2012."""
from collections import Counter
import unittest

from enrichment.acquire.textiles import check, observation, page, rows
from enrichment.common import ROOT


class TextilesTests(unittest.TestCase):
    def test_scoped_replay(self):
        found = list(rows(ROOT / 'evidence'))
        self.assertEqual(len(found), 23)
        self.assertEqual(sum('girsu_month_heading' in r['details'] for r in found), 16)
        self.assertEqual(Counter(p['type'] for r in found for p in r['publications']),
                         dict(mention=40, translation=10, discussion=2, edition=1))
        # CDLI reuses date-table 769 for XI and intercalary XI. Its shared
        # note cannot establish disagreement with the printed heading.
        self.assertFalse(any(r.get('issues') for r in found))

    def test_month_and_year_lists_are_mentions(self):
        self.assertTrue(page(131).endswith('#page=157'))
        self.assertEqual(observation('P132175')['details']['girsu_month_heading'], 'XI')
        self.assertEqual(observation('P205799')['details']['girsu_month_heading'], 'intercalary XI')
        row = observation('P132553')
        self.assertEqual(row['details']['year_name_headings'], ['Šulgi 44', 'Ibbi-Suen 3'])
        self.assertNotIn('heading_date', row['details'])
        self.assertNotIn('resources', row)
        self.assertTrue(all(p['type'] == 'mention' for p in row['publications']))

    def test_specific_parts_and_coverage(self):
        seal = observation('P132202')
        self.assertIn('unopened', seal['details']['envelope_note'])
        self.assertEqual([r['url'] for r in seal['resources']], [page(146), page(147)])
        self.assertTrue(all(r['scope'] == 'seal legend only' and r['kind'] == 'translation'
                            for r in seal['resources']))
        self.assertNotIn('envelope_note', observation('P132175')['details'])
        self.assertNotIn('relations', observation('P132692'))
        edition = observation('P206124')
        self.assertTrue(page(167).endswith('#page=193'))
        self.assertEqual({(r['url'], r['scope'], r['kind']) for r in edition['resources']},
                         {(page(n), part, kind) for n, part in ((167, 'envelope'), (168, 'tablet'))
                          for kind in ('translation', 'transliteration')})

    def test_join_needs_the_entire_cdli_reference(self):
        pid = 'P132161'
        pub = dict(key='cdli:39298', reference='2547 + 2625', type='primary')
        row = dict(source_id=pid, status='confirmed', publications=[pub],
                   identifiers=[dict(scheme='bdtns', value='043339')])
        self.assertEqual(check([row], 'cdli', [pid]), {pid: row})
        for records in ([dict(row, publications=[dict(pub, reference='2547')])],
                        [row, dict(row, source_id='P132162')], [dict(row, identifiers=[])]):
            with self.assertRaises(ValueError):
                check(records, 'cdli', [pid])
