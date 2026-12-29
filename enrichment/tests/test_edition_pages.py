"""Reviewed scan evidence, no network requests."""
import tempfile
import unittest
from pathlib import Path

from enrichment.acquire.edition_pages import TABLE, anchors, build, checked_pages, entries, evidence
from enrichment.common import ROOT, read, write


class EditionPagesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r['source_id']:r for r in build(read(ROOT/'evidence'/'cdli.jsonl.gz'))}

    def test_exact_pages_and_reproducibility(self):
        self.assertEqual(len(self.rows),21)
        pages = {p for r in self.rows.values() for p in r['details']['pages']}
        self.assertEqual(pages,set(range(65,75)))
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)/'edition_pages.gz'
            write(out,self.rows.values())
            self.assertEqual(list(read(out)),list(read(ROOT/'evidence'/'edition_pages.jsonl.gz')))
        for page in ('64','75','68–67','66–69–70'):
            with self.assertRaises(ValueError):
                checked_pages(page)
        with self.assertRaises(ValueError):
            anchors(list(entries()),[])
        with self.assertRaises(ValueError):
            build([],TABLE)
        with self.assertRaises(ValueError):
            evidence(dict(next(entries()),translated='67'))

    def test_no_physical_merge_or_invented_measures(self):
        row = self.rows['P110631']
        self.assertEqual(row['status'],'candidate')
        self.assertEqual(row['issues'][0]['kind'],'publication_text_conflict')
        self.assertNotIn('resources',row)
        self.assertEqual(self.rows['P110661']['details']['cdli_key'],'cdli:1648545')
        self.assertEqual(self.rows['P128363']['details']['cdli_reference'],'66 03')
        for pid in ('P110631','P110661','P128363'):
            self.assertNotIn('object',self.rows[pid])
            self.assertNotIn('relations',self.rows[pid])
            self.assertIn('cross_check',self.rows[pid]['details'])

    def test_distinct_seal_and_tablet(self):
        self.assertEqual(self.rows['P128377']['relations'][0]['target'],'P128387')
        self.assertEqual(self.rows['P128387']['relations'][0]['target'],'P128377')
        self.assertEqual(self.rows['P128387']['details']['pages'],[72,73])
        self.assertTrue(all(r['kind']=='edition_scan' for r in self.rows['P128387']['resources']))
        self.assertTrue(self.rows['P128379']['url'].endswith('#page=80'))
        self.assertIn('note 1',self.rows['P128379']['publications'][0]['reference'])
        self.assertEqual(self.rows['P128375']['issues'][0]['kind'],'multiple_seal_legends')

    def test_french_translation_only_where_printed(self):
        self.assertEqual([r['printed_page']for r in self.rows['P128378']['resources']
                          if r['kind']=='translation'],[74])
        self.assertTrue(all(r['kind']=='edition_scan' for r in self.rows['P128379']['resources']))
        self.assertFalse(any(x.get('kind')=='hand_copy' for r in self.rows.values()
                             for x in r.get('resources',())))


if __name__ == '__main__':
    unittest.main()
