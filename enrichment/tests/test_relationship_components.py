"""Rebuild the small set of real dossiers that exercise component joins."""
from copy import deepcopy
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase

from enrichment import Catalogue
from enrichment.build import build
from enrichment.common import ROOT, read, write
from enrichment.relationships import relationships, verify_remark_targets


def links(record, source, kind):
    return [edge for edge in relationships(record) if edge['kind'] == kind
            and any(o['source'] == source for o in edge['observations'])]


class Components(TestCase):
    @classmethod
    def setUpClass(cls):
        source = ROOT / 'evidence'
        cls.nsgu = {r['source_id'] for r in read(source / 'edition_nsgu.jsonl.gz')
                    if r['details'].get('joined_fragments')}
        cls.group = {r['source_id'] for r in read(source / 'bdtns_remarks.jsonl.gz')
                     if any(i['kind'] == 'duplicate' and i.get('possible_cast')
                            and i['target'] == 'PPAC 4 252' for i in r.get('relations', ()))}
        ids = cls.nsgu | cls.group | {'P102010', 'P102013', 'P110115', 'P117152', 'P206165',
                                    'P248978', 'P108803', 'P317089', 'P317090', 'P133621', 'P502343'}
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        (directory / 'collections.json').write_bytes((source / 'collections.json').read_bytes())
        (directory / 'girsu.json').write_text('{"catalogue_size":%d}' % len(ids))
        for name in ('girsu', 'cdli', 'bdtns', 'bdtns_remarks', 'concordance', 'edition_nsgu',
                     'relations', 'relations_ast_bdtns', 'relations_jagersma', 'bm'):
            path = name + '.jsonl.gz'
            write(directory / path, (r for r in read(source / path) if r['source_id'] in ids))
        cls.path = directory / 'db.sqlite3'
        build(cls.path, directory)
        cls.cat = Catalogue(cls.path)
        cls.addClassCleanup(cls.cat.close)

    def test_explicit_nsgu_pairs(self):
        self.assertEqual(len(self.nsgu), 11)
        for pid in self.nsgu:
            record = self.cat.get(pid)
            rel, = links(record, 'edition_nsgu', 'join')
            self.assertEqual((rel['direction'], rel['scope'], rel['target_scheme'], rel['status']),
                             ('within', 'component', 'edition', 'asserted'))
            primary, = [e for e in record['evidence'] if e['dataset'] == 'edition_nsgu']
            self.assertCountEqual([rel['origin'], rel['target']],
                                  primary['data']['details']['joined_fragments']['parts'])
            self.assertEqual(len(rel['evidence']), 2)
        rel, = links(self.cat.get('P133621'), 'edition_nsgu', 'possible_identity')
        self.assertEqual((rel['target'], rel['status']), ('P502343', 'candidate'))

    def test_neither_a_plus_sign_nor_a_heading_is_sufficient(self):
        original = self.cat.get('P111327')
        for change in ('parts', 'inventory', 'target', 'scope', 'confidence'):
            record = deepcopy(original)
            row, = [r for r in record['relations'] if r['source'] == 'edition_nsgu' and r['kind'] == 'join']
            if change == 'parts':
                entry, = [e for e in record['evidence'] if e['id'] == row['evidence_id']]
                entry['data']['details']['joined_fragments']['parts'][0] = 'ITT 3 6543'
            elif change == 'inventory':
                next(r for r in record['relations'] if r['kind'] == 'listed_inventory')['target'] += 'a'
            elif change == 'target':
                row['target_p'] = 'P111352'
            elif change == 'scope':
                row['scope'] = 'historical'
            else:
                row['status'] = 'candidate'
            edge, = links(record, 'edition_nsgu', 'join')
            self.assertEqual(edge['direction'], 'out', change)

    def test_remarks_members_are_local_without_assigning_new_inventory_numbers(self):
        for pid, scheme, endpoints in (
                ('P102010', 'inventory', ['BM 012401', 'BM 021145']),
                ('P206165', 'inventory', ['BM 013655', 'BM 013660']),
                ('P110115', 'edition', ['BM 021931', 'HLC 3 241']),
                ('P117152', 'edition', ['MVN 13 380', 'AAICAB 1/2, Ashm. 1974-580'])):
            r = self.cat.get(pid)
            pair, = links(r, 'bdtns_remarks', 'join')
            self.assertEqual((pair['direction'], pair['scope'], pair['target_scheme']),
                             ('within', 'component', scheme))
            self.assertCountEqual([pair['origin'],pair['target']], endpoints)
            self.assertEqual(len(pair['evidence']), 2)
            if scheme == 'edition':
                for p in r['publications']:
                    if p['source'] == 'bdtns' and p['type'] == 'edition':
                        p['status'] = 'candidate'
            else:
                r['museum_no'] = 'BM 013655 & BM 013660'
            other, = links(r, 'bdtns_remarks', 'join')
            self.assertEqual(other['direction'], 'out')
        components = links(self.cat.get('P117152'), 'relations_jagersma', 'join_component')
        self.assertIn(('FLP 1211', 'candidate'), [(r['target'], r['status']) for r in components])
        self.assertTrue(self.cat.review('P110115', 'remark_plate_conflict'))
        self.assertIn('P102013', [r['target'] for r in links(self.cat.get('P102010'), 'bm', 'duplicate')])
        proposal, = links(self.cat.get('P317089'), 'bdtns_remarks', 'join')
        self.assertEqual((proposal['target'], proposal['status']), ('P317090', 'candidate'))

    def test_glued_pieces_require_both_inventories_without_global_resolution(self):
        record = self.cat.get('P248978')
        pair, = links(record, 'bdtns_remarks', 'glued_to')
        self.assertEqual((pair['direction'], pair['scope'], pair['origin'], pair['target']),
                         ('within', 'component', 'bdtns:157939', 'bdtns:197185'))
        self.assertEqual((len(pair['evidence']), len(pair['observations'])), (3, 2))
        self.assertFalse(any(r['target_p'] for r in record['relations'] if r['kind'] == 'glued_to'))
        for change in ('missing', 'disputed', 'reversed', 'other'):
            r = deepcopy(record)
            anchor, = [e for e in r['evidence'] if e['dataset'] == 'concordance']
            a, b = anchor['data']['details']['component_identifiers']
            if change == 'missing':
                del a['inventory']
            elif change == 'disputed':
                anchor['status'] = 'candidate'
            elif change == 'reversed':
                a['inventory'], b['inventory'] = b['inventory'], a['inventory']
            else:
                next(i for i in r['relations'] if i['kind'] == 'glued_to')['target_p'] = 'P000001'
            self.assertEqual(len(links(r, 'bdtns_remarks', 'glued_to')), 2, change)
        same, = links(self.cat.get('P108803'), 'bdtns_remarks', 'same_fragment')
        self.assertEqual((same['direction'], same['status']), ('within', 'candidate'))

    def test_duplicate_uses_both_edition_labels_and_full_inventory(self):
        self.assertEqual(len(self.group), 8)
        verify_remark_targets(self.cat.db)
        for pid in self.group:
            edges = links(self.cat.get(pid), 'bdtns_remarks', 'duplicate')
            self.assertEqual({e['target'] for e in edges if e['direction'] == 'both'}, self.group - {pid})
            self.assertEqual({e['target'] for e in edges if e['direction'] == 'out'},
                             {'PPAC 4 252', 'bdtns:214297'})
            self.assertTrue(all(o['possible_cast'] for e in edges for o in e['observations']))
        # A stale precomputed target must fail verification after any one
        # of its witnesses is weakened, removed or assigned elsewhere.
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        self.cat.db.backup(db)
        for update in (
                "UPDATE citation SET status='candidate' WHERE designation='UNT 021A'",
                "UPDATE citation SET work_key='bdtns:B000975' WHERE designation='UNT 021A'",
                "UPDATE citation SET status='candidate' WHERE designation='UNT, no. 21A'",
                "UPDATE alias SET scope='component' WHERE field='museum_no' AND value='BM 015140'",
                "UPDATE evidence SET data=replace(data, 'BM 015140', 'BM 115140') "
                "WHERE source_id='P321181' AND dataset='bdtns_remarks'",
                "UPDATE alias SET term='unt 21 a' WHERE value='BM 015172'"):
            db.execute(update)
            with self.assertRaises(ValueError, msg=update):
                verify_remark_targets(db)
            db.rollback()
