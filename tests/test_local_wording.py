from copy import deepcopy
from unittest import TestCase

from maintenance import local_wording as notes
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class LocalWordingTests(TestCase):
    def setUp(self):
        word = "2(gesz2) [...] udu# [1(disz)] sila3#"
        self.original = f"&P999998 = test\n1. {word}\n".encode()
        b = RecordBuilder("P999998", self.original)
        self.r = b.record
        ref = b.anchor(2, 0, 5)
        self.count = dict(id="m1", subject_ref="i1", function="amount", adopted=None,
                          expression=dict(rule="entity_count", terms=[
                              dict(op="add", number="120"), dict(op="add", number=None)]))
        rate = dict(id="m2", subject_ref="i2", function="rate", adopted=dict(population_ref="i1"))
        self.r["entries"].append(dict(id="e1", evidence=[ref], action=dict(type="assessment"),
                                      items=[dict(id="i1", type_id="sheep"), dict(id="i2", type_id="barley")],
                                      measurements=[self.count, rate]))
        self.r["qualifications"].append(dict(id="q1", reasoning_ref="r1", support="well_supported",
                                             targets=[dict(record_id="i1", field="/type_id")]))
        self.r["reasoning"].append(dict(id="r1", evidence_refs=[ref], premise_refs=[], text="Ten-minus1"))
        self.step = dict(reason="r1", claim="q1", prior="Ten-minus1", anchors=[[ref, 2, word]],
                         entries=["e1"], text="The full count remains unknown.")
        self.bind()

    def bind(self):
        self.step["pin"] = notes.binding(self.r, local_index(self.r), self.step)

    def test_only_explanation_changes(self):
        expected = deepcopy(self.r)
        expected["reasoning"][0]["text"] = self.step["text"]
        edits = notes.repair(self.r, [self.step], self.original)
        self.assertEqual(self.r, expected)
        self.assertEqual(edits, [dict(id="r1", claim="q1")])

    def test_wrong_version_or_explanation(self):
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original + b" ")
        with self.assertRaises(ValueError):
            notes.repair(self.r, [dict(self.step, text="The full count is 120.")], self.original)
        self.count["expression"]["terms"][0]["number"] = "60"
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original)
        self.assertEqual(self.r["reasoning"][0]["text"], self.step["prior"])

    def test_repeated_shared_or_nonlocal(self):
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step, self.step], self.original)
        self.step["anchors"][0][1] = 3
        self.bind()
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original)
        self.step["anchors"][0][1] = 2
        self.bind()
        self.r["qualifications"].append(dict(self.r["qualifications"][0], id="q2"))
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original)

    def test_refuse_new_arithmetic_even_if_rebound(self):
        self.count["expression"]["terms"][1]["number"] = "1"
        self.bind()
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original)

    def test_guard_all_before_any_edit(self):
        other = deepcopy(self.step)
        other["reason"] = "r2"
        other["claim"] = "q2"
        self.r["reasoning"].append(dict(self.r["reasoning"][0], id="r2"))
        self.r["qualifications"].append(dict(self.r["qualifications"][0], id="q2", reasoning_ref="r2"))
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step, other], self.original)
        self.assertEqual(self.r["reasoning"][0]["text"], self.step["prior"])
