"""Offline crosswalk tests, including the two untransliterated HS records."""
from collections import Counter
import gzip
from pathlib import Path
import tempfile
import unittest

from lxml import html

from enrichment.acquire import wikidata as wd
from enrichment.acquire import wikidata_commons as commons
from enrichment.common import ROOT, read


def statement(value, rank='normal'):
    return {'rank': rank, 'id': 'Q1$test',
            'mainsnak': {'snaktype': 'value', 'datavalue': {'value': value}}}


def fixture():
    item = {'id': 'Q1', 'type': 'item', 'lastrevid': 1, 'modified': '2026-01-01',
            'labels': {}, 'claims': {'P2474': [statement('P000001')],
                                     'P217': [statement('AO 35')],
                                     'P195': [statement({'id': 'Q3044751'})],
                                     'P9394': [statement('010111111')]}}
    record = {'collections': [{'collection_id': 647}], 'museum_no': 'AO 00035',
              'external_resources': [{'external_resource': {'abbrev': 'Wikidata'},
                                      'external_resource_key': 'Q1'}]}
    return item, record


class WikidataTest(unittest.TestCase):
    def test_graph_total_and_malformed_id(self):
        doc = {'meta': {'result-size-total': 2},
               'results': {'bindings': [{'item': {'value': 'http://www.wikidata.org/entity/Q1'},
                                         'cdli': {'value': '000001'}}]}}
        with self.assertRaises(ValueError):
            wd.pairs(doc)
        doc['meta']['result-size-total'] = 1
        self.assertEqual(wd.seeds([('P000001', {}, {})], wd.pairs(doc), {}), [])

    def test_cached_startup_validates_urls(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            url = wd.ENTITY + 'Q123.json'
            (root/'wikicase.txt').write_text(url + '\nSat, 26 Dec 2026 17:16:02 GMT')
            (root/'wikicase.gz').write_bytes(gzip.compress(b'{}'))
            cache = wd.Cache(root/'empty', startup=root)
            data, info = cache.get('wikiQ123', url, 'application/json')
            self.assertEqual((data, info['retrieved']), (b'{}', '2026-12-26'))
            with self.assertRaises(FileNotFoundError):
                cache.get('wikiQ123', wd.ENTITY + 'Q124.json', 'application/json')

    def test_inventory_and_leading_zeroes(self):
        item, record = fixture()
        item['claims']['P2474'].append(statement('P111111', 'deprecated'))
        seed, = wd.seeds([('P000001', record, record)], [('Q1', 'P000001')], {})
        row, _ = wd.reconcile(seed, item, {})
        self.assertEqual(row['status'], 'confirmed')
        self.assertEqual(row['object']['museum_no'], 'AO 35')
        self.assertEqual(row['identifiers'][1]['source_value'], '010111111')
        self.assertEqual(row['identifiers'][1]['value'], 'cl010111111')
        for inventory in ('AO 35a', 'AO 35 ?', 'AO 35 + AO 36', 'HS 35'):
            record['museum_no'] = inventory
            row, media = wd.reconcile(seed, item, {})
            self.assertEqual((row['status'], media), ('candidate', None))
            self.assertEqual(len(row['identifiers']), 1)

    def test_identity_conflicts_never_propagate(self):
        item, record = fixture()
        seeds = wd.seeds([('P000001', record, record), ('P000002', record, record)], [], {})
        for seed in seeds:
            self.assertEqual(wd.reconcile(seed, item, {})[0]['status'], 'candidate')
        seed, = wd.seeds([('P000001', record, record)], [], {})
        item['claims']['P2474'] = [statement('P000002')]
        result, media = wd.reconcile(seed, item, {})
        self.assertEqual((result['status'], media), ('candidate', None))
        self.assertNotIn('object', result)

    def test_qualified_met_link_cannot_seed(self):
        self.assertFalse(wd.met_links([dict(source='american_met', status='confirmed',
            source_id='P000001', identifiers=[dict(scheme='wikidata', value='Q1', status='candidate'),
                                             dict(scheme='met_object', value='123')])]))

    def test_rendering_inventory_checked_beyond_caption(self):
        page = html.fromstring('<div><div class="wbmi-caption-value" lang="en">'
                               'Hilprecht Collection Cuneiform Tablet HS 1117 Front Side</div>'
                               '<div id="mw_metadata">HS 11170</div></div>')
        with self.assertRaisesRegex(ValueError, 'caption'):
            commons.rendering(page, 'HS 1117')

    def test_release_crosswalk(self):
        rows = list(read(ROOT/'evidence'/'wikidata.jsonl.gz'))
        ids = [r['source_id'] for r in rows]
        self.assertEqual(ids, sorted(set(ids)))
        by_p = dict(zip(ids, rows))
        self.assertEqual(len(rows), 19)
        self.assertEqual([r['source_id'] for r in rows if not r['details']['cdli_link']], ['P108696'])
        for row in rows:
            self.assertEqual(row['status'], 'confirmed')
            if row['details']['cdli_link']:
                self.assertEqual(row['details']['P2474'], [row['source_id']])
                self.assertTrue(row['details']['qlever_match'])
        self.assertNotIn('P2474', by_p['P108696']['details'])
        self.assertNotIn('provenience', by_p['P134429']['object'])
        self.assertEqual(by_p['P134429']['details']['location_of_creation'], 'Nippur')
        self.assertEqual(by_p['P134429']['issues'][0]['kind'], 'creation_place_vs_provenience')
        self.assertNotIn('issues', by_p['P134572'])
        self.assertNotIn('P134380', ids)

    def test_release_museum_identifiers(self):
        rows = list(read(ROOT/'evidence'/'wikidata.jsonl.gz'))
        for scheme, file, count in [('louvre', 'louvre', 4), ('met_object', 'american_met', 1)]:
            claimed = {(r['source_id'], i['value']) for r in rows
                       for i in r['identifiers'] if i['scheme'] == scheme}
            actual = {(r['source_id'], i['value']) for r in read(ROOT/'evidence'/(file+'.jsonl.gz'))
                      if r['status'] == 'confirmed' for i in r['identifiers'] if i['scheme'] == scheme}
            self.assertEqual(len(claimed), count)
            self.assertTrue(claimed <= actual)

    def test_release_resources(self):
        rows = list(read(ROOT/'evidence'/'wikidata.jsonl.gz'))
        media = [entry for row in rows for entry in row.get('resources', [])]
        self.assertEqual(Counter(m['kind'] for m in media), {'rendering': 84, 'photo': 3})
        self.assertEqual(Counter(m['property'] for m in media), {'P18': 86, 'P373': 1})
        self.assertTrue(all(m['credit'] and m['rights'] and m['file_page_sha256'] for m in media))
        self.assertEqual(len({m['url'] for m in media}), len(media))
        previous = {m['url'] for r in read(ROOT/'evidence'/'museums_commons.jsonl.gz')
                    for m in r['resources']}
        self.assertTrue(previous.isdisjoint(m['url'] for m in media))
        self.assertEqual(sum(len(r['details'].get('images_in_commons_evidence', [])) for r in rows), 3)
        for row in rows:
            if row['source_id'] == 'P128487':
                self.assertCountEqual([m['label'] for m in row['resources']],
                                      ['IMG 0582, black variant', 'IMG 0582, white variant'])
            if row['source_id'] in {'P235950', 'P235969'}:
                self.assertCountEqual([m['face'] for m in row['resources']],
                                      ['top', 'left', 'front', 'right', 'bottom', 'back'])
                for m in row['resources']:
                    self.assertCountEqual(m['commons_P275'], ['Q18199165', 'Q20007257'])
                    self.assertIn('CC BY-SA', m['rights'])
                    self.assertEqual(m['status'], 'asserted')
