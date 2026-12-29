"""Printed controls on the historical seals. No private scan is required."""
from __future__ import annotations

from collections import Counter
import unittest

from enrichment.acquire.yale_delaporte import ENTRIES, mark_parts
from enrichment.common import ROOT, read


class Delaporte(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(read(ROOT / 'evidence/yale_delaporte.jsonl.gz'))
        cls.by_id = {r['source_id']: r for r in cls.rows}

    def test_scopes_and_totals(self):
        self.assertEqual(len(ENTRIES), 107)
        self.assertEqual(len(self.rows), 243)
        self.assertEqual(len(self.by_id), 237)
        self.assertEqual(Counter(r['status'] for r in self.rows), dict(confirmed=234, asserted=7, unresolved=2))
        roles = Counter(r['details'].get('role') for r in self.rows)
        self.assertEqual(roles['seal record'], 87)
        self.assertEqual(roles['impression on carrier'], 111)
        self.assertEqual(roles['physical seal'], 9)
        self.assertEqual(roles['seal comparison'], 34)
        for row in self.rows:
            role = row['details'].get('role')
            if role in {'seal comparison', 'seal record'}:
                self.assertNotIn('object', row)
            if role == 'seal comparison':
                self.assertNotIn('resources', row)
                self.assertEqual(row['publications'][0]['type'], 'comparison')
            if role == 'impression on carrier':
                self.assertNotIn('dimensions', row.get('object', {}))

    def test_group_scope_and_exact_plate_assignments(self):
        self.assertEqual(mark_parts(131), ['AO 4265', 'AO 4281', 'AO 4283', 'AO 4296'])
        self.assertEqual(self.by_id['P128573']['resources'][0]['locator'], 'pl. 10, fig. 7')
        self.assertEqual(self.by_id['P128574']['resources'][0]['locator'], 'pl. 10, fig. 9')
        self.assertEqual(self.by_id['P109078']['resources'][0]['locator'], 'pl. 10, fig. 16')
        for pid in ('P109076', 'P108829', 'P109083', 'P109081'):
            self.assertNotIn('resources', self.by_id[pid])
        self.assertEqual(self.by_id['P128571']['details']['component'], 'AO 3547b')
        self.assertNotIn('object', self.by_id['P128571'])
        self.assertEqual(self.by_id['P145700']['details']['scope'], 'Istanbul envelope only')

    def test_printed_inventory_and_blank(self):
        self.assertEqual(self.by_id['P500139']['object']['museum_no'], 'AO 4623')
        self.assertTrue(self.by_id['P500139']['details']['inventory_page_url'].endswith('#page=41'))
        self.assertEqual(self.by_id['P455839']['details']['cross_checked_carriers'], ['P500139'])
        self.assertEqual(mark_parts(175), [])
        for pid in ('P108832', 'P109083', 'P457870'):
            self.assertEqual(self.by_id[pid]['status'], 'asserted')
            self.assertNotIn('object', self.by_id[pid])
        self.assertEqual(self.by_id['P109083']['details']['possible_accession'], 'AOT c. 369')

    def test_reviewed_reference_conflicts(self):
        for pid, museum, entry, inventory in (
                ('P108801', 'CCO T. 187', 191, 'AOT c. 1'),
                ('P108808', 'CCO T. 192', 221, 'AOT c. 10')):
            row = self.by_id[pid]
            self.assertEqual(row['details']['entry_inventory'], inventory)
            self.assertEqual(row['details']['entry'], entry)
            self.assertEqual(row['issues'][0]['value'], museum)
            self.assertEqual(row['issues'][0]['preferred'], f'T. {entry}')
        self.assertEqual(self.by_id['P128584']['details']['entry'], 222)
        self.assertEqual(self.by_id['P128584']['issues'][0]['kind'], 'catalogue_scope')
        self.assertNotIn('resources', self.by_id['P128584'])
        for pid in ('P128445', 'P511424'):
            row = self.by_id[pid]
            self.assertEqual(row['details']['last_number'], 256)
            self.assertEqual(row['status'], 'unresolved')
            self.assertNotIn('publications', row)
            self.assertNotIn('object', row)
        self.assertEqual(self.by_id['P511424']['issues'][1]['value'], 'T.301')
        self.assertEqual(self.by_id['P128445']['issues'][0]['reference'], 'T. 309')
        self.assertEqual(self.by_id['P480689']['issues'][0]['key'], 'louvre:cl010123856:bibliography:0')
        self.assertEqual(self.by_id['P480689']['details']['entry'], 201)
        self.assertEqual(self.by_id['P480969']['issues'][0]['value'], 'T.153, T. 174')
        self.assertEqual(self.by_id['P480969']['details']['entry'], 153)
        self.assertEqual(self.by_id['P108837']['details']['entry'], 174)
        both = [r for r in self.rows if r['source_id'] == 'P456482']
        self.assertEqual([r['details']['entry'] for r in both], [153, 174])
        self.assertTrue(all(r['issues'][0]['kind'] == 'seal_distinction' for r in both))
