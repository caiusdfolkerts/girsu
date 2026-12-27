"""V1 determinative repairs apply only to assessed source-local spellings."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import determinatives
from maintenance.storage import digest, encode


class DeterminativeTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. sza3 gu2-ab-ba{ki#}\n"
        witness = digest(self.text)
        source = dict(bytes=len(self.text), sha256=witness)
        evidence = dict(id="ev1", spans=[dict(line=2, token_start=1, token_end=2)])
        document = dict(source_id="P123456", source_version=source, evidence=[evidence])
        self.mention = dict(id="m1", kind="place", literal="gu2-ab-ba{ki#}",
                            search_form="gu2-ab-ba", evidence=["ev1"])
        self.target = dict(record_id="m1", field="/search_form")
        self.q = dict(id="q1", support="well_supported", targets=[self.target],
                      reasoning_ref="reason1", impact=["evidence_dependence"])
        self.note = dict(id="reason1", text="The key omits the place marker.", evidence_refs=["ev1"])
        self.record = dict(document=document, mentions=[self.mention],
                           qualifications=[self.q], reasoning=[self.note])
        self.raw = encode(self.record)
        self.decision = determinatives.Decision(
            "gu2-ab-ba{ki#}", "gu2-ab-ba", "gu2-ab-ba{ki}", "{ki}", "reason1",
            "The local Guabba reading retains the marked place determinative.")
        self.edits = {"m1": self.decision}
        self.plan = {"P123456": (digest(self.raw), witness, self.edits)}

    def test_scoped_restoration_and_regression(self):
        with patch.object(determinatives, "decisions", return_value=self.plan):
            self.assertIn("m1/search_form", next(determinatives.errors(self.record, self.text)))
            self.record["unrelated_edit"] = "preserved"
            expected = deepcopy(self.record)
            expected["mentions"][0]["search_form"] = self.decision.result
            expected["reasoning"][0]["text"] = self.decision.text
            edits = determinatives.repair(self.record, self.raw, self.text)
            self.assertEqual(self.record, expected)
            self.assertEqual([x[0] for x in edits], ["/mentions/0/search_form", "/reasoning/0/text"])
            self.assertFalse(list(determinatives.errors(self.record, self.text)))
            self.assertFalse(determinatives.repair(self.record, encode(self.record), self.text))
            self.mention["search_form"] = self.decision.prior
            self.assertIn("{ki}", next(determinatives.errors(self.record, self.text)))

    def test_version_binding_and_literal(self):
        with patch.object(determinatives, "decisions", return_value=self.plan):
            self.assertFalse(determinatives.repair(self.record, b"other", self.text))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                determinatives.repair(self.record, self.raw, self.text + b"\n")
            self.mention["literal"] = "gu2-ab-ba{ki}"
            with self.assertRaisesRegex(ValueError, "changed determinative"):
                determinatives.repair(self.record, self.raw, self.text)
            self.assertFalse(list(determinatives.errors(self.record, self.text)))

    def test_no_override_of_candidate_or_unassessed_reading(self):
        with patch.object(determinatives, "decisions", return_value=self.plan):
            for state in ("ambiguous", "unresolved", "alternative", "unassessed"):
                record = deepcopy(self.record)
                q = record["qualifications"][0]
                if state == "alternative":
                    assignment = dict(target=self.target, value=self.decision.result)
                    q["alternatives"] = dict(options=[dict(assignments=[assignment])])
                elif state == "unassessed":
                    record["qualifications"].clear()
                else:
                    q["support"] = state
                self.assertFalse(list(determinatives.errors(record, self.text)))
                with self.assertRaisesRegex(ValueError, "changed determinative"):
                    determinatives.repair(record, self.raw, self.text)
                self.assertEqual(record["mentions"], self.record["mentions"])

    def test_notes_and_set_of_occurrences_are_bound_before_any_edit(self):
        with patch.object(determinatives, "decisions", return_value=self.plan):
            self.note["text"] = "A later assessment."
            with self.assertRaisesRegex(ValueError, "changed segmentation"):
                determinatives.repair(self.record, self.raw, self.text)
            self.assertEqual(self.mention["search_form"], self.decision.prior)
            self.edits.clear()
            self.edits["m2"] = self.decision
            self.assertFalse(list(determinatives.errors(self.record, self.text)))
            with self.assertRaisesRegex(ValueError, "missing determinative"):
                determinatives.repair(self.record, self.raw, self.text)

    def test_reviewed_population_excludes_phonetic_glosses_and_manual_cases(self):
        plans = determinatives.decisions()
        self.assertNotIn("P128584", plans)
        self.assertNotIn("P316068", plans)
        items = [d for _, _, edits in plans.values() for d in edits.values()]
        self.assertEqual((len(plans), len(items), sum(bool(d.text) for d in items)), (35, 53, 17))
        self.assertEqual({d.omitted for d in items}, {"{d}", "{ki}", "{gesz}", "{d},{ki}"})
