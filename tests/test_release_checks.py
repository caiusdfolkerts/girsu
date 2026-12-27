from copy import deepcopy
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from maintenance import assessments, links, receipts
from maintenance.storage import compressed, digest, encode, write_dataset


class DecisionScopeTests(unittest.TestCase):
    def setUp(self):
        self.ledger = dict(canonical=dict(current_hash="b", state="release_selected"),
                           coverage_status="changed", maintenance=dict(
                               steps=[dict(kind="encoding", predecessor="a", version_hash="b")],
                               prior_fields=dict(canonical=dict(current_hash="a", state="accepted"),
                                                 coverage_status="accepted")))
        self.source = dict(source_id="P123456", current_version_hash="b", ledger=self.ledger)

    def test_scientific_change_does_not_inherit_a_vote(self):
        votes = {"a": [dict(reviewer="reader", verdict="sound")]}
        d = assessments.disposition(self.source, votes, {}, "complete")
        self.assertEqual((d["selected_version"], d["assessed_version"]), ("b", "a"))
        self.ledger["maintenance"]["steps"][0]["kind"] = "research"
        d = assessments.disposition(self.source, votes, {}, "complete")
        self.assertEqual(d["status"], "no_matching_review")

    def test_exact_finding_overrides_earlier_acceptance(self):
        votes = {"b": [dict(reviewer="checker", verdict="correction")]}
        saved = {"a": dict(decision_id="old", verdict="accepted")}
        d = assessments.disposition(self.source, votes, saved, "complete")
        self.assertEqual(d["status"], "unresolved_findings")
        self.assertIsNone(d["historical_decision"])

    def test_blocker_stays_blocked(self):
        votes = {"b": [dict(reviewer="checker", verdict="blocked",
                            checks=["original", "meaning", "qualifications"],
                            findings=[dict(family="external_gap_only")])]}
        d = assessments.disposition(self.source, votes, {}, "partial")
        self.assertEqual(d["status"], "blocked_missing_evidence")
        votes["b"][0]["checks"].pop()
        d = assessments.disposition(self.source, votes, {}, "partial")
        self.assertEqual(d["status"], "unresolved_findings")
        votes["b"][0]["checks"].append("qualifications")
        votes["b"][0]["findings"].append(dict(family="quantity"))
        d = assessments.disposition(self.source, votes, {}, "partial")
        self.assertEqual(d["status"], "unresolved_findings")

    def test_nonliteral_results_do_not_pass(self):
        r = encode(dict(document=dict(source_id="P123456", supersedes=None)))
        args = dict(witnesses={}, predecessor=None, runtime_hash="r")
        for value in (None, True, {}, "pass", ()):
            with patch.object(receipts.validator, "validate", return_value=value):
                with self.assertRaisesRegex(ValueError, "malformed"):
                    receipts.receipt(r, b"source", **args)
        with patch.object(receipts.validator, "validate", return_value=["bad span"]):
            d = receipts.receipt(r, b"source", **args)
        self.assertIs(d["result"]["valid"], False)
        self.assertEqual(d["result"]["errors"], ["bad span"])
        self.assertEqual(d["result_sha256"], digest(encode(d["result"])))

    def test_receipt_stream_includes_final_newline_and_all_rows(self):
        report = dict(source_id='P123456', dataset='history',
                      result=dict(valid=False, errors=['known former error']))
        with TemporaryDirectory() as tmp, patch.object(receipts, "reports", return_value=[report]):
            root = Path(tmp)
            (root / "data").mkdir()
            meta = receipts.validate(root, write=True)
            self.assertEqual(meta["reports"]["historical_with_diagnostics"], 1)
            self.assertEqual(receipts.validate(root), meta)
            path = root / "data/MECHANICAL_REPORTS.jsonl.gz"
            saved = gzip.decompress(path.read_bytes())
            for wrong in (saved[:-1], saved + b"trailing", saved * 2, b""):
                path.write_bytes(compressed(wrong))
                with self.assertRaisesRegex(ValueError, "receipts differ"):
                    receipts.validate(root)
            report["dataset"] = "records"
            with self.assertRaisesRegex(ValueError, "known former error"):
                receipts.validate(root, write=True)


