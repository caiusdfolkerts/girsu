"""Scope of the Molina catalogue and Civil p. 66 n. 10."""
from copy import deepcopy
import unittest

from enrichment.acquire.aula_orientalis_bm import LETTERS, build, page_url
from enrichment.common import ROOT, read


class AuOrBritishMuseumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r['source_id']:r for r in build(read(ROOT/'evidence'/'cdli.jsonl.gz'))}
        cls.cdli = [r for r in read(ROOT/'evidence'/'cdli.jsonl.gz') if r['source_id'] in cls.rows]

    def test_exact_export(self):
        rows = list(self.rows.values())
        self.assertEqual(rows,list(read(ROOT/'evidence'/'aula_orientalis_bm.jsonl.gz')))
        self.assertEqual(len(rows),102)
        self.assertEqual(sum('resources' in r for r in rows),21)
        self.assertEqual(sum(r['details'].get('seal_reported',False) for r in rows),14)
        self.assertEqual(sum('date_label' in r['details'] for r in rows),9)
        self.assertEqual(sum('number' in r['details'] for r in rows),39)
        self.assertEqual(sum(len(r['publications'])-1 for r in rows),107)

    def test_scans_repeat_one_page_and_stop_early(self):
        self.assertTrue(page_url(219).endswith('#page=5'))
        self.assertTrue(page_url(220).endswith('#page=7'))
        self.assertTrue(page_url(223).endswith('#page=10'))
        self.assertEqual(self.rows['P145585']['details']['duplicate_scan_leaf'],LETTERS+'#page=6')
        self.assertEqual(self.rows['P145596']['resources'][0]['url'],page_url(222))
        with self.assertRaises(ValueError):
            page_url(224)
        for row in self.rows.values():
            if row['details'].get('number',0)>22:
                self.assertEqual(row['url'],page_url(217))
                self.assertNotIn('resources',row)
                self.assertNotIn('formats',row['publications'][0])
                self.assertEqual(row['issues'][0]['kind'],'incomplete_scan')

    def test_cited_editions_are_indirect(self):
        row = self.rows['P129868']
        self.assertEqual(row['details']['printed_mark'],'BM 14745')
        self.assertEqual(row['publications'][0]['type'],'cataloguing')
        self.assertEqual([x['designation'] for x in row['publications'][1:]],['TCS 1 165','SNAT 107','LEM 88'])
        self.assertTrue(all(x['cited_by']=='bdtns:B000857' and x['status']=='asserted'
                            for x in row['publications'][1:]))
        self.assertEqual(self.rows['P145609']['details']['date_label'],'Š42 / AS6')
        self.assertNotIn('seal_reported',self.rows['P145609']['details'])
        self.assertTrue(self.rows['P145618']['details']['seal_reported'])
        self.assertIn('p. 215 n. 1',self.rows['P145688']['publications'][0]['reference'])

    def test_civil_page_is_not_an_item_label(self):
        row = self.rows['P102623']
        self.assertEqual(row['details']['printed_citation'],'ASJ 17 229')
        self.assertFalse(row['details']['printed_item_number'])
        self.assertEqual(row['details']['cdli_reference'],'p. 229 118')
        self.assertEqual(row['publications'][0]['reference'],'p. 66 n. 10')
        rec = next(r for r in read(ROOT/'evidence'/'bdtns.jsonl.gz') if r['source_id']=='P102623')
        self.assertIn(('bdtns:B007553','p. 66 n. 10'),[(p.get('key'),p.get('reference'))
                                                    for p in rec['publications']])
        with self.assertRaises(ValueError):
            build(self.cdli+[dict(source_id='P123456',publications=[dict(key='cdli:10142',reference='p. 229 117')])])

    def test_no_inherited_inventory_match_or_changed_reference(self):
        with self.assertRaises(ValueError):
            build(self.cdli+[dict(source_id='P123456',object=dict(museum_no='BM 014745'))])
        rows = deepcopy(self.cdli)
        target = next(r for r in rows if r['source_id']=='P145596')
        next(p for p in target['publications'] if p['key']=='cdli:51936')['reference']='p. 222 16'
        with self.assertRaises(ValueError):
            build(rows)
