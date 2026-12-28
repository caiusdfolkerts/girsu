from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import amendments, selection
from maintenance.storage import canonical, digest, encode
from maintenance.validator import search


class AmendmentTests(unittest.TestCase):
    def setUp(self):
        self.text = b"&P000001 = Test\n1. dumu [...]\n"
        self.key = dict(record_id="m", field="/search_form")
        self.other = dict(record_id="link", field="/role")
        self.doc = dict(source_id="P000001", revision=1, supersedes=None, evidence=[
            dict(id="e", spans=[dict(line=2, token_start=1, token_end=2)])],
            source_version=dict(sha256=digest(self.text), bytes=len(self.text)))
        self.record = dict(
            document=self.doc, entries=[], relations=[],
            mentions=[dict(id="m", kind="person", literal="[...]", search_form="...")],
            qualifications=[dict(id="q1", targets=[self.key, self.other], reasoning_ref="why",
                                 support="well_supported", impact=["meaning"])],
            reasoning=[dict(id="why", text="The role is independent.", evidence_refs=["e"])])
        self.raw = encode(self.record)
        plan = dict(retained={}, keys=[dict(mention="m", claim="q2", reason="why2", refs=["e"],
                                              text="No name survives after dumu.")])
        self.actions = {"unreadable": (amendments._unreadable, plan)}
        plans = {("P000001", digest(self.raw)): self.actions}
        self.enterContext(patch.object(amendments, "plans", return_value=plans))

    def test_loss_and_fragments(self):
        for key in ("x", "...", "…", "x x ...", "x-...", "...-x", "x-x-x-x-ta", "...-x-ta"):
            self.assertTrue(search.loss_only(key))
        for key in ("lu2-...", "x-x-ba", "ur-{d}lamma-x-gil", "...-x-kal-...-ta", "n", None):
            self.assertFalse(search.loss_only(key))
        self.assertIn("m/search_form", next(search.errors(self.record)))

    def test_isolate_target_and_bind_witness(self):
        raw, edits = amendments.successor(self.raw, self.text)
        self.assertEqual(len(edits["unreadable"]), 1)
        record = canonical(raw)
        self.assertFalse(list(search.errors(record)))
        self.assertIsNone(record["mentions"][0]["search_form"])
        self.assertEqual(record["mentions"][0]["literal"], "[...]")
        self.assertEqual(record["qualifications"][0]["targets"], [self.other])
        self.assertEqual(record["qualifications"][1]["null_reason"], "unreadable")
        self.assertEqual(record["document"]["important_uncertainty"], ["q2"])
        self.assertEqual(record["document"]["supersedes"]["sha256"], digest(self.raw))
        self.assertIsNone(amendments.successor(raw, self.text))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            amendments.successor(self.raw, self.text + b"\n")
        self.doc["revision"] += 1
        self.assertIsNone(amendments.successor(encode(self.record), self.text))

    def test_no_guessing_or_detaching_branches(self):
        repair, plan = self.actions["unreadable"]
        example = deepcopy(self.record)
        example["mentions"][0]["search_form"] = "ur-x"
        with self.assertRaisesRegex(ValueError, "unreadable"):
            repair(example, plan)
        self.record["qualifications"][0]["alternatives"] = {"options": []}
        with self.assertRaisesRegex(ValueError, "branch-dependent"):
            repair(self.record, plan)

    def test_declared_amendment_must_replay(self):
        raw, edits = amendments.successor(self.raw, self.text)
        row = selection.envelope(raw, number=1)
        prior = digest(self.raw)
        source = dict(source_id="P000001", current_version_hash=prior,
                      ledger=dict(canonical=dict(original_hash=digest(self.text))))
        versions = {prior: selection.envelope(self.raw), digest(raw): row}
        step = selection.revision(row, "maintenance.amendments", "Remove gap-only key.",
                                  kind="encoding", edits=edits)
        args = (source, [step], versions, self.text, {}, {})
        self.assertEqual(selection.check_steps(*args), digest(raw))
        step["edits"]["unreadable"][0]["id"] = "other"
        with self.assertRaisesRegex(ValueError, "reproduce"):
            selection.check_steps(*args)

    def test_multiple_amendments_follow_the_version_chain(self):
        def label(record, text, original):
            record["reasoning"][0]["text"] = text
            return [text]

        first, _ = amendments.successor(self.raw, self.text)
        later = {("P000001", digest(first)): {"label": (label, "Updated explanation.")}}
        # Register in reverse order. The predecessor, not file order, controls.
        registry = {**later, **amendments.plans()}
        store = selection.Inventory.__new__(selection.Inventory)
        store.steps = {"P000001": []}
        store.records = {"P000001": selection.envelope(self.raw, number=1)}
        store.sources = {"P000001": {"ledger": {"canonical": {"original_hash": digest(self.text)}}}}
        store.witnesses = {("P000001", digest(self.text)): self.text}
        store.archive = {}
        with patch.object(amendments, "plans", return_value=registry):
            store.amend()
            store.amend()
            self.assertEqual([s["predecessor"] for s in store.steps["P000001"]],
                             [digest(self.raw), digest(first)])
            self.assertEqual(len(store.archive), 2)
            self.assertEqual(canonical(store.records["P000001"]["record_json"].encode())
                             ["reasoning"][0]["text"], "Updated explanation.")
            registry[("P000001", "f" * 64)] = self.actions
            with self.assertRaisesRegex(ValueError, "predecessor"):
                store.amend()
