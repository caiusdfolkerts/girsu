from copy import deepcopy
import unittest

from maintenance import encoding, selection
from maintenance.provenance import baseline_source
from maintenance.storage import canonical, digest, encode


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.sid = 'P123456'
        self.atf = b'&P123456 = Test\n1. sanga {d}nanna\n'
        self.h = digest(self.atf)
        self.doc = dict(source_id=self.sid, source_version=dict(
            bytes=len(self.atf), sha256=self.h, encoding='utf-8'), revision=1, supersedes=None,
            evidence=[dict(id='ev' + str(i), spans=[dict(line=2, token_start=i, token_end=i+1)])
                      for i in range(2)])
        self.raw = encode(dict(document=self.doc, entries=[], qualifications=[], reasoning=[],
                               mentions=[dict(id='m', kind='person', literal='example', search_form='example'),
                                         dict(id='n', kind='deity', literal='{d}nanna', search_form='{d}nanna')],
                               relations=[dict(id='r', type='title', subject_id='m', evidence=['ev0']),
                                          dict(id='s', type='affiliation', subject_id='m', object_id='n',
                                               evidence=['ev1'], scope_refs=['r'])]))
        self.prior = selection.envelope(self.raw, number=3)
        self.version = self.prior["version_hash"]
        ledger = dict(source_id=self.sid, coverage_status='accepted', current_decision={'id': 'a'},
                      current_delivery={'state': 'revoked'}, audit={'anchor_hash': self.version},
                      scientific_graph={'version_hash': self.version}, current_record_artifact={},
                      canonical=dict(state='accepted', owner='prior', original_hash=self.h,
                                     current_hash=self.version))
        self.base = dict(source_id=self.sid, current_version_hash=self.version, canonical_state='accepted',
                         coverage_status='accepted', ledger=ledger)

    def test_scoped_replacement_and_replay(self):
        raw, edits = encoding.successor(self.raw, self.atf)
        self.assertIsNone(encoding.successor(raw, self.atf))
        row = selection.envelope(raw, number=3)
        change = selection.revision(row, 'maintenance.encoding', 'Replace unsupported endpoint',
                                    kind='encoding', edits=edits)
        info = canonical(raw)
        self.assertEqual(info['document']['revision'], 2)
        self.assertEqual(info['relations'][1], dict(id='s', subject_id='m', object_id='n',
                         scope_refs=['r'], type='unclassified', native_label='sanga {d}nanna',
                         evidence=['ev0', 'ev1']))
        v = row['version_hash']
        versions = {self.version: self.prior, v: row}
        self.assertEqual(selection.check_steps(self.base, [change], versions, self.atf, {}, {}), v)
        new = selection.update(self.base, [change], [])
        self.assertEqual(baseline_source(new), self.base)
        self.assertEqual(new['current_version_hash'], v)
        for k in ('current_decision', 'audit', 'current_delivery', 'scientific_graph'):
            self.assertIsNone(new['ledger'][k])
        change['edits']['connections'][0]['label'] = 'another title'
        with self.assertRaisesRegex(ValueError, 'reproduce'):
            selection.check_steps(self.base, [change], versions, self.atf, {}, {})

    def test_never_rewrite_active_branch(self):
        r = canonical(self.raw)
        target = dict(record_id='s', field='/object_id')
        r['qualifications'] = [dict(alternatives=dict(options=[dict(assignments=[dict(target=target)])]))]
        with self.assertRaisesRegex(ValueError, 'branch'):
            encoding.successor(encode(r), self.atf)

    def test_reviews_are_version_local(self):
        raw, _ = encoding.successor(self.raw, self.atf)
        row = selection.envelope(raw, number=3)
        change = selection.revision(row, 'author', 'manual correction')
        v = row['version_hash']
        sound = dict(verdict='sound', reviewer='independent')
        versions = {self.version: self.prior, v: row}
        for votes in ([], [dict(sound, reviewer='author')], [dict(sound, verdict='correction')],
                      [sound, dict(sound, verdict='blocked', findings=[dict(family='title')])]):
            with self.assertRaisesRegex(ValueError, 'independent'):
                selection.check_steps(self.base, [change], versions, self.atf,
                                      {self.version: [sound], v: votes}, {})
        for d in (sound, dict(sound, verdict='blocked', findings=[dict(family='external_gap_only')])):
            self.assertEqual(selection.check_steps(self.base, [change], versions, self.atf, {v: [d]}, {}), v)
        self.assertEqual(selection.reviewers([d]), [])
        other = deepcopy(self.base)
        other['current_version_hash'] = 'c' * 64
        with self.assertRaisesRegex(ValueError, 'skipped'):
            selection.check_steps(other, [change], versions, self.atf, {v: [sound]}, {})
