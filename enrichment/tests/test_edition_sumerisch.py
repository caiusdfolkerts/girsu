"""Printed section and page checks for the three volumes of Sumerisch."""
from copy import deepcopy
import unittest

from enrichment.acquire.edition_sumerisch import KEY, TEXTS, build, page_url
from enrichment.common import ROOT, read


class SumerischTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wanted = {v[0] for v in TEXTS.values()}
        cls.records = [r for r in read(ROOT/'evidence'/'cdli.jsonl.gz') if r['source_id'] in wanted]
        cls.rows = {r['source_id']:r for r in build(cls.records)}

    def test_exact_coverage(self):
        rows = list(self.rows.values())
        self.assertEqual(rows,list(read(ROOT/'evidence'/'edition_sumerisch.jsonl.gz')))
        self.assertEqual(len(rows),6)
        self.assertEqual([r['source_id'] for r in rows],sorted(self.rows))
        self.assertEqual(sum('dimensions' in r['object'] for r in rows),5)
        self.assertEqual(sum(len(r['details']['grammar']) for r in rows),28)
        self.assertEqual(sum(len(r['publications']) for r in rows),30)
        for row in rows:
            self.assertEqual([p['key'] for p in row['publications'][:3]],[KEY[2],KEY[3],KEY[1]])
            self.assertEqual(row['identifiers'][0]['value'],row['details']['printed_bdtns'])
            self.assertEqual(row['source_id'],row['details']['printed_p_id'])
            self.assertTrue(all(x['credit'] and x['rights'] for x in row['resources']))

    def test_numbered_edition_anchors_required(self):
        for field in ('museum','bdtns','prior'):
            rows = deepcopy(self.records)
            row = next(r for r in rows if r['source_id']=='P145700')
            if field=='museum':
                row['object']['museum_no']='MAH 16278'
            elif field=='bdtns':
                row['identifiers']=[]
            else:
                row['publications']=[p for p in row['publications'] if p.get('link_id')!=276797397]
            with self.assertRaises(ValueError):
                build(rows)
        with self.assertRaises(ValueError):
            build(self.records[:-1])

    def test_two_parts_and_one_measurement(self):
        row = self.rows['P145700']
        self.assertEqual([(p['part'],p['inventory']) for p in row['details']['parts']],
                         [('tablet','MAH 16278'),('envelope','L 866')])
        self.assertEqual(row['details']['measurement_scope'],'part not specified')
        self.assertTrue(all('dimensions' not in p for p in row['details']['parts']))
        photos = [x for x in row['resources'] if x['kind']=='photo']
        self.assertEqual([(x['scope'],x['component']) for x in photos],
                         [('component','tablet'),('component','envelope')])
        self.assertEqual([x['credit'] for x in photos],['CDLI (P145700)','Genouillac, ITT 2, 866, pl. II'])
        self.assertTrue(all(x['url']==page_url(2,260) for x in photos))
        self.assertIn('d%27Istria_',row['url'])
        self.assertTrue(row['url'].endswith('#page=82'))
        self.assertEqual([x['printed_page'] for x in row['resources'] if x['kind']=='transliteration'],[365])

    def test_line_conflicts_and_multiple_locations(self):
        a,b = self.rows['P145702'],self.rows['P129868']
        self.assertEqual([r['issues'][0]['kind'] for r in (a,b)],['publication_line_conflict']*2)
        self.assertIn('p. 145 (9)',a['publications'][2]['reference'])
        self.assertEqual(b['details']['grammar'][-1]['lines'],'11, 9, 9')
        self.assertIn('11+',self.rows['P145700']['publications'][2]['reference'])
        self.assertEqual(self.rows['P145596']['object']['dimensions'],'4,8 × 4,2 × 1,9 cm')
        self.assertEqual([x['printed_page'] for x in self.rows['P145596']['resources']
                          if x['kind']=='transliteration'],[365,366])

    def test_court_documents(self):
        a,b = self.rows['P128443'],self.rows['P110613']
        self.assertNotIn('dimensions',a['object'])
        self.assertEqual(a['details']['dating']['status'],'candidate')
        self.assertEqual([x['printed_page'] for x in a['resources'] if x['kind']=='translation'],[401,402])
        self.assertEqual(b['details']['measurement_scope'],'axis not specified')
        self.assertTrue(b['resources'][-1]['url'].endswith('#page=86'))
        self.assertEqual(b['publications'][-1]['key_status'],'candidate')
        self.assertEqual(b['publications'][-1]['key_evidence']['binding'],'unspecified by citing work')
        with self.assertRaises(ValueError):
            page_url(3,316)
