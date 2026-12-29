"""Verify page scope, disputed assignments and printed numbers in Tello."""
from collections import Counter
import unittest

from enrichment.acquire.yale_parrot import CCL, FIELD, ITT, PLATES, groups
from enrichment.common import ROOT, read, status_of


def load(name):
    rows = list(read(ROOT / f'evidence/{name}.jsonl.gz'))
    keys = [r['source_id'] for r in rows]
    if keys != sorted(set(keys)):
        raise ValueError(f'Check ordering and uniqueness of {name}')
    return {r['source_id']: r for r in rows}


class Parrot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seals = load('yale_parrot')
        cls.history = load('yale_parrot_history')

    def test_scopes(self):
        self.assertEqual(len(self.seals), 249)
        self.assertEqual(Counter(r['details']['role'] for r in self.seals.values()),
                         {'excavated seal': 154, 'seal record': 24, 'physical seal': 2,
                          'impression on carrier': 69})
        self.assertEqual({pid for pid, row in self.seals.items() if row['status'] != 'confirmed'},
                         {'P511430', 'P111664'})
        self.assertEqual([len(groups(table)) for table in (FIELD, CCL, ITT)], [186, 43, 46])
        self.assertEqual(self.seals['P108808']['details']['scope'], 'impression C only')
        self.assertEqual(self.seals['P128571']['details']['catalogue_inventory'], 'AO 3547b')
        self.assertEqual(self.seals['P111664']['issues'][0]['kind'], 'volume_difference')
        for row in self.seals.values():
            self.assertNotIn('object', row)
            if row['details']['role'] != 'excavated seal':
                self.assertNotIn('resources', row)

    def test_plates(self):
        direct = {pid for pid, row in self.seals.items() if row['details'].get('direct_cdli_reference')}
        self.assertEqual(direct, {'P511406', 'P511462', 'P511506', 'P511536',
                                  'P511573', 'P511578', 'P511599', 'P511864'})
        photos = [p for row in self.seals.values() for p in row.get('resources', ())]
        self.assertEqual(len(photos), 24)
        self.assertEqual({p['locator'].split(' (')[0] for p in photos},
                         {f'pl. {plate}, label {number}' for plate, (_, labels) in PLATES.items()
                          for number in labels})
        uncertain = self.seals['P511464']
        self.assertEqual(uncertain['details']['field_no'], 'TP 666')
        self.assertEqual(status_of(uncertain, uncertain['resources'][0]), 'candidate')
        self.assertEqual(uncertain['publications'][-1]['status'], 'candidate')
        self.assertEqual(sum(p.get('status') == 'candidate' for p in photos), 1)

    def test_louvre_field_clashes(self):
        a = self.seals['P511430']
        self.assertEqual(a['details']['field_no'], 'TP 331')
        self.assertEqual(a['details']['louvre_field_no'], 'T. 299')
        self.assertEqual(a['details']['motif_by_page']['261'], ['swimming geese', 'upper scorpion frieze'])
        b = self.seals['P511448']
        self.assertEqual(b['details']['field_no'], 'TP 504')
        self.assertEqual(b['details']['motif_by_page']['261'], ['lower scorpion frieze'])
        self.assertEqual(b['issues'][0]['kind'], 'duplicate_excavation_number')
        self.assertNotIn('P511422', self.seals)
        for pid in ('P511429', 'P511621'):
            self.assertEqual(self.seals[pid]['issues'][0]['kind'], 'field_number_reuse')
            self.assertNotIn('resources', self.seals[pid])

    def test_histories(self):
        self.assertEqual(len(self.history), 187)
        self.assertEqual(Counter(r['status'] for r in self.history.values()),
                         {'confirmed': 182, 'asserted': 2, 'candidate': 3})
        self.assertEqual(sum(len(row['details'].get('references', [])) for row in self.history.values()), 212)
        for pid in ('P110703', 'P142599'):
            self.assertEqual(self.history[pid]['publications'][0]['url'].split('#')[-1], 'page=333')
        self.assertEqual(self.history['P110790']['publications'][0]['reference'], 'p. 326, ITT 2 920')
        self.assertEqual(self.history['P128463']['details']['cdli_dates'].split('.')[0], 'Amar-Suen')
        self.assertEqual({r['page'] for r in self.history['P128463']['details']['references']}, {225, 229})
        self.assertEqual({r['cited_as'] for r in self.history['P128442']['details']['references']},
                         {'RTC 289', 'ITT 2 759'})
        self.assertEqual(self.history['P498052']['details']['material_as_published'], 'bluish marble')
        self.assertEqual(self.history['P226530']['details']['scope'], 'Louvre upper fragment only')
        self.assertEqual(self.history['P234639']['resources'][0]['locator'], 'fig. 35, g')
        self.assertEqual(self.history['P127283']['resources'][0]['locator'], 'fig. 43, e')
        p = self.history['P128571']
        self.assertEqual(status_of(p, p['resources'][0]), 'candidate')
        self.assertEqual(self.history['P226963']['details']['field_no'], 'TP 1218')
        p = self.history['P226962']
        self.assertEqual(p['details']['field_no'], 'TP 1459')
        self.assertEqual(p['issues'][0]['kind'], 'dedication_difference')
        self.assertEqual([i['locator'] for i in p['resources']], ['pl. XXII, b and c', 'p. 223'])
        self.assertEqual(p['resources'][1]['credit'], 'Jean Nougayrol')
