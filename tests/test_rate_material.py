from copy import deepcopy
import unittest

from maintenance import rate_material
from maintenance.storage import digest


def anchor(key, line, left, right):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=right)])


class RateMaterialTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. 2(disz) udu 1(barig)-ta\n2. sze-bi 3(barig)\n"
        self.item = dict(id="grain", designation=["word"], native_term_id="atf:sze-bi", type_id="barley")
        self.amount = dict(id="amount", subject_ref="total", function="amount",
                           expression=dict(id="vector", terms=[dict(id="term", evidence=["amt"])]))
        self.rate = dict(id="rate", subject_ref="grain", function="rate",
                         expression=dict(id="norm", terms=[dict(id="coefficient", evidence=["per"])]),
                         adopted=dict(numerator=dict(dimension="capacity", components=dict(barig="1")),
                                      population_ref="sheep"))
        anchors = [anchor("per", 2, 2, 3), anchor("amt", 3, 1, 2), anchor("word", 3, 0, 1)]
        self.doc = dict(source_id="P000001", evidence=anchors,
                        source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)))
        self.record = dict(
            document=self.doc, qualifications=[], relations=[], reasoning=[],
            entries=[dict(id="detail", items=[dict(id="sheep"), self.item], measurements=[self.rate]),
                     dict(id="recap", items=[dict(self.item, id="total")], measurements=[self.amount])])
        self.step = ["grain", "rate", "amount", "amount", "sheep", ["per", "word"], None,
                     "The immediately following barley counterpart supplies the material."]

    def apply(self):
        return rate_material.repair(self.record, [self.step], self.raw)

    def test_inferred_type_does_not_infer_a_result_or_duplicate_the_noun(self):
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["entries"][1], before["entries"][1])
        self.assertEqual(self.rate, before["entries"][0]["measurements"][0])
        self.assertEqual(self.item, dict(id="grain", type_id="barley", designation=None, native_term_id=None))
        claim, = self.record["qualifications"]
        self.assertEqual(claim["targets"], [dict(record_id="grain", field="/type_id")])
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], ["per", "word"])

    def test_existing_claim_is_preserved(self):
        self.step[6] = "q"
        claim = dict(id="q", support="well_supported", targets=[dict(record_id="grain", field="/type_id")])
        self.record["qualifications"].append(claim)
        self.apply()
        self.assertEqual(self.record["qualifications"], [claim])
        self.assertFalse(self.record["reasoning"])

    def test_cannot_borrow_a_heading_or_use_unsupported_type(self):
        self.step[5] = ["per"]
        with self.assertRaisesRegex(ValueError, "support"):
            self.apply()
        self.step[5].append("word")
        self.doc["evidence"][1] = anchor("amt", 2, 2, 3)
        with self.assertRaisesRegex(ValueError, "counterpart"):
            self.apply()

    def test_preserve_shared_subject_guarded_rate_and_other_population(self):
        self.amount["subject_ref"] = "grain"
        with self.assertRaisesRegex(ValueError, "disputed rate"):
            self.apply()
        self.amount["subject_ref"] = "total"
        self.record["qualifications"] = [dict(id="q", support="ambiguous",
                                               targets=[dict(record_id="coefficient", field="/number")])]
        with self.assertRaisesRegex(ValueError, "disputed rate"):
            self.apply()
        self.record["qualifications"].clear()
        self.rate["adopted"]["population_ref"] = "other"
        with self.assertRaisesRegex(ValueError, "disputed rate"):
            self.apply()
