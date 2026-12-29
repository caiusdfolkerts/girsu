"""Reviewed Civil citations and source boundaries. No network or private PDFs."""
import unittest

from enrichment.acquire.civil import (
    KEY, assemble, check_cdli, checked_chapters, observation, page_url,
    printed_range, publications, review_issue, table, verify_file,
)
from enrichment.common import ROOT, encode, read


class CivilTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.anchors = table('civil_reviewed.tsv')
        cls.chapters = table('civil_chapters.tsv')
        cls.by_page = checked_chapters(cls.chapters)
        cls.by_id = {}
        for r in cls.anchors:
            cls.by_id.setdefault(r['source_id'], []).append(r)

    def test_edition_identity_and_uniqueness(self):
        r = self.by_id['P108555'][0]
        pub = dict(key=r['cdli_key'], reference=r['cdli_reference'], link_id=int(r['cdli_link_id']),
                   designation=r['cdli_designation'])
        row = dict(source_id='P108555', object={'museum_no':r['cdli_museum']}, publications=[pub])
        check_cdli([r], [row])
        for bad in (dict(row, source_id='P108556'), dict(row, object={'museum_no':'BM 017760'}),
                    dict(row, publications=[dict(pub, reference='pl. 42')]),
                    dict(row, publications=[dict(pub, link_id=0)])):
            with self.assertRaises(ValueError):
                check_cdli([r], [bad])
        with self.assertRaises(ValueError):
            check_cdli([r], [row, dict(row, source_id='P108556')])

    def test_page_checks_fail_on_bad_headers_and_wrong_pages(self):
        with self.assertRaises(ValueError):
            checked_chapters(self.chapters, {1:'A different article'})
        r = self.by_id['P108555'][0]
        with self.assertRaises(ValueError):
            observation(r, self.by_page[159], {159:'BM 17760'})
        with self.assertRaises(ValueError):
            observation(dict(r, pages='159-165'), self.by_page[159])
        with self.assertRaises(ValueError):
            observation(dict(r, original_page='262'), self.by_page[159])
        with self.assertRaises(ValueError):
            verify_file(ROOT/'acquire/civil_reviewed.tsv', 'wrong')
        for value in ('0','12-11','80b','1, 2'):
            with self.assertRaises(ValueError):
                printed_range(value)

    def test_independent_publication_locators(self):
        r = self.by_id['P108555'][1]
        q = observation(r, self.by_page[162])
        old, reprint = publications(self.by_page[162], [q])
        self.assertEqual((old['key'],old['status']), ('bdtns:B000870', 'asserted'))
        self.assertEqual(old['pages'], '259–264')
        self.assertNotIn('p. 262', old['reference'])
        self.assertEqual(reprint['key'], KEY)
        self.assertEqual(reprint['original_key'], old['key'])
        self.assertIn('pp. 162–163', reprint['reference'])
        self.assertEqual(reprint['url'], page_url(162))
        self.assertTrue(review_issue(r['review'])['url'].endswith('#page=47'))

    def test_direct_original_and_reprint_differ(self):
        r = next(x for x in self.anchors if x['pages']=='324')
        q = observation(r, self.by_page[324])
        old, reprint = publications(self.by_page[324], [q])
        self.assertEqual(old['status'], 'confirmed')
        self.assertEqual(old['key'], 'ocb:KEI00098103')
        self.assertTrue(old['reference'].startswith('p. 3 '))
        self.assertTrue(old['url'].endswith('#page=11'))
        self.assertTrue(reprint['url'].endswith('#page=338'))
        self.assertIn('p. 324', reprint['reference'])

    def test_split_mark_never_merges_p_ids(self):
        a,b = [self.by_id[pid][0] for pid in ('P110245','P110248')]
        self.assertNotEqual(a['cdli_museum'], b['cdli_museum'])
        self.assertEqual(a['item'], b['item'])
        for r in (a,b):
            c = self.by_page[655]
            q = observation(r,c)
            self.assertEqual(q['status'], 'candidate')
            self.assertEqual(review_issue(r['review'])['kind'], 'edition_inventory_conflict')
            for pub in publications(c,[q]):
                self.assertEqual(pub['status'], 'candidate')
                self.assertEqual(pub['key_status'], 'candidate')

    def test_rebuild_from_scoped_cdli(self):
        out = list(assemble(self.anchors, self.chapters, read(ROOT/'evidence/cdli.jsonl.gz')))
        self.assertEqual([encode(r) for r in out],
                         [encode(r) for r in read(ROOT/'evidence/civil.jsonl.gz')])
        self.assertEqual([r['source_id'] for r in out], sorted(self.by_id))
        refs = [ref for row in out for ref in row['details']['observations']]
        self.assertEqual(len(refs), len(self.anchors))
        self.assertEqual(sum('original' in ref for ref in refs), 20)
        self.assertEqual({q['chapter'] for q in refs}, {c['chapter'] for c in self.chapters})
        self.assertEqual({r['source_id'] for r in out if r['status']=='candidate'},
                         {'P110245', 'P110248', 'P110427', 'P406371', 'P502083'})


if __name__ == '__main__':
    unittest.main()
