"""Reproducible checks for three article indexes, with no network calls."""
import unittest

from enrichment.acquire.aula_orientalis import FELIU, MANDER, MOLINA, build, page_url, pages, verify_anchor
from enrichment.common import ROOT, read


class AulaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r['source_id']:r for r in build(read(ROOT/'evidence'/'cdli.jsonl.gz'))}

    def test_rebuild_coverage(self):
        rr = list(self.rows.values())
        self.assertEqual(rr,list(read(ROOT/'evidence'/'aula_orientalis.jsonl.gz')))
        self.assertEqual(len(rr),80)
        self.assertEqual(sum(r['status']=='candidate' for r in rr),2)
        self.assertEqual(sum('object' in r for r in rr),48)
        self.assertEqual(sum('printed_dimensions' in r['details'] for r in rr),45)
        self.assertEqual(sum('incomplete_dimensions' in r['details'] for r in rr),5)
        self.assertEqual(sum(any(x['kind']=='translation' for x in r.get('resources',[])) for r in rr),59)

    def test_santiago_tablets_and_envelopes(self):
        for pid,figure in [('P100882',2),('P100891',3)]:
            row = self.rows[pid]
            parts = row['details']['parts']
            self.assertEqual([x['part']for x in parts],['tablet','envelope'])
            self.assertIn('unit unstated',row['object']['dimensions'])
            prev = row['details']['previous_edition']
            self.assertEqual(prev['figure_in_pinches'],figure)
            self.assertNotEqual(prev['figure_cited_by_molina'],figure)
            self.assertEqual(prev['scope'],'envelope only')
            self.assertEqual(row['resources'][1]['coverage'],'tablet')
            self.assertEqual(row['resources'][2]['printed_page'],91+figure)

    def test_index_and_edition_number_are_separate(self):
        first, second = self.rows['P145468'],self.rows['P131169']
        self.assertEqual(first['details']['article_index']['edition_number'],18)
        self.assertEqual(second['details']['article_index']['edition_number'],17)
        self.assertIn('T.17',first['publications'][0]['reference'])
        self.assertIn('T.18',second['publications'][0]['reference'])
        self.assertEqual(second['details']['heading_page'],205)
        self.assertEqual(first['details']['cdli_reference'],second['details']['cdli_reference'])
        self.assertNotEqual(first['details']['cdli_link_id'],second['details']['cdli_link_id'])
        self.assertIn('26',second['issues'][-1]['detail'])
        self.assertEqual(second['details']['heading_date'],'25/VI/-')

    def test_campalans_measurements_and_seal_targets(self):
        row = self.rows['P109922']
        self.assertEqual(row['details']['printed_bdtns'],'000920')
        self.assertEqual(row['publications'][0]['key'],'bdtns:B006687')
        envelope,tablet = row['details']['parts']
        self.assertEqual(envelope['dimensions'],'67 × 52 × 35')
        self.assertTrue(envelope['sealed'])
        self.assertFalse(tablet['sealed'])
        self.assertEqual(tablet['reverse_attached_to'],'envelope')
        self.assertEqual([x['printed_page']for x in row['resources']],[87,92,93,93,93])
        self.assertEqual(row['resources'][-1]['url'],page_url(FELIU,93))
        self.assertEqual(row['resources'][-1]['face'],'obverse')
        refs = {r['target']:r['status'] for r in row['relations'] if r['kind']=='same_seal'}
        self.assertEqual(refs,{'P104943':'asserted','P135896':'asserted'})
        for pid in refs:
            self.assertNotIn('resources',self.rows[pid])
            self.assertEqual(self.rows[pid]['publications'][0]['type'],'seal comparison')

    def test_historical_accession_report_is_scoped(self):
        mentions = [r for r in self.rows.values() if 'register_report' in r['details']]
        self.assertEqual(len(mentions),14)
        conflicts = [r['source_id']for r in mentions if r.get('issues')]
        self.assertEqual(conflicts,['P109896','P109899'])
        self.assertIn('A 32057–32059',self.rows['P109896']['issues'][0]['detail'])
        for r in mentions:
            self.assertEqual(r['details']['register_report']['reported_by'],'Andrew Dix')
            if r['source_id']!='P109922':
                self.assertNotIn('object',r)
                self.assertNotIn('resources',r)

    def test_pages_measures_and_boundaries(self):
        self.assertEqual(self.rows['P200603']['details']['heading_page'],207)
        self.assertEqual(self.rows['P200603']['details']['transliteration_pages'],[208])
        self.assertEqual(self.rows['P145468']['object']['dimensions'],'3.2 × 2.3 cm')
        self.assertIn('x+',self.rows['P145484']['object']['dimensions'])
        self.assertEqual(self.rows['P143060']['details']['printed_label'],'D’Agostino MVN 20 127')
        self.assertEqual(self.rows['P207994']['publications'][0]['type'],'mention')
        for pid in ('P207563','P316353'):
            self.assertEqual(self.rows[pid]['status'],'candidate')
            self.assertNotIn('resources',self.rows[pid])
        self.assertTrue(page_url(MOLINA,89).endswith('#page=3'))
        self.assertTrue(page_url(MANDER,205).endswith('#page=13'))
        for p in (192,248):
            with self.assertRaises(ValueError):
                page_url(MANDER,p)
        for span in ('195','200–199','205–209','242'):
            with self.assertRaises(ValueError):
                pages(span)
        with self.assertRaises(ValueError):
            verify_anchor({'source_id':'P100882'},'cdli:12267','p. 89 3')


if __name__ == '__main__':
    unittest.main()
