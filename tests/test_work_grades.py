from copy import deepcopy
from unittest import TestCase

from maintenance import work_grades
from maintenance.author import RecordBuilder


class WorkGradeTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 3(u) la2 1(disz) geme2 a2 1/2(disz)\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.original = b.anchor(2, 0, 6)
        self.grade = b.anchor(2, 1, 6)
        head = b.anchor(2, 3, 4)
        self.item = dict(id="item", type_id="personnel", native_term_id="atf:geme2", designation=[head],
                         attributes=dict(grade=dict(value=b.native_unit([self.grade]), evidence=[self.grade])))
        self.count = dict(id="count", subject_ref="item", function="amount",
                          expression=dict(terms=[dict(op="add", number="30", unit="count"),
                                                 dict(op="subtract", number="1", unit="count")]),
                          adopted=dict(components={"count": "29"}, dimension="count", standard_ref=None))
        self.record["entries"].append(dict(id="entry", items=[self.item], measurements=[self.count]))
        self.record["qualifications"].append(dict(id="claim", support="well_supported", reasoning_ref="note",
                                                  targets=[dict(record_id="item", field="/attributes/grade")]))
        self.record["reasoning"].append(dict(id="note", evidence_refs=[self.original], text="Half-work class."))
        self.step = dict(item="item", entry="entry", measure="count", count="29", line=2, pos=4, prior=self.grade,
                         words=["3(u)", "la2", "1(disz)", "geme2", "a2", "1/2(disz)"],
                         reason=work_grades._REASON, claim="claim", basis="Half-work class.")

    def test_limit_grade_to_fraction(self):
        old = deepcopy(self.count)
        edit, = work_grades.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.count, old)
        self.assertEqual(self.item["attributes"]["grade"],
                         dict(value="atf:a2%201%2F2%28disz%29", evidence=[edit["new_anchor"]]))

    def test_reject_changed_grade_and_subtraction(self):
        for step in (dict(self.step, pos=3), dict(self.step, prior=self.original),
                     dict(self.step, count="30"), dict(self.step, basis="Other.")):
            prior = deepcopy(self.record)
            with self.assertRaises(ValueError):
                work_grades.repair(self.record, [step], self.raw)
            self.assertEqual(prior, self.record)
        self.count["expression"]["terms"][1]["op"] = "add"
        with self.assertRaises(ValueError):
            work_grades.repair(self.record, [self.step], self.raw)