class StoredLinksTests(unittest.TestCase):
    def test_held_ancestor_and_invalid_path(self):
        record = {"entries": [{"action": None, "items": []}]}
        self.assertTrue(links.held_null(record, "/entries/0/action/state"))
        self.assertFalse(links.held_null(record, "/entries/0/items"))
        with self.assertRaises(KeyError):
            links.held_null(record, "/entries/0/actions")

    def test_incidence_cannot_swap_endpoints(self):
        r = {"items": [{"id": "a", "ref": "b"}, {"id": "b"}, {"id": "c"}]}
        g = dict(identity_unions=[], convention_edges=[], qualification_targets=[], candidate_bundles=[],
                 nodes=[[f"/items/{i}", k, "item", "encoded", "item"] for i, k in enumerate("abc")],
                 incidences=[[0, 1, "reference:ref", "/items/0/ref", "encoded", "local", "/items/1"]])
        self.assertEqual(links.connected(g, r)["references"], 1)
        g["incidences"][0][1] = 2
        g["incidences"][0][-1] = "/items/2"
        with self.assertRaisesRegex(ValueError, "reference"):
            links.connected(g, r)

    def test_wrong_artifact_or_conclusion(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = dict(version_hash="v", json_pointer="/entries/0")
            inf = dict(output=target, value={"count": "1"}, rule="test", conditions=[])
            account = dict(binding=dict(source_id="P123456", version_hash="v"), inferences=[inf])
            data = write_dataset(root, "accounting_accounts", [account])
            write_dataset(root, "accounting_linear_systems", [])
            proof = dict(artifact="accounts.jsonl", jsonl_line=1, json_pointer="/inferences/0",
                         rule="test", conditions=[], artifact_sha256=data.stream()["sha256"])
            row = dict(target=target, proofs=[proof], key=dict(typed_value=inf["value"]))
            write_dataset(root, "accounting_conclusions", [row])
            self.assertEqual(links.proofs(root)["accounting_proof_references"], 1)
            for updates in (dict(jsonl_line=0), dict(json_pointer="/inferences/1"),
                            dict(artifact_sha256="0" * 64), dict(conditions=["extra"])):
                bad = deepcopy(row)
                bad["proofs"][0].update(updates)
                write_dataset(root, "accounting_conclusions", [bad])
                with self.assertRaises(ValueError):
                    links.proofs(root)


class HeldDraftTests(unittest.TestCase):
    def setUp(self):
        item = dict(source_id="P123456", version_hash="v", author="a", reason="Envelope only")
        observation = dict(original_sha256="w", scope="missing_evidence")
        doc = dict(coverage=dict(status="partial"), supersedes=None)
        history = dict(v=dict(source_id="P123456", current=False, original_hash="w",
                              record_json=encode(dict(document=doc)).decode()))
        votes = dict(v=[dict(verdict="blocked", reviewer="b",
                             findings=[dict(family="external_gap_only")])])
        self.case = (item, observation, history, votes)

    def test_exact_blocked_version_only(self):
        self.assertEqual(assessments.check_draft(*self.case), "partial")
        item, observation, history, votes = self.case
        for changes in (dict(current=True), dict(original_hash="other"), dict(source_id="P123457")):
            with self.assertRaisesRegex(ValueError, "misbound"):
                assessments.check_draft(item, observation, {"v": dict(history["v"], **changes)}, votes)
        item["recovered_version_hash"] = "previous"
        with self.assertRaisesRegex(ValueError, "chain"):
            assessments.check_draft(*self.case)

    def test_author_cannot_clear_a_draft(self):
        vote = self.case[3]["v"][0]
        vote["reviewer"] = "a"
        with self.assertRaisesRegex(ValueError, "assessment"):
            assessments.check_draft(*self.case)
        vote.update(reviewer="b", verdict="sound")
        with self.assertRaisesRegex(ValueError, "block"):
            assessments.check_draft(*self.case)
        vote.update(verdict="blocked", findings=[dict(family="unread_posting")])
        with self.assertRaisesRegex(ValueError, "assessment"):
            assessments.check_draft(*self.case)

    def test_missing_source_and_missing_review_are_distinct(self):
        item, observation, history, votes = self.case
        doc = dict(coverage=dict(status="complete"), supersedes=None)
        history["v"]["record_json"] = encode(dict(document=doc)).decode()
        observation["scope"] = "blocked"
        votes["v"][0].update(verdict="sound", findings=[])
        with self.assertRaisesRegex(ValueError, "coverage"):
            assessments.check_draft(*self.case)
        item["source_id"] = history["v"]["source_id"] = "P132359"
        self.assertEqual(assessments.check_draft(*self.case), "complete")
        doc["supersedes"] = dict(sha256="prior")
        history["v"]["record_json"] = encode(dict(document=doc)).decode()
        with self.assertRaisesRegex(ValueError, "undeclared"):
            assessments.check_draft(*self.case)

    def test_scientifically_assessed_draft_must_pass_mechanical_checks(self):
        raw = encode(dict(document=dict(source_id="P123456", supersedes=None)))
        version = digest(raw)
        tables = dict(records=[], reviews=[dict(version_hash=version, verdict="blocked",
                                                findings=[dict(family="external_gap_only")])],
                      history=[dict(source_id="P123456", version_hash=version, original_hash="w",
                                    record_json=raw.decode())])
        with patch.object(receipts.registry, "originals", return_value=({("P123456", "w"): b"text"}, {})), \
                patch.object(receipts, "rows", side_effect=lambda root, name: tables[name]), \
                patch.object(receipts.validator, "validate", return_value=["damaged binding"]):
            with self.assertRaisesRegex(ValueError, "reviewed version"):
                list(receipts.reports(Path(), "pin"))
            tables["reviews"][0]["verdict"] = "correction"
            self.assertFalse(next(receipts.reports(Path(), "pin"))["result"]["valid"])
