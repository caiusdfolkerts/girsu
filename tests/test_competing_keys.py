from copy import deepcopy
from unittest import TestCase

from maintenance import competing_keys, defaults, selection
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class CompetingKeyTests(TestCase):
    def setUp(self):
        self.original = b"&P000001 = Example\n1. ki lu2?-a-ta\n"
        self.key = dict(record_id="m", field="/search_form")
        self.record = dict(
            document=dict(source_id="P000001", revision=1, important_uncertainty=["q2"],
                          source_version=dict(sha256=digest(self.original), bytes=len(self.original)),
                          evidence=[dict(id="word", spans=[dict(line=2, token_start=1, token_end=2)]),
                                    dict(id="line", spans=[dict(line=2, token_start=0, token_end=2)])]),
            entries=[], relations=[],
            mentions=[dict(id="m", literal="lu2?-a-ta", search_form="lu2-a", kind="person",
                           evidence=["word"])],
            qualifications=[
                dict(id="q1", support="well_supported", reasoning_ref="r1",
                     targets=[self.key.copy()], impact=["evidence_dependence"]),
                dict(id="q2", support="ambiguous", reasoning_ref="r2",
                     targets=[self.key.copy()], impact=["meaning"])],
            reasoning=[dict(id="r1", text="The outer -ta belongs to the source clause.",
                            evidence_refs=["line"], premise_refs=[]),
                       dict(id="r2", text="The initial sign is queried.",
                            evidence_refs=["word"], premise_refs=[])])
        self.step = dict(mention="m", keep="q2", drop=["q1"], context=[], mode="hold",
                         reason="The initial sign is queried within the name before external -ta.")
        self.step["pin"] = competing_keys.binding(self.record, self.step)

    def test_single_candidate(self):
        competing_keys.repair(self.record, [self.step], self.original)
        ix = local_index(self.record)
        self.assertIsNone(ix["m"]["search_form"])
        self.assertEqual(ix["m"]["literal"], "lu2?-a-ta")
        self.assertNotIn("q1", ix)
        self.assertNotIn("r1", ix)
        self.assertEqual(ix["r2"]["evidence_refs"], ["word", "line"])
        self.assertEqual(ix["q2"]["alternatives"], dict(exhaustive=False, options=[
            dict(id="spelling_m", assignments=[dict(target=self.key, value="lu2-a")])]))
        row = defaults.materialize(selection.envelope(encode(self.record), number=1), self.original)
        self.assertEqual(row["branches"][0]["status"], "held")
        self.assertIsNone(local_index(row["record"])["m"]["search_form"])
        with self.assertRaises(ValueError):
            competing_keys.repair(self.record, [self.step], self.original)

    def test_suffix_only(self):
        self.original = b"&P000001 = Example\n1. ki lu2-a-[ta]\n"
        self.record["document"]["source_version"] = dict(sha256=digest(self.original),
                                                         bytes=len(self.original))
        ix = local_index(self.record)
        ix["m"]["literal"] = "lu2-a-[ta]"
        ix["r2"]["text"] = "The ending is restored."
        self.step.update(mode="retain", reason="Only the external -ta is restored.")
        self.step["pin"] = competing_keys.binding(self.record, self.step)
        competing_keys.repair(self.record, [self.step], self.original)
        self.assertEqual(ix["m"]["search_form"], "lu2-a")
        self.assertEqual(ix["q2"]["support"], "well_supported")
        self.assertNotIn("alternatives", ix["q2"])

    def test_atomic_rejection(self):
        for key, value in (("targets", [self.key, dict(record_id="m", field="/kind")]),
                           ("reading_marks", [dict(evidence_ref="word", condition="queried")]),
                           ("alternatives", {})):
            trial = deepcopy(self.record)
            trial["qualifications"][0][key] = value
            before = deepcopy(trial)
            with self.subTest(key=key), self.assertRaises(ValueError):
                competing_keys.repair(trial, [self.step], self.original)
            self.assertEqual(trial, before)
        with self.assertRaises(ValueError):
            competing_keys.repair(self.record, [self.step], self.original + b"\n")
        with self.assertRaises(ValueError):
            competing_keys.repair(self.record, [self.step, self.step], self.original)
        self.record["reasoning"][0]["text"] = "Different case assessment."
        with self.assertRaises(ValueError):
            competing_keys.repair(self.record, [self.step], self.original)
