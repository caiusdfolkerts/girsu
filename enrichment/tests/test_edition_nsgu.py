"""Checks on the NSGU page and publication mappings."""
from collections import Counter
import unittest

from enrichment.acquire.edition_nsgu import ROOT, build, read, scan


class NSGU(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = build(read(ROOT/'evidence'/'cdli.jsonl.gz'))
        cls.by_pid = {r['source_id']:r for r in cls.rows}

    def test_release(self):
        self.assertEqual(self.rows,list(read(ROOT/'evidence'/'edition_nsgu.jsonl.gz')))
        self.assertEqual(len(self.by_pid),349)
        self.assertEqual(Counter(r['status'] for r in self.rows),{'confirmed':346,'candidate':3})
        self.assertEqual(sum(len(r['details'].get('mentions',[])) for r in self.rows),228)
        pubs = [p for r in self.rows for p in r.get('publications',[])]
        self.assertEqual(len(pubs),1204)
        self.assertEqual(sum(p['type']=='edition' for p in pubs),192)
        self.assertEqual(sum(p['type']=='correction' for p in pubs),36)
        self.assertEqual(sum('cited_at' in p and p['type']=='citation' for p in pubs),198)
        self.assertEqual(sum('key' not in p for p in pubs),5)
        dossin = [p for p in pubs if p.get('authors') == 'Dossin, Georges']
        self.assertEqual(len(dossin), 4)
        self.assertEqual(len({p['key'] for p in dossin}), 2)
        self.assertEqual({(p['pages'], p['reference']) for p in dossin},
                         {('145-159', 'p. 146 f.'), ('113-124', 'p. 119')})
        self.assertEqual(sum(p.get('key_status')=='candidate' for p in pubs),1)

    def test_copy_and_text_page_links(self):
        copies = [(r['source_id'],x) for r in self.rows for x in r.get('resources',[]) if x['kind']=='hand_copy']
        self.assertEqual((len(copies),len({p for p,x in copies})),(163,160))
        self.assertTrue(all(x['url'].endswith('#page='+str(178+x['plate'])) for p,x in copies))
        self.assertEqual([(p,x['plate']) for p,x in copies if p in ('P200633','P111411')],
                         [('P111411',14),('P200633',15)])
        self.assertEqual(self.by_pid['P200633']['details']['plate_pointers'][0]['plate'],14)
        self.assertTrue(scan(1,102).endswith('#page=114'))
        self.assertTrue(scan(2,215).endswith('#page=221'))
        self.assertTrue(scan(3,9).endswith('#page=8'))
        link, = self.by_pid['P113301']['resources']
        self.assertEqual((link['kind'],link['scope']),('translation_excerpt','excerpt'))
        self.assertIn('Lines 1–5, passage communicated by E. Sollberger',link['coverage'])
        self.assertEqual({x['kind'] for x in self.by_pid['P142552']['resources']},{'translation','transliteration'})
        self.assertEqual([x['page'] for x in self.by_pid['P108523']['details']['mentions']],['65 with n. 5','54'])

    def test_ng2_competing_anchors(self):
        for n,right,other in [(46,'P111307','P111305'),(200,'P110250','P110019')]:
            row = self.by_pid[right]
            self.assertEqual(row['details']['number'],n)
            self.assertEqual(row['details']['ng2_link']['source_id'],other)
            self.assertEqual(self.by_pid[other]['issues'][0]['target'],right)
        for pid in ('P111305','P110019','P502343'):
            self.assertEqual(self.by_pid[pid]['status'],'candidate')
            self.assertNotIn('publications',self.by_pid[pid])
            self.assertNotIn('resources',self.by_pid[pid])
        self.assertEqual(self.by_pid['P133621']['details']['historical_museum_no']['value'],'L 9009')
        self.assertEqual(self.by_pid['P502343']['relations'][0]['target'],'P133621')

    def test_quotation_extents(self):
        for pid,last in [('P111261','1–3'),('P142180','1–8'),('P142552','1–6')]:
            links = self.by_pid[pid]['resources']
            self.assertEqual({x['kind'] for x in links},{'translation','transliteration'})
            self.assertTrue(all(x['scope']=='quotation' and 'rev. '+last in x['coverage'] for x in links))
        self.assertEqual({x['kind'] for x in self.by_pid['P332629']['resources']},
                         {'translation_excerpt','transliteration_excerpt'})

    def test_plate_numbering(self):
        for pid,plate,label in [('P111538',3,'12′, reverse'),('P111338',5,'20′'),
                                ('P111412',6,'5, 6, 17′'),('P111324',7,'5, 6, 16′'),
                                ('P111346',19,'III 5′, 8′, 9′, 13′, 14 / IV 1′'),
                                ('P111327',21,'61′, 62′, 66′, 67, 84′')]:
            link, = (x for x in self.by_pid[pid]['resources'] if x.get('plate')==plate)
            self.assertEqual(link['scope'],label)
            self.assertTrue(link['label'].endswith(', '+label))
            self.assertEqual('coverage' in link,pid in ('P111346','P111324'))

    def test_relations(self):
        rels = [x for r in self.rows for x in r.get('relations',[])]
        self.assertEqual(Counter(x['kind'] for x in rels),{'join':11,'text_parallel':4,'possible_identity':2})
        for a,b in [('P332629','P134582'),('P110964','P111161')]:
            for source,target in ((a,b),(b,a)):
                link = next(x for x in self.by_pid[source]['relations'] if x['kind']=='text_parallel')
                self.assertEqual(link['target'],target)
                self.assertFalse(link['identity_merge'])

    def test_physical_history(self):
        self.assertEqual(self.by_pid['P128448']['object']['dimensions'],'14.2 × 6.4 cm')
        self.assertIn('RTC 295',self.by_pid['P128448']['issues'][0]['detail'])
        self.assertEqual(self.by_pid['P111318']['object']['dimensions'],'width 3.8 cm')
        self.assertEqual(self.by_pid['P111364']['details']['physical_observation']['reconstruction']['status'],'candidate')
        for pid in ('P135750','P135698','P128389'):
            self.assertEqual(self.by_pid[pid]['details']['reported_in_1956']['original'],'missing')
