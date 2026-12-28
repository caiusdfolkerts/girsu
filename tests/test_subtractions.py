"""Replaying an explicit subtraction must leave native quantities unchanged."""

from copy import deepcopy
import unittest

from maintenance import subtractions
from maintenance.accounts import expression_components
from maintenance.storage import canonical, digest, encode
from maintenance.validator import _witness


class SubtractionTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P123456 = example\n1. 1(gesz2) 2(u) la2 3(asz) 2(barig) gur\n"
        self.doc = dict(source_id="P123456", evidence=[])
        self.bind(self.raw)
        for key, start, end in (("whole", 0, 6), ("net", 0, 4), ("other", 4, 5)):
            self.doc["evidence"].append(dict(id=key, spans=[
                dict(line=2, token_start=start, token_end=end)]))
        self.term = dict(id="term", op="add", number="77", unit="gur", evidence=["net"])
        self.other = dict(id="barig", op="add", number="2", unit="barig", evidence=["other"])
        self.expr = dict(id="expr", rule="native_vector", terms=[self.term, self.other])
        self.measure = dict(id="amount", function="amount", evidence=["whole"],
                            expression=self.expr, adopted=dict(components={"gur": "77", "barig": "2"}))
        self.record = dict(document=self.doc, entries=[dict(measurements=[self.measure])],
                           qualifications=[], reasoning=[])
        self.step = ["term", "amount", "net", 2, 0, 2, 4, "gur", "80", "3"]

    def bind(self, original):
        self.raw = original
        self.doc["source_version"] = dict(sha256=digest(original), bytes=len(original))

    def apply(self):
        return subtractions.repair(self.record, [self.step], self.raw)

    def test_operator_and_subtrahend_share_one_anchor(self):
        prior = deepcopy(self.measure)
        edits = self.apply()
        self.assertEqual(canonical(encode(edits)), edits)
        self.assertEqual(edits[0]["prior"], prior["expression"]["terms"][0])
        self.assertEqual(self.measure["adopted"], prior["adopted"])
        self.assertEqual(expression_components(self.expr), prior["adopted"]["components"])
        terms = self.expr["terms"]
        self.assertEqual([(t["number"], t["op"], t["unit"]) for t in terms],
                         [("80", "add", "gur"), ("3", "subtract", "gur"), ("2", "add", "barig")])
        self.assertEqual(terms[0]["id"], "term")
        self.assertEqual(terms[-1], self.other)
        words, _ = _witness(self.doc, self.raw)
        self.assertEqual([words[t["evidence"][0]] for t in terms],
                         ["1(gesz2) 2(u)", "la2 3(asz)", "2(barig)"])
        self.assertEqual(words["net"], "1(gesz2) 2(u) la2 3(asz)")
        with self.assertRaises(ValueError):
            self.apply()

    def test_net_check_distinguishes_leading_operator_and_balance_label(self):
        self.assertIn("separate operands", next(subtractions.errors(self.record, self.raw)))
        self.apply()
        self.assertFalse(list(subtractions.errors(self.record, self.raw)))
        for phrase in ("la2 1(disz)", "gur la2 1(disz)", "2(u) la2-ia3 1(disz)", "2(u) la2 x"):
            self.assertFalse(subtractions.embedded(phrase, "count"))
        self.assertTrue(subtractions.embedded("[5(u) la2] 2(disz)#", None))

    def test_reject_held_referenced_and_inconsistent_values(self):
        self.record["qualifications"] = [dict(targets=[dict(record_id="term", field="/number")])]
        with self.assertRaises(ValueError):
            self.apply()
        self.record["qualifications"] = []
        self.record["reasoning"] = [dict(premise_refs=["term"])]
        with self.assertRaises(ValueError):
            self.apply()
        self.record["reasoning"] = []
        self.measure["adopted"]["components"]["gur"] = "83"
        with self.assertRaises(ValueError):
            self.apply()
        self.measure["adopted"] = None
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_balance_labels_restorations_or_changed_operands(self):
        original = self.raw
        for spelling in (b"la2-ia3", b"la2?", b"[la2]", b"<<la2>>", b"u3"):
            self.bind(original.replace(b"la2", spelling))
            with self.subTest(spelling=spelling), self.assertRaises(ValueError):
                self.apply()
        self.bind(original.replace(b"2(u)", b"3(u)"))
        with self.assertRaises(ValueError):
            self.apply()
        self.bind(original)
        self.step[-2:] = ["79", "2"]  # Same difference, different signs.
        with self.assertRaises(ValueError):
            self.apply()

    def test_preserve_native_unit_binding(self):
        self.step[7] = self.term["unit"] = "atf:gur"
        self.doc["evidence"].append(dict(id="unit", spans=[dict(line=2, token_start=5, token_end=6)]))
        self.term["unit_evidence"] = ["unit"]
        self.measure["adopted"]["components"] = {"atf:gur": "77", "barig": "2"}
        self.apply()
        for term in self.expr["terms"][:2]:
            self.assertEqual(term["unit_evidence"], ["unit"])
