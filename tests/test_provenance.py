"""Reversibility and exact receipt bindings for the released projection."""

from copy import deepcopy
from unittest import TestCase

from maintenance.provenance import baseline_source, check_receipt, logical_digest, project
from maintenance.storage import digest, encode


class ProvenanceTests(TestCase):
    def setUp(self):
        self.payload = {"source_id": "P555555", "authority": "test"}
        self.raw = encode(dict(self.payload, token="fixture"))
        self.item = dict(raw_local_receipt=self.payload, raw_local_receipt_hex=self.raw.hex(),
                         local_receipt_sha256=digest(self.raw))
        self.row = dict(source_id="P555555", admission=dict(local_author_finalization=self.item))
        self.omissions = {("P555555", "admission/local_author_finalization/raw_local_receipt/token",
                           digest(encode("fixture")))}

    def test_exact_projection(self):
        project(self.row, self.omissions)
        self.assertNotIn("raw_local_receipt_hex", self.item)
        self.assertEqual(self.item["raw_local_receipt_bytes"], len(self.raw))
        self.assertEqual(self.item["local_receipt_sha256"], digest(self.raw))
        self.assertEqual(self.item["raw_local_receipt"]["authority"], "test")

    def test_projection_refuses_unlogged_field(self):
        with self.assertRaisesRegex(ValueError, "omission"):
            project(self.row, set())
        self.assertIn("raw_local_receipt_hex", self.item)

    def test_altered_receipts(self):
        with self.assertRaisesRegex(ValueError, "historical hash"):
            check_receipt(dict(self.item, raw_local_receipt_hex="00"),
                          "raw_local_receipt", "local_receipt_sha256")
        self.payload["authority"] = "modified"
        with self.assertRaisesRegex(ValueError, "receipt changed"):
            project(self.row, self.omissions)

    def test_logical_digest_ignores_only_storage(self):
        rows = [dict(a=0, b="record\n"), dict(c=2)]
        self.assertEqual(logical_digest(rows), logical_digest([dict(b="record\n", a=0), rows[1]]))
        self.assertNotEqual(logical_digest(rows), logical_digest(reversed(rows)))
        self.assertNotEqual(logical_digest(rows), logical_digest([dict(a=0, b="record"), rows[1]]))

    def test_historical_source_retains_old_decision(self):
        old = dict(canonical=dict(state="blocked", current_hash="a"), coverage_status="old",
                   current_decision={"version_hash": "a"})
        source = dict(ledger=dict(canonical=dict(current_hash="b", state="awaiting_review"),
                                  coverage_status="new", current_decision=None,
                                  maintenance=dict(prior_fields=old)),
                      current_version_hash="b", canonical_state="awaiting_review", coverage_status="new")
        before = deepcopy(source)
        restored = baseline_source(source)
        self.assertEqual(restored["ledger"], old)
        self.assertEqual(restored["current_version_hash"], "a")
        self.assertEqual(restored["canonical_state"], "blocked")
        self.assertEqual(source, before)
