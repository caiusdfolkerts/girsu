from copy import deepcopy
from unittest import TestCase

from maintenance import worker_days
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class WorkerDayTests(TestCase):
    def fixture(self, day=1, unit="worker-day", dimension="relative_work"):
        wording = f"a2-bi 3(disz) gurusz u4 {day}(disz)-sze3"
        self.raw = f"&P999999 = Sample\n1. {wording}\n".encode()
        b = self.author = RecordBuilder("P999999", self.raw)
        head, numeral = b.anchor(2, 0, 5), b.anchor(2, 1, 2)
        self.r = r = b.record
        self.m = m = dict(id="m", function="amount", subject_ref="item", evidence=[head],
                          adopted=dict(dimension=dimension, components={unit: "3"}, standard_ref=None),
                          expression=dict(id="expr", rule="native_vector", terms=[
                              dict(id="term", number="3", unit=unit, op="add", evidence=[numeral])]))
        self.e = e = dict(id="entry", kind="detail", part_id="tablet", measurements=[m],
                          items=[dict(id="item", type_id="service", designation=[head],
                                      native_term_id="atf:gurusz")], evidence=[head])
        r["entries"].append(e)
        q = b.qualify([dict(record_id="m", field="/adopted")], "well_supported", ["meaning"],
                      "Labour on an explicit basis.", [head])
        self.plan = dict(rows=[dict(measurement="m", basis=q, lines=[2], wording=[wording])],
                         reason="The one-day basis identifies a labour equivalent.")

    def apply(self):
        self.plan["pin"] = worker_days.binding(self.r, local_index(self.r), self.plan)
        return worker_days.repair(self.r, self.plan, self.raw)

    def test_function_only(self):
        for dimension in ("time", "relative_work"):
            self.fixture(dimension=dimension)
            prior = deepcopy(self.m)
            change, = self.apply()
            self.assertEqual(self.m, dict(prior, function="relative_work"))
            self.assertEqual(change["prior"], "amount")
            self.assertEqual(self.r["qualifications"][-1]["targets"],
                             [dict(record_id="m", field="/function")])
            with self.assertRaises(ValueError):
                worker_days.repair(self.r, self.plan, self.raw)

    def test_require_day_and_worker_unit(self):
        self.fixture(day=3)
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture(unit="count", dimension="count")
        with self.assertRaises(ValueError):
            self.apply()

    def test_preserve_dispute_or_existing_function(self):
        self.fixture()
        self.author.qualify([dict(record_id="m", field="/function")], "well_supported", ["meaning"],
                            "Existing decision.", self.m["evidence"])
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()

    def test_guard_arithmetic_and_partial_application(self):
        self.fixture()
        self.e["membership"] = dict(id="membership", target_measurement_ref="m", state="partial",
                                    member_measurement_ids=["another"])
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)
        self.fixture()
        self.m["derivation"] = dict(id="d", operation="add", input_measurement_ids=["a", "b"])
        with self.assertRaises(ValueError):
            self.apply()
