"""A held spelling may retain a fragment but cannot have an adoption claim."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import amendments, held_spellings
from maintenance.storage import canonical, digest, encode
from maintenance.validator import local_index


class HeldSpellingTests(TestCase):
    def setUp(self):
        self.text = b"&P000001 = Example\n1. ki ur-[...]-ta\n"
        self.target = dict(record_id="m", field="/search_form")
        self.claim = dict(id="q1", support="well_supported", targets=[self.target],
                          reasoning_ref="old", impact=["meaning"])
        self.hold = dict(id="q2", support="unresolved", null_reason="unreadable",
                         targets=[self.target, dict(record_id="m", field="/kind")],
                         reasoning_ref="keep", impact=["meaning"])
        self.note = dict(id="old", text="The adopted key retains the marked spelling.",
                         evidence_refs=["word"], premise_refs=[])
        self.retained = dict(id="keep", text="The internal name is missing.",
                             evidence_refs=["line"], premise_refs=[])
        self.record = dict(
            document=dict(source_id="P000001", revision=2, important_uncertainty=["q2"],
                          source_version=dict(sha256=digest(self.text), bytes=len(self.text)),
                          evidence=[dict(id=k, spans=[dict(line=2, token_start=a, token_end=2)])
                                    for k, a in (("word", 1), ("line", 0))]),
            mentions=[dict(id="m", kind=None, literal="ur-[...]-ta", search_form=None,
                           evidence=["word"])],
            qualifications=[self.claim, self.hold], reasoning=[self.note, self.retained])
        self.step = dict(mention="m", claim="q1", hold="q2")
        self.step["binding"] = held_spellings._binding(local_index(self.record), self.step)

    def test_pins(self):
        pins = held_spellings.decisions()
        self.assertEqual(len(pins), 60)
        self.assertEqual(sum(len(plan) for _, plan in pins.values()), 94)
        for version, plan in pins.values():
            self.assertRegex(version, r"^[a-f0-9]{64}$")
            self.assertEqual(len({step["mention"] for step in plan}), len(plan))
            for step in plan:
                self.assertRegex(step["binding"], r"^[a-f0-9]{64}$")

    def test_dispatch_preserves_hold_and_evidence(self):
        prior = encode(self.record)
        plans = {("P000001", digest(prior)): {"held_spellings": (held_spellings.repair, [self.step])}}
        with patch.object(amendments, "plans", return_value=plans):
            final, edits = amendments.successor(prior, self.text)
            self.assertIsNone(amendments.successor(final, self.text))
        self.assertEqual(edits["held_spellings"][0]["claim"], "q1")
        self.record.update(qualifications=[self.hold], reasoning=[self.retained])
        self.retained["evidence_refs"].append("word")
        self.record["document"].update(revision=3, supersedes=dict(
            source_id="P000001", revision=2, bytes=len(prior), sha256=digest(prior)))
        self.assertEqual(canonical(final), self.record)

    def test_refuses_changed_witness_and_assessments_before_mutating(self):
        for field, value in (("search_form", "ur"), ("literal", "ur-...-ta")):
            record = deepcopy(self.record)
            record["mentions"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                held_spellings.repair(record, [self.step], self.text)
        for field, value in (("targets", self.hold["targets"]), ("reading_marks", []),
                             ("alternatives", {})):
            record = deepcopy(self.record)
            record["qualifications"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                held_spellings.repair(record, [self.step], self.text)
        with self.assertRaises(ValueError):
            held_spellings.repair(self.record, [self.step], self.text + b"\n")
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            held_spellings.repair(self.record, [self.step, self.step], self.text)
        self.assertEqual(self.record, before)

    def test_rejects_shared_or_dependent_reason(self):
        for field, value in (("premise_refs", ["p"]), ("supporting_evidence_refs", ["a"])):
            record = deepcopy(self.record)
            record["reasoning"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                held_spellings.repair(record, [self.step], self.text)
        self.record["qualifications"].append(dict(id="q3", reasoning_ref="old"))
        with self.assertRaises(ValueError):
            held_spellings.repair(self.record, [self.step], self.text)
