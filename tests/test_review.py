import copy
import unittest

from maintenance import review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.original = b"&P123456 = Example\n@tablet\n1. udu\n"
        self.record = {
            "document": {
                "source_id": "P123456", "revision": 1, "supersedes": None,
                "source_version": {"sha256": review.digest(self.original),
                                   "bytes": len(self.original), "encoding": "utf-8"},
                "coverage": {"status": "complete", "gaps": []},
            },
            "entries": [{"kind": "detail"}],
        }
        self.raw = review.encode(self.record)
        self.decision = dict(source_id="P123456", version_hash=review.digest(self.raw),
                             verdict="sound", checks=["original", "meaning", "qualifications"],
                             assessment="Tablet. The sole caption udu is a detail.", findings=[])

    def bind(self):
        return review.fresh("reader", self.decision, self.raw, self.original)

    def test_exact_input_binding(self):
        self.assertEqual(self.bind()["original_hash"], review.digest(self.original))
        self.raw += b"\n"
        with self.assertRaises(ValueError):
            self.bind()
        self.raw = self.raw[:-1]
        self.original += b" "
        with self.assertRaises(ValueError):
            self.bind()

    def test_verdict_and_scope_are_not_generated(self):
        self.decision["checks"].pop()
        with self.assertRaises(ValueError):
            self.bind()
        self.decision.pop("verdict")
        with self.assertRaises(ValueError):
            self.bind()

    def test_partial_cannot_pass(self):
        self.record["document"]["coverage"]["status"] = "partial"
        self.raw = review.encode(self.record)
        self.decision["version_hash"] = review.digest(self.raw)
        with self.assertRaises(ValueError):
            self.bind()

    def test_finding_must_bind_real_scope(self):
        self.decision["verdict"] = "correction"
        with self.assertRaises(ValueError):
            self.bind()
        finding = dict(family="caption", path="/entries/0", span="L3", issue="Bare udu omitted",
                       impact="Species search fails", repair="Retain the native word.")
        self.decision["findings"].append(finding)
        self.assertEqual(self.bind()["verdict"], "correction")
        for path, span in [("/entries/1", "L3"), ("/entries/0", "L4"), ("/entries/0", "L3-1")]:
            finding.update(path=path, span=span)
            with self.assertRaises(ValueError):
                self.bind()

    def test_statuses_are_not_interchangeable(self):
        ledger = dict(current_decision={"version_hash": "v", "reviewer": "x", "id": "d"},
                      current_delivery={"state": "revoked", "version_hash": "v"},
                      recovery_hold={"version_hash": "old"},
                      partition_hold_all_rows=[{"version_hash": "v"}],
                      audit={"anchor_hash": "v", "status": "cleared"})
        source = dict(ledger=ledger, current_version_hash="v", canonical_state="blocked",
                      source_id="P123456")
        self.assertEqual(review.baseline_flags(source),
                         ["blocked", "revoked", "partition_history", "prior_recovery_without_resolution"])
        ledger["audit"].update(anchor_hash="old", status="unverified")
        self.assertIn("prior_unverified", review.baseline_flags(source))
        self.assertIn("partition_reconciliation", review.baseline_flags(source))
        ledger["recovery_hold_resolution"] = dict(held_version_hash="old", accepted_version_hash="v",
                                                   source_id="P123456", decision_id="d")
        self.assertNotIn("prior_recovery_without_resolution", review.baseline_flags(source))

    def test_partition_and_chronology(self):
        rows, chains = review._recovery(review.ROOT)
        self.assertEqual(len([r for r in rows if r["latest"]]), 1109)
        self.assertEqual(len(chains), 131)
        self.assertEqual(sum(r["latest"] and r["verdict"] == "needs_correction" for r in rows), 413)
        self.assertEqual(sum(r["current"] and not r["latest"] for r in rows), 7)
        cases = review.json.loads((review.OUT / "calibration.json").read_bytes())["cases"]
        sample = copy.deepcopy(rows[0])
        sample["checks"]["complete_original_reviewed"] = 1
        with self.assertRaises(ValueError):
            review.check_partition([sample], cases)
        sample = dict(rows[0], reviewer=rows[0]["author"])
        with self.assertRaises(ValueError):
            review.check_partition([sample], cases)
        with self.assertRaises(ValueError):
            review.check_partition([rows[0]], [dict(x, adjudicated_at=10**14) for x in cases])


if __name__ == "__main__":
    unittest.main()
