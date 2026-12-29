"""Small local witnesses for subtraction evidence and its editorial scope."""
from copy import deepcopy
import unittest

from maintenance import corrected_subtractions as cs
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CorrectedSubtractionsTest(unittest.TestCase):
    def fixture(self, case="pair"):
        if case == "pair":
            rows = ["2(gesz'u) 3(gesz2) la2! 1(disz)! nigin2 {gesz}ma-nu",
                    "zi-ga-bi 3(szar2) 5(gesz'u) la2 1(u) sa gi"]
            pos, n = 2, 2
            terms = [(0, 2, "1380", "atf:nigin2"), (3, 4, "1", "atf:nigin2")]
            components = {"atf:nigin2": "1379"}
        elif case == "recap":
            rows = ["8(disz) gin2 la2 igi-6(disz)-gal2"] * 3 + [
                "szunigin 2(disz) ma-na 3(disz) gin2 la2! igi-6(disz)-gal2"]
            pos, n = 5, 5
            terms = [(1, 2, "2", "ma-na"), (3, 4, "3", "gin2"), (6, 7, "1/6", "gin2")]
            components = {"ma-na": "2", "gin2": "17/6"}
        else:
            rows = ["3(u) la2 <1(disz@t)>"]
            pos, n = 1, 2
            terms = [(0, 1, "30", "count"), (2, 3, "1", "count")]
            components = {"count": "29"}
        self.raw = ("&P999999 = Test\n" + "".join(f"{i}. {line}\n" for i, line in enumerate(rows, 1))).encode()
        b = self.b = RecordBuilder("P999999", self.raw)
        anchors = [b.anchor(i, 0, len(row.split())) for i, row in enumerate(rows, 2)]
        source = anchors.pop(n - 2)
        objects = [dict(id="term" + str(i), evidence=[b.anchor(n, start, stop)],
                        number=num, unit=unit, op="add") for i, (start, stop, num, unit) in enumerate(terms)]
        self.term = objects[-1]
        self.term["op"] = "subtract"
        self.m = dict(id="measure1", evidence=[source], function="amount",
                      adopted=dict(components=components),
                      expression=dict(id="expr1", rule="native_vector", terms=objects))
        self.r = b.record
        self.r["entries"].append(dict(id="entry1", measurements=[self.m]))
        targets = [dict(record_id="measure1", field="/adopted")]
        extra = {}
        if case == "pair":
            targets = [dict(record_id="rel1", field="/object_id")]
            extra["reading_marks"] = [dict(condition="editorial_correction", evidence_ref=b.anchor(n, pos, pos + 2))]
        elif case == "supplied":
            targets.append(dict(record_id=self.term["id"], field="/number"))
            extra["reading_marks"] = [dict(condition="editorial_correction", evidence_ref=self.term["evidence"][0])]
        basis = b.qualify(targets, "well_supported", ["meaning"], "Local evidence.",
                          [source, *anchors] if case == "pair" else [source], **extra)
        self.plan = [dict(measurement="measure1", line=n, offset=pos, basis=basis,
                          context=anchors, term=self.term["id"])]

    def reject(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            cs.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, before)

    def test_corrected_pair(self):
        self.fixture()
        old_q = deepcopy(self.r["qualifications"][0])
        event, = cs.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r["qualifications"][0], old_q)
        q = local_index(self.r)[event["assessment"]]
        self.assertEqual([self.b.literal([z["evidence_ref"]]) for z in q["reading_marks"]], ["la2!", "1(disz)!"])
        self.assertEqual([z["field"] for z in q["targets"]], ["/op", "/number", "/adopted"])
        self.assertEqual(self.m["adopted"]["components"], {"atf:nigin2": "1379"})
        self.reject()

    def test_corrected_operator_only(self):
        self.fixture("recap")
        cs.repair(self.r, self.plan, self.raw)
        q, = self.r["qualifications"]
        self.assertEqual([z["field"] for z in q["targets"]], ["/adopted", "/op"])
        mark, = q["reading_marks"]
        self.assertEqual(self.b.literal([mark["evidence_ref"]]), "la2!")
        self.assertIn("evidence_dependence", q["impact"])
        self.reject()

    def test_supplied_number_only(self):
        self.fixture("supplied")
        old_q = deepcopy(self.r["qualifications"])
        cs.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r["qualifications"], old_q)
        self.assertEqual([self.b.literal([v]) for v in self.term["evidence"]], ["la2", "<1(disz@t)>"])
        self.reject()

    def test_reject_held_or_changed_context(self):
        for case in ("pair", "recap", "supplied"):
            self.fixture(case)
            self.m["adopted"] = None
            self.reject()
            self.fixture(case)
            self.r["qualifications"][0]["support"] = "ambiguous"
            self.reject()
            self.fixture(case)
            self.term["number"] = "2"
            self.reject()
            self.fixture(case)
            self.plan[0]["offset"] += 1
            self.reject()
        self.fixture("recap")
        self.plan[0]["context"] *= 2
        self.reject()
        for case in ("pair", "supplied"):
            self.fixture(case)
            del self.r["qualifications"][0]["reading_marks"]
            self.reject()
