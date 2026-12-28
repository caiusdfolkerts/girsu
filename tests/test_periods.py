from copy import deepcopy
import unittest

from maintenance import periods
from maintenance.storage import canonical, digest, encode


class PeriodTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P123456 = example\n1. iti 1(disz)-kam iti 6(disz)-sze3\n"
        self.doc = dict(source_id="P123456", dates=[], evidence=[],
                        source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)))
        for key, start, end in (("line", 0, 4), ("one", 1, 2), ("six", 3, 4)):
            span = dict(line=2, token_start=start, token_end=end)
            self.doc["evidence"].append(dict(id=key, spans=[span]))
        self.owner = dict(id="posting", part_id="tablet", items=[dict(id="item")],
                          measurements=[], evidence=["line"])
        for key, ref, number in (("basis", "one", "1"), ("extent", "six", "6")):
            term = dict(id="term_" + key, number=number, unit="month", evidence=[ref])
            quantity = dict(dimension="time", components={"month": number}, standard_ref=None)
            self.owner["measurements"].append(dict(
                id=key, function="duration", subject_ref="item", adopted=quantity,
                evidence=["line"], expression=dict(terms=[term])))
        self.record = dict(document=self.doc, entries=[self.owner], qualifications=[])
        self.basis = ["basis", "posting", "item", None, [[2, 0, 2]], None, "Monthly basis."]
        self.extent = ["extent", "posting", "item", None, [[2, 2, 4]], "posting", "Local span."]

    def apply(self, *steps):
        return periods.repair(self.record, steps, self.raw)

    def test_adjacent_basis_and_extent_are_not_two_service_links(self):
        before = deepcopy(self.owner["measurements"])
        edits = self.apply(self.basis, self.extent)
        self.assertEqual(self.owner["measurements"], before)
        self.assertEqual([d["measurement_ref"] for d in self.doc["dates"]], ["basis", "extent"])
        self.assertEqual([d["evidence"] for d in self.doc["dates"]],
                         [["period_evidence_basis"], ["period_evidence_extent"]])
        self.assertEqual(self.owner["dates"], [
            dict(id="period_link_extent", ref="period_extent", role="duration",
                 evidence=["period_evidence_extent"])])
        self.assertEqual(canonical(encode(edits)), edits)
        with self.assertRaises(ValueError):
            self.apply(self.extent)

    def test_existing_period_is_reused_and_candidate_only_link_is_protected(self):
        self.doc["dates"].append(dict(id="period", kind="duration",
                                      measurement_ref="extent", evidence=["line"]))
        self.extent[3] = "period"
        option = dict(assignments=[dict(value="period")])
        self.record["qualifications"] = [dict(targets=[], alternatives=dict(options=[option]))]
        with self.assertRaises(ValueError):
            self.apply(self.extent)
        self.record["qualifications"] = []
        change, = self.apply(self.extent)
        self.assertFalse(change["created"])
        self.assertEqual(self.owner["dates"][0]["ref"], "period")
        self.assertEqual(len(self.doc["dates"]), 1)
        with self.assertRaises(ValueError):
            self.apply(self.extent)

    def test_held_length_stays_held(self):
        self.owner["measurements"][0]["adopted"] = None
        self.apply(self.basis)
        self.assertNotIn("dates", self.owner)
        self.assertIsNone(self.owner["measurements"][0]["adopted"])
        self.assertEqual(self.doc["dates"][0]["measurement_ref"], "basis")
        self.owner["measurements"][1]["adopted"] = None
        with self.assertRaises(ValueError):
            self.apply(self.extent)

    def test_reject_other_clause_missing_unit_or_different_witness(self):
        for evidence in (["six"], [[2, 0, 2]]):
            self.extent[4] = evidence
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                self.apply(self.extent)
        with self.assertRaises(ValueError):
            periods.repair(self.record, [self.basis], self.raw + b"\n")

    def test_no_attachment_by_proximity_or_over_qualified_dates(self):
        self.record["entries"].append(dict(id="other", kind="group", part_id="tablet"))
        self.extent[5] = "other"
        with self.assertRaises(ValueError):
            self.apply(self.extent)
        self.assertNotIn("dates", self.record["entries"][1])
        self.record["qualifications"] = [
            dict(support="well_supported", targets=[dict(record_id="posting", field="/dates")])]
        self.basis[5] = "posting"
        with self.assertRaises(ValueError):
            self.apply(self.basis)
        self.assertEqual(self.doc["dates"], [])
        self.assertEqual(len(self.doc["evidence"]), 3)

    def test_require_the_actual_unit(self):
        self.owner["measurements"][1]["expression"]["terms"][0]["unit"] = "year"
        with self.assertRaises(ValueError):
            self.apply(self.extent)
        self.assertEqual(self.doc["dates"], [])

    def test_reject_changed_measure_and_contested_function(self):
        m = self.owner["measurements"][1]
        m["function"] = "amount"
        with self.assertRaises(ValueError):
            self.apply(self.extent)
        m["function"] = "duration"
        self.record["qualifications"] = [
            dict(support="ambiguous", targets=[dict(record_id="extent", field="/function")])]
        with self.assertRaises(ValueError):
            self.apply(self.extent)

    def test_pinned_decisions_keep_cohorts_and_common_references_distinct(self):
        plans = periods.decisions()
        _, plan = plans["P110794"]
        steps = {step[0]: step for step in plan}
        self.assertNotEqual(steps["measure10"][4:6], steps["measure12"][4:6])
        _, common = plans["P108489"]
        self.assertEqual([step[0] for step in common], ["measure33", "measure35"])
        self.assertEqual(common[0][5], "entry32")
        self.assertIsNone(common[1][5])
        for sid, mid in (("P114493", "measure49"), ("P210108", "measure55")):
            _, plan = plans[sid]
            self.assertIsNone(next(step[5] for step in plan if step[0] == mid))

    def test_length_role_requires_the_existing_authority(self):
        self.apply(self.extent)
        link, = self.owner["dates"]
        link["role"] = "entry_date"
        plan = [["posting", link["id"], "period_extent", "basis", "entry_date", "duration", "Six months."]]
        with self.assertRaisesRegex(ValueError, "unsupported duration"):
            periods.attachments(self.record, plan, self.raw)
        plan[0][3] = "extent"
        link["evidence"] = ["one"]
        with self.assertRaisesRegex(ValueError, "unsupported duration"):
            periods.attachments(self.record, plan, self.raw)
        link["evidence"] = ["six"]
        periods.attachments(self.record, plan, self.raw)
        self.assertEqual(link["role"], "duration")
        self.assertEqual(link["ref"], "period_extent")
