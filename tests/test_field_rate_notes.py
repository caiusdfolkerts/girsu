from copy import deepcopy
from unittest import TestCase

from maintenance import field_rate_notes as notes
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FieldRateNoteTests(TestCase):
    def setUp(self):
        word = "2(disz) engar 2(esze3) 3(iku) GAN2"
        self.original = f"&P999998 = test\n1. {word}\n".encode()
        b = RecordBuilder("P999998", self.original)
        self.r = b.record
        ref = b.anchor(2, 0, 5)
        self.rate = dict(id="m1", function="rate", expression={"rule": "native_vector"},
                         adopted=dict(population_ref="i1", numerator=dict(
                             dimension="area", components={"esze3": "2", "iku": "3"}, standard_ref=None),
                             denominator=dict(dimension="count", components={"count": "1"}, standard_ref=None)))
        self.r["entries"].append(dict(id="e1", items=[dict(id="i1", type_id="personnel")],
                                      measurements=[self.rate]))
        self.r["qualifications"].append(dict(id="q1", reasoning_ref="r1", support="well_supported",
                                             targets=[dict(record_id="m1", field="/adopted")]))
        self.r["reasoning"].append(dict(id="r1", evidence_refs=[ref], premise_refs=[], text="9 iku each"))
        self.step = dict(reason="r1", claim="q1", prior="9 iku each",
                         anchors=[[ref, 2, word]], context=["i1", "m1"], text="2(esze3) 3(iku) per farmer.")
        self.bind()

    def bind(self):
        self.step["pin"] = notes.binding(self.r, local_index(self.r), self.step)

    def test_only_explanation_changes(self):
        expected = deepcopy(self.r)
        expected["reasoning"][0]["text"] = self.step["text"]
        edits = notes.repair(self.r, [self.step], self.original)
        self.assertEqual(self.r, expected)
        self.assertEqual(edits, [dict(id="r1", claim="q1", added=[])])

    def test_wrong_version_vector_or_explanation(self):
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original + b" ")
        with self.assertRaises(ValueError):
            notes.repair(self.r, [dict(self.step, text="9 iku each.")], self.original)
        self.rate["adopted"]["numerator"]["components"]["esze3"] = "1"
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

    def test_change_in_basis_even_if_rebound(self):
        self.rate["adopted"]["denominator"]["components"]["count"] = "2"
        self.bind()
        with self.assertRaises(ValueError):
            notes.repair(self.r, [self.step], self.original)
