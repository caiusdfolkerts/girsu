"""One-day work equivalents retain count notation and the independent day."""

from copy import deepcopy
from unittest import TestCase

from maintenance import work_equivalents
from maintenance.author import RecordBuilder


class WorkEquivalentTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 2(disz) gurusz u4 3(u)-sze3\n"
                    b"2. a2-bi 1(disz) gurusz u4 1(disz)-sze3\n")
        b = RecordBuilder("P999998", self.raw)
        full = b.anchor(3, 0, 5)
        it = b.item("personnel", [b.anchor(3, 2, 3)])
        m = b.quantity(it, [b.term([b.anchor(3, 1, 2)], None)], [full],
                       rule="entity_count", dimension="count", adopt=True)
        day = b.quantity(it, [b.term([b.anchor(3, 4, 5)], "u4")], [full],
                         rule="native_vector", dimension="time", adopt=True, function="duration")
        self.entry = dict(id="e", kind="detail", items=[it], measurements=[m, day])
        b.record["entries"].append(self.entry)
        q = b.qualify([dict(record_id=m["id"], field="/adopted")], "well_supported", ["meaning"],
                      "The second clause writes one despite the discrepancy.", [b.anchor(2, 0, 4), full])
        self.record = b.record
        self.plan = dict(rows=[[m["id"], it["id"], 3, "1", day["id"]]], cue=[3, "a2-bi"],
                         context=[], basis=[q], text="The a2-bi marks the one-day labour counterpart.")

    def reject(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            work_equivalents.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, before)

    def test_function_only_despite_disagreement(self):
        prior = deepcopy(self.record)
        change, = work_equivalents.repair(self.record, self.plan, self.raw)
        m = prior["entries"][0]["measurements"][0]
        self.assertEqual(change["id"], m["id"])
        m["function"] = "relative_work"
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["qualifications"][:-1], prior["qualifications"])
        self.assertEqual(self.record["qualifications"][-1]["targets"],
                         [dict(record_id=m["id"], field="/function")])
        self.reject()

    def test_a_day_without_the_work_cue_is_insufficient(self):
        self.plan["cue"][0] = 2
        self.reject()

    def test_no_new_day_or_lost_operand(self):
        self.plan["rows"][0][-1] = None
        self.reject()
        self.plan["rows"][0][-1] = self.entry["measurements"][1]["id"]
        self.entry["measurements"][0]["adopted"] = None
        self.reject()

    def test_no_reclassification_under_a_hold_or_sum(self):
        q = self.record["qualifications"][0]
        q["support"] = "ambiguous"
        self.reject()
        q["support"] = "well_supported"
        self.entry["membership"] = dict(member_measurement_ids=[self.plan["rows"][0][0]])
        self.reject()
