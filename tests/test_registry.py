"""Small inconsistencies which hashes and per-document syntax cannot detect."""

from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from maintenance import registry
from maintenance.storage import digest, encode, write_dataset


class RegistryTests(unittest.TestCase):
    def test_inventory_uses_owner_paths_without_branch_copies(self):
        measure = dict(derivation=dict(operation="sum_members"), geometric_axis=None)
        option = dict(assignments=[dict(value=measure), dict(value=None)])
        record = dict(document=dict(evidence=[], parts=[], dates=[], purposes=[]),
                      mentions=[], relations=[], reasoning=[],
                      qualifications=[dict(alternatives=dict(options=[option]))],
                      entries=[dict(measurements=[measure], items=None), dict(membership=dict(id="g"))])
        counts = registry.content_counts(record)
        self.assertEqual([counts[k] for k in ("measurements", "derivations", "memberships",
                                               "items", "geometric_axes", "assignments")],
                         [1, 1, 1, 0, 0, 2])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sid = 'P123456'
        self.atf = b'&P123456 = example\r\n1. udu\r\n'
        self.h = digest(self.atf)
        self.witness = dict(source_id=self.sid, kind='registered', sha256=self.h,
                            original_bytes_b64=b64encode(self.atf).decode())
        self.originals = {(self.sid, self.h): self.atf}
        self.kinds = {(self.sid, 'registered'): self.h}
        self.doc = dict(source_id=self.sid, revision=1, supersedes=None,
                        source_version=dict(sha256=self.h, bytes=len(self.atf), encoding='utf-8'))
        raw = encode(dict(document=self.doc))
        self.v = digest(raw)
        self.record = dict(source_id=self.sid, version_hash=self.v,
                           original_hash=self.h, record_json=raw.decode())
        self.versions = {}
        registry.register(self.record, self.originals, self.versions)
        head = dict(source_id=self.sid, original_hash=self.h, state='awaiting_review', current_hash=self.v)
        self.ledger = dict(source_id=self.sid, canonical=head, coverage_status='canonical_non_graph_awaiting_review',
                           registered_original=dict(id=self.sid, sha256=self.h),
                           registered_original_artifact=dict(sha256=self.h, bytes=len(self.atf)),
                           current_record_artifact=dict(source_id=self.sid, sha256=self.v))
        self.source = dict(source_id=self.sid, canonical_state=head['state'], current_version_hash=self.v,
                           coverage_status=self.ledger['coverage_status'], ledger=self.ledger)

    def test_original(self):
        write_dataset(self.root, 'originals', [self.witness])
        self.assertEqual(registry.originals(self.root), (self.originals, self.kinds))
        for bad in ([self.witness] * 2, [dict(self.witness, source_id='P123455')],
                    [dict(self.witness, original_bytes_b64=b64encode(self.atf.strip()).decode())]):
            write_dataset(self.root, 'originals', bad)
            with self.assertRaises(ValueError):
                registry.originals(self.root)

    def test_concatenated_original_after_rehash(self):
        combined = self.atf + b"&P123457\n1. sze\n"
        witness = dict(self.witness, sha256=digest(combined),
                       original_bytes_b64=b64encode(combined).decode())
        write_dataset(self.root, 'originals', [witness])
        with self.assertRaisesRegex(ValueError, 'header'):
            registry.originals(self.root)

    def test_wrong_bytes_even_after_rehash(self):
        self.doc['source_version']['bytes'] -= 1
        raw = encode(dict(document=self.doc))
        with self.assertRaisesRegex(ValueError, 'source binding'):
            registry.register(dict(self.record, record_json=raw.decode(), version_hash=digest(raw)),
                              self.originals, {})

    def test_predecessor_bytes_and_source(self):
        prior = dict(source_id=self.sid, revision=1, sha256=self.v, bytes=self.versions[self.v][2])
        doc = dict(self.doc, revision=2, supersedes=prior)
        self.assertTrue(registry.check_predecessor(doc, self.versions))
        self.assertFalse(registry.check_predecessor(doc, {}))
        for bad in (dict(prior, bytes=2), dict(prior, source_id='P111111'), dict(prior, revision=2), None):
            with self.assertRaises(ValueError):
                registry.check_predecessor(dict(doc, supersedes=bad), self.versions)

    def test_ledger_requires_current_binding(self):
        registry.check_source(self.source, self.originals, self.kinds)
        for override in (dict(current_decision=dict(verdict='accepted', version_hash='d' * 64)),
                         dict(current_delivery=dict(version_hash=self.v)),
                         dict(audit=dict(source_id=self.sid, original_hash=self.h,
                                         status='paused_unverified', anchor_hash='a' * 64)),
                         dict(canonical=dict(self.ledger['canonical'], current_hash=None))):
            with self.assertRaises(ValueError):
                registry.check_source(dict(self.source, ledger={**self.ledger, **override}),
                                      self.originals, self.kinds)

    def test_admission_cannot_float_to_a_new_version(self):
        key = 'b' * 64
        p = dict(source_id=self.sid, original_hash=self.h, version_hash=self.v,
                 original_bytes_binding=dict(sha256=self.h, bytes=len(self.atf)),
                 record_bytes_binding=dict(sha256=self.v, bytes=self.versions[self.v][2]))
        a = dict(source_id=self.sid, version_hash=self.v, binding=key, admission=p, active=True)
        self.ledger['scientific_graph'] = dict(version_hash=self.v, binding=key)
        write_dataset(self.root, 'admission', [a])
        inputs = self.root, {self.sid: self.source}, self.versions, self.originals
        self.assertEqual(registry.check_admissions(*inputs), 1)
        self.source['current_version_hash'] = 'e' * 64
        with self.assertRaisesRegex(ValueError, 'active admission'):
            registry.check_admissions(*inputs)

    def test_documentary_visibility(self):
        lines = [dict(line=i, literal=t) for i, t in enumerate(self.atf.decode().splitlines(), 1)]
        a = dict(original=dict(sha256=self.h, bytes=len(self.atf)),
                 canonical_scientific_record=None, claims=[], measurements=[], literal_source_lines=lines)
        meta = dict(binding=digest(encode(a)[:-1]), authority_sha256='a' * 64)
        self.ledger['documentary_graph'] = meta
        self.source['current_version_hash'] = None
        inputs = self.root, {self.sid: self.source}, self.originals, self.kinds, {}
        for change in ({}, dict(claims=['extra']), dict(literal_source_lines=lines[:-1])):
            write_dataset(self.root, 'availability',
                          [dict(source_id=self.sid, current=True, availability={**a, **change}, **meta)])
            if change:
                with self.assertRaises(ValueError):
                    registry.check_documentary(*inputs)
            else:
                self.assertEqual(registry.check_documentary(*inputs)['availability'], 1)
