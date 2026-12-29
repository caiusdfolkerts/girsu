"""Printed OIP 104 sale references, other mentions and source differences."""
from copy import deepcopy
import unittest

from enrichment.acquire.bdtns_verified import oip_sales, verify_numbered_work
from enrichment.acquire.edition_oip104 import KEY, build, scan
from enrichment.common import ROOT, read
from enrichment.publications import extra_citations


class Oip104Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = list(read(ROOT/'evidence'/'edition_oip104.jsonl.gz'))
        cls.rows = {r['source_id']:r for r in rows}
        cls.records = [r for r in read(ROOT/'evidence'/'cdli.jsonl.gz') if r['source_id'] in cls.rows]

    def test_exact_export(self):
        rows = build(self.records)
        self.assertEqual(rows,list(self.rows.values()))
        self.assertEqual(len(rows),21)
        self.assertEqual(len(oip_sales()),15)
        self.assertEqual(sum(len(r['details']['locations']) for r in rows),163)
        self.assertEqual(sum(len(r['publications']) for r in rows),23)
        for row in rows:
            pub = row['publications'][0]
            self.assertEqual(pub['key'],KEY)
            self.assertEqual(pub['year'],'1991')
            self.assertTrue(pub['imprint_url'].endswith('#page=4'))
            self.assertTrue(pub['rights'])
            self.assertTrue(all(x['url']==scan(x['page']) for x in row['details']['locations']))
        self.assertTrue(scan(191).endswith('#page=209'))
        with self.assertRaises(ValueError):
            scan(297)

    def test_digital_locations_and_group_references(self):
        for row in self.rows.values():
            links = {r["url"] for r in extra_citations(row)}
            links.add(row["publications"][0]["url"])
            self.assertEqual(links, {x["url"] for x in row["details"]["locations"]})
        pages = {r["reference"]:r for r in extra_citations(self.rows["P111545"])}
        self.assertEqual(pages["p. 210"]["scope"], "group_reference")
        self.assertEqual(pages["p. 210"]["reference_scope"], "nos. 247–330")
        self.assertEqual(pages["p. 195"]["scope"], "record")
        self.assertEqual(pages["p. 196"]["url"], scan(196))
        self.assertEqual(pages["p. 273"]["type"], "table")
        self.assertEqual(next(extra_citations(self.rows["P111154"]))["url"], scan(54))

    def test_anchors_and_scopes(self):
        with self.assertRaises(ValueError):
            build(self.records[:-1])
        extra = dict(source_id='P123456',object=dict(museum_no='BM 15464'))
        with self.assertRaises(ValueError):
            build(self.records+[extra])
        for link in (276978829,276978830):
            records = deepcopy(self.records)
            row = next(r for r in records if r['source_id']=='P110949')
            row['publications']=[p for p in row['publications'] if p.get('link_id')!=link]
            with self.assertRaises(ValueError):
                build(records)
        self.assertEqual(self.rows['P111545']['publications'][1]['key'],'badw:009605842')
        self.assertNotIn('number',self.rows['P111154']['details'])
        self.assertNotIn('object',self.rows['P111154'])
        self.assertEqual(self.rows['P111154']['publications'][0]['reference'],'pp. 34, 54 (ITT 3, 5258:2)')
        self.assertEqual(self.rows['P129981']['object']['museum_no'],'BM 15464')

    def test_source_disagreements(self):
        self.assertEqual(self.rows['P142554']['object']['period'],'Sargonic')
        self.assertEqual(self.rows['P142554']['issues'][0]['kind'],'period_conflict')
        self.assertEqual(self.rows['P142553']['object']['provenience'],'Nippur(?)')
        self.assertEqual(len(self.rows['P142556']['issues']),2)
        self.assertEqual(self.rows['P110953']['details']['envelope']['sealing']['status'],'candidate')
        self.assertFalse(self.rows['P129981']['details']['date_formula']['present'])
        self.assertNotIn('dimensions',self.rows['P111545']['object'])

    def test_sale_and_work_checks_are_separate(self):
        citation = next(r['citation'] for r in read(ROOT/'evidence'/'bdtns_works.jsonl.gz')
                        if r['key']==KEY)
        obj = dict(key=KEY,key_status='candidate',key_basis='author, volume',year='1989',key_year='1991',
                   authors='Gelb, I.J., Steinkeller, P., Whiting, R.',citation=citation,
                   key_issues=['year differs from bibliography'])
        for locator,hit in oip_sales().items():
            ref = dict(obj,reference=locator,designation='OIP 104, '+locator)
            out = verify_numbered_work(hit['source_id'],ref)
            self.assertEqual(out['key_status'],'confirmed')
            self.assertEqual(out['year'],'1989')
            self.assertEqual(out['key_evidence']['source_differences'],obj['key_issues'])
            self.assertEqual(ref['key_status'],'candidate')
            self.assertEqual(verify_numbered_work('P100001',ref),ref)
            for field,value in [('reference',locator+'a'),('authors','Gelb'),('year','1988'),
                                ('designation','OIP 105, '+locator),('citation',citation+' x'),
                                ('key_issues',obj['key_issues']+['out of range'])]:
                other = dict(ref,**{field:value})
                self.assertEqual(verify_numbered_work(hit['source_id'],other),other)
