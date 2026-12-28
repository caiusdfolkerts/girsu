import copy
import gzip
import json
import unittest
from unittest.mock import patch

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

    def test_only_distinct_actors_supply_independence(self):
        for label in (" reader", "reader ", "reader\u200b", "\t"):
            with self.assertRaisesRegex(ValueError, "actor label"):
                review.fresh(label, self.decision, self.raw, self.original)
        self.assertEqual(review.actor("Reader"), review.actor("reader"))

    def test_unselected_evidence_cannot_disappear_in_a_rebuild(self):
        item = {"reviewer": "reader", "decision": self.decision}
        required = dict(versions=["old"], decisions=["v"], withdrawn=[review.digest(review.encode(item))])
        review.check_intake(required, {"old", "new"}, {"v", "later"}, [item])
        for args in [({"new"}, {"v"}, [item]), ({"old"}, {"later"}, [item]),
                     ({"old"}, {"v"}, []), ({"new"}, {"later"}, [])]:
            with self.assertRaisesRegex(ValueError, "review intake"):
                review.check_intake(required, *args)
        inventory = json.loads(gzip.decompress((review.OUT / "intake.json.gz").read_bytes()))
        self.assertEqual(review.digest(review.encode(inventory)), review.INTAKE)

    def test_changed_text_cannot_reuse_historical_payload_hash(self):
        rows, _ = review._recovery(review.ROOT)
        rows[0]["assessment"] += " Changed."
        with patch.object(review, "stream", return_value=rows):
            with self.assertRaisesRegex(ValueError, "historical review projection"):
                review._recovery(review.ROOT)

    def test_exact_input_binding(self):
        self.assertEqual(self.bind()["original_hash"], review.digest(self.original))
        self.raw += b"\n"
        with self.assertRaises(ValueError):
            self.bind()
        self.raw = self.raw[:-1]
        self.original += b" "
        with self.assertRaises(ValueError):
            self.bind()

    def test_missed_finding_is_preserved_but_cannot_approve_the_old_version(self):
        old = self.bind()
        key = old["source_id"], old["version_hash"]
        prior = dict(reviewer="reader", decision=self.decision)
        correction = dict(old, verdict="correction")
        decisions = {(*key, "reader"): correction}
        records = {key: self.raw}
        originals = {(key[0], old["original_hash"]): self.original}

        def check(entries, current=()):
            return review.check_withdrawals(entries, decisions, records, originals, current)

        self.assertEqual(check([prior]), 1)
        for entries in ([prior, prior], [dict(prior, reviewer="other")]):
            with self.assertRaisesRegex(ValueError, "amendment"):
                check(entries)
        with self.assertRaisesRegex(ValueError, "amendment"):
            check([prior], [key])
        correction["verdict"] = "sound"
        with self.assertRaisesRegex(ValueError, "amendment"):
            check([prior])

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

    def test_external_gap_is_bound_to_the_actual_gap_and_stays_blocked(self):
        gap = dict(id="gap1", reason="not_modeled", evidence=["ev1"])
        self.record["document"].update(
            coverage=dict(status="partial", gaps=[gap]),
            evidence=[dict(id="ev1", spans=[dict(line=2, token_start=0, token_end=1)])])
        self.raw = review.encode(self.record)
        finding = dict(family="external_gap_only", path="/document/coverage/gaps/0",
                       span="L2", issue="No interior text", impact="No comparison",
                       repair="Preserve gap until the text can be collated.")
        self.decision.update(verdict="blocked", version_hash=review.digest(self.raw),
                             findings=[finding])
        bound = self.bind()
        self.assertEqual(bound["verdict"], "blocked")
        key = bound["source_id"], bound["version_hash"]
        amended = dict(bound, verdict="correction", findings=[dict(finding, family="caption")])
        self.assertEqual(review.check_withdrawals(
            [dict(reviewer="reader", decision=self.decision)], {(*key, "reader"): amended},
            {key: self.raw}, {(key[0], bound["original_hash"]): self.original}, set()), 1)
        self.assertFalse(review.assessed(amended))
        self.assertFalse(review.assessed(dict(bound, findings=amended["findings"])))
        for changed in [dict(span="L1"), dict(path="/document/coverage")]:
            self.decision["findings"] = [dict(finding, **changed)]
            with self.assertRaises(ValueError):
                self.bind()
        self.decision["findings"] = [finding, dict(finding, family="caption")]
        with self.assertRaises(ValueError):
            self.bind()
        self.decision.update(verdict="correction", findings=[finding])
        with self.assertRaises(ValueError):
            self.bind()

    def test_external_gap_finding_targets_only_gaps(self):
        gaps = [dict(id="gap1", reason="not_modeled", evidence=["ev1"]),
                dict(id="gap2", reason="unprocessed", evidence=["ev2"])]
        self.record["document"].update(
            coverage=dict(status="partial", gaps=gaps),
            evidence=[dict(id=f"ev{i}", spans=[dict(line=i + 1, token_start=0, token_end=1)])
                      for i in (1, 2)])
        self.raw = review.encode(self.record)
        paths = "/document/coverage/gaps/0, /document/coverage/gaps/1"
        finding = dict(family="external_gap_only", path=paths, span="L2-L3",
                       issue="Two passages are unavailable", impact="Incomplete comparison",
                       repair="Keep both gaps pending further evidence.")
        self.decision.update(verdict="blocked", version_hash=review.digest(self.raw),
                             findings=[finding])
        self.assertTrue(review.assessed(self.bind()))
        for extra in ("/entries/0", "/document/coverage/gaps/0/reason"):
            with self.subTest(extra=extra):
                finding["path"] = paths + ", " + extra
                with self.assertRaisesRegex(ValueError, "non-gap target"):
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
