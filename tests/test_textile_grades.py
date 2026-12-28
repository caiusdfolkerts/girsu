from copy import deepcopy
from unittest import TestCase

from maintenance import textile_grades
from maintenance.author import RecordBuilder


class TextileGradeTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 3(disz) tug2 guz-za 4(disz)-kam us2\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.word = b.anchor(2, 1, 5)
        count = b.anchor(2, 0, 1)
        self.item = dict(id="item", type_id="textile", designation=[self.word],
                         native_term_id="atf:tug2%20guz-za%204%28disz%29-kam%20us2")
        self.amount = dict(id="amount", subject_ref="item", function="amount",
                           expression=dict(terms=[dict(evidence=[count])]),
                           adopted=dict(dimension="count", components={"count": "3"}))
        self.record["entries"].append(dict(id="entry", items=[self.item], measurements=[self.amount]))
        self.step = dict(entry="entry", item="item", prior=None, at=[2, 1], measures=["amount"],
                         designation=[self.word], context=[], heads=["tug2", "guz-za", "4(disz)-kam", "us2"],
                         words=["3(disz)", "tug2", "guz-za", "4(disz)-kam", "us2"],
                         reason=textile_grades._reading("4(disz)-kam us2"))

    def test_exact_grade_only(self):
        before = deepcopy(self.amount)
        edit, = textile_grades.repair(self.record, [self.step], self.raw)
        grade = self.item["attributes"]["grade"]
        self.assertEqual(grade, dict(value="atf:4%28disz%29-kam%20us2", evidence=[edit["new_anchor"]]))
        self.assertEqual(self.amount, before)
        self.assertEqual(self.item["designation"], [self.word])
        self.assertEqual(self.record["qualifications"][0]["targets"],
                         [dict(record_id="item", field="/attributes/grade/value")])

    def test_existing_quality_and_reused_evidence(self):
        b = RecordBuilder._for_edit(self.record, self.raw)
        ev = b.anchor(2, 3, 5)
        attr = dict(value="atf:4%28disz%29-kam%20us2", evidence=[ev])
        self.item["attributes"] = dict(quality=attr)
        edit, = textile_grades.repair(self.record, [dict(self.step, prior="quality")], self.raw)
        self.assertEqual(self.item["attributes"], dict(grade=attr))
        self.assertIsNone(edit["new_anchor"])

    def test_protect_repeated_or_ambiguous_cloth(self):
        for step in (dict(self.step, at=[2, 0]), dict(self.step, prior="quality"),
                     dict(self.step, words=self.step["words"][:-1])):
            prior = deepcopy(self.record)
            with self.assertRaises((ValueError, KeyError)):
                textile_grades.repair(self.record, [step], self.raw)
            self.assertEqual(prior, self.record)
        self.record["relations"].append(dict(id="r1", type="repeated_representation", members=["amount", "other"]))
        with self.assertRaises(ValueError):
            textile_grades.repair(self.record, [self.step], self.raw)
