from copy import deepcopy
import unittest

from maintenance import schedules
from maintenance.storage import digest
from maintenance.validator import _witness


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.text = b"&P000001 = Test\n1. 1(barig) ur-mes\n2. sze-ba\n"
        self.role = dict(id="p", role="associated_person", ref="m", evidence=["ev1"])
        self.amount = dict(id="amount", function="amount", subject_ref="item",
                           adopted={"dimension": "capacity", "components": {"barig": "1"}},
                           evidence=["ev1"])
        self.entry = dict(id="entry", kind="detail", participants=[self.role], evidence=["ev1"],
                          items=[dict(id="item", type_id="barley")], measurements=[self.amount])
        self.record = dict(
            document=dict(source_id="P000001", purposes=[],
                          source_version=dict(sha256=digest(self.text), bytes=len(self.text)),
                          evidence=[dict(id="ev1", spans=[dict(line=2, token_start=0, token_end=2)])]),
            entries=[self.entry], mentions=[dict(id="m", kind="person")], relations=[],
            qualifications=[], reasoning=[])
        self.plan = [[[3, "sze-ba"]], ["p"], "Personal ration."]

    def test_schedule_and_posting_bound_on_same_assessment(self):
        amount = deepcopy(self.amount)
        edits = schedules.repair(self.record, self.plan, self.text)
        self.assertEqual(self.role["role"], "beneficiary")
        self.assertEqual(self.amount, amount)
        self.assertEqual(edits[0]["assessment"], self.record["qualifications"][0]["id"])
        ev, _ = _witness(self.record["document"], self.text)
        refs = self.record["reasoning"][0]["evidence_refs"]
        self.assertEqual([ev[k] for k in refs], ["1(barig) ur-mes", "sze-ba"])

    def test_cannot_infer_from_changed_schedule(self):
        self.plan[0][0][1] = "siki-ba"
        with self.assertRaisesRegex(ValueError, "changed allowance schedule"):
            schedules.repair(self.record, self.plan, self.text)

    def test_no_override_of_disputed_role(self):
        self.record["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="p", field="/role")]))
        with self.assertRaisesRegex(ValueError, "disputed role"):
            schedules.repair(self.record, self.plan, self.text)

    def test_no_expansion_over_receiving_party(self):
        self.entry["participants"].append(dict(id="r", role="recipient", ref="m"))
        with self.assertRaisesRegex(ValueError, "changed roster allocation"):
            schedules.repair(self.record, self.plan, self.text)

    def test_preserve_held_garment_amount(self):
        self.entry["items"][0]["type_id"] = "textile"
        self.amount.update(adopted=None, expression=dict(terms=[dict(number="1")]))
        schedules.repair(self.record, self.plan, self.text)
        self.assertIsNone(self.amount["adopted"])
