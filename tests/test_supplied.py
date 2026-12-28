from copy import deepcopy
from unittest import TestCase

from maintenance import supplied
from maintenance.author import RecordBuilder


class Restorations(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 1(disz) [ur-ki]\n2. uri{ki}-<sze3> gen-na\n"
        b = RecordBuilder("P999998", self.text)
        self.anchor = b.anchor(2, 1, 2)
        self.mention = b.mention("person", [self.anchor], "body", "ur-ki")
        self.target = dict(record_id=self.mention, field="/search_form")
        self.step = dict(targets=[[self.mention, "/search_form", "ur-ki"]],
                         marks=[[2, 1, 2, "[ur-ki]", "restored"]], refs=[self.anchor],
                         text="The personal key relies on the editorial supply.", premises=[])
        self.b = b

    def apply(self):
        return supplied.repair(self.b.record, [self.step], self.text)

    def test_exact_key_and_literal_survive(self):
        before = deepcopy(self.b.record)
        self.apply()
        self.assertEqual(self.b.record["mentions"], before["mentions"])
        self.assertEqual(self.b.record["document"], before["document"])
        q, = self.b.record["qualifications"]
        self.assertEqual(q["targets"], [self.target])
        self.assertEqual(q["reading_marks"], [dict(evidence_ref=self.anchor, condition="restored")])
        self.assertEqual(self.b.record["reasoning"][0]["evidence_refs"], [self.anchor])
        with self.assertRaisesRegex(ValueError, "assessed"):
            self.apply()

    def test_share_only_compatible_assessment(self):
        claim = self.b.qualify([dict(record_id=self.mention, field="/kind")], "well_supported",
                               ["meaning"], "Supplied person and name.", [self.anchor])
        self.step["extend"] = claim
        q, = self.b.record["qualifications"]
        q["support"] = "ambiguous"
        with self.assertRaisesRegex(ValueError, "competing"):
            self.apply()
        q["support"] = "well_supported"
        self.apply()
        self.assertEqual(len(self.b.record["qualifications"]), 1)
        self.assertEqual(q["impact"], ["meaning", "evidence_dependence"])
        self.assertEqual(q["targets"][-1], self.target)

    def test_assess_already_qualified_target_once(self):
        claim = self.b.qualify([self.target], "well_supported", ["meaning"],
                               "The personal name is supplied.", [self.anchor])
        self.step = dict(extend=claim, targets=[], assessed=self.step["targets"], marks=self.step["marks"])
        self.step["assessed"][0][2] = "ki"
        with self.assertRaisesRegex(ValueError, "changed predicate"):
            self.apply()
        self.step["assessed"][0][2] = "ur-ki"
        self.apply()
        q, = self.b.record["qualifications"]
        self.assertEqual(q["targets"], [self.target])
        self.assertEqual(q["impact"], ["meaning", "evidence_dependence"])
        self.assertEqual(q["reading_marks"], [dict(evidence_ref=self.anchor, condition="restored")])
        with self.assertRaisesRegex(ValueError, "unmarked"):
            self.apply()

    def test_wrong_form_mark_or_original(self):
        self.step["marks"][0][-1] = "queried"
        with self.assertRaisesRegex(ValueError, "notation"):
            self.apply()
        self.step["targets"][0][-1] = "ur"
        with self.assertRaisesRegex(ValueError, "changed"):
            self.apply()
        self.text += b"\n"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.apply()


class QueriedNumeralTests(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 2(barig)? [...] 1(ban2)\n"
        b = RecordBuilder("P999998", self.text)
        self.anchor = b.anchor(2, 0, 1)
        self.term = dict(id="term", number="2", unit="barig", evidence=[self.anchor])
        self.measure = dict(id="m", adopted=None, expression=dict(terms=[self.term]))
        b.record["entries"].append(dict(id="posting", measurements=[self.measure]))
        b.qualify([dict(record_id="m", field="/adopted")], "unresolved", ["meaning"],
                  "A gap interrupts the expression.", [self.anchor])
        self.record = b.record
        self.step = dict(measurement="m", term="term", unit="barig", refs=[self.anchor],
                         mark=[2, 0, 1, "2(barig)?", "queried"],
                         targets=[["term", "/number", "2"], ["term", "/unit", "barig"]],
                         text="The edition queries the first rank independently of the gap.")

    def apply(self):
        return supplied.queries(self.record, [self.step], self.text)

    def test_query_on_operand_survives_whole_amount_hold(self):
        before = deepcopy(self.record["entries"])
        edit, = self.apply()
        self.assertEqual(self.record["entries"], before)
        q = self.record["qualifications"][-1]
        self.assertEqual(q["support"], "ambiguous")
        self.assertEqual(q["targets"], edit["targets"])
        self.assertEqual(q["reading_marks"], [dict(condition="queried", evidence_ref=self.anchor)])
        self.assertIn(q["id"], self.record["document"]["important_uncertainty"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_usable_amount_deleted_reading_and_unmarked_neighbor(self):
        self.measure["adopted"] = {"dimension": "capacity"}
        with self.assertRaises(ValueError):
            self.apply()
        self.measure["adopted"] = None
        self.term["deleted"] = True
        with self.assertRaises(ValueError):
            self.apply()
        self.term.pop("deleted")
        self.step["mark"] = [2, 2, 3, "1(ban2)", "queried"]
        with self.assertRaisesRegex(ValueError, "outside"):
            self.apply()

    def test_missing_independent_hold(self):
        self.record["qualifications"] = []
        with self.assertRaisesRegex(ValueError, "held"):
            self.apply()
