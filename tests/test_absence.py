from copy import deepcopy
import unittest

from maintenance import absence
from maintenance.author import RecordBuilder


class NullReasonTests(unittest.TestCase):
    def setUp(self):
        self.target = dict(record_id="m", field="/role")
        self.claim = dict(id="q", targets=[self.target], support="unresolved",
                          null_reason="unreadable", reasoning_ref="note")
        self.item = dict(id="m", role="beneficiary")
        self.record = dict(objects=[self.item], qualifications=[self.claim])

    def test_only_the_absence_label_changes(self):
        original = deepcopy(self.record)
        self.assertEqual(len(list(absence.errors(self.record))), 1)
        plan = [["q", "unreadable", None]]
        absence.repair(self.record, plan)
        original["qualifications"][0].pop("null_reason")
        self.assertEqual(self.record, original)
        self.assertFalse(list(absence.errors(self.record)))
        with self.assertRaises(ValueError):
            absence.repair(self.record, plan)

    def test_mixed_scope_preserves_the_reason(self):
        self.item["ref"] = None
        self.claim["targets"].append(dict(record_id="m", field="/ref"))
        self.assertFalse(list(absence.errors(self.record)))
        with self.assertRaises(ValueError):
            absence.repair(self.record, [["q", "unreadable", None]])

    def test_preserve_native_value_and_directly_qualify_the_code(self):
        self.target["field"] = "/value"
        self.item["value"] = dict(native_term="nu", code=None)
        absence.repair(self.record, [["q", "unreadable", "/value/code"]])
        self.assertEqual(self.claim["targets"], [dict(record_id="m", field="/value/code")])
        self.assertEqual(self.claim["null_reason"], "unreadable")
        self.assertEqual(self.item["value"]["native_term"], "nu")

    def test_missing_members_do_not_withhold_the_total(self):
        self.target["field"] = "/membership"
        self.item["membership"] = dict(id="group", member_measurement_ids=None)
        absence.repair(self.record, [["q", "unreadable", "/member_measurement_ids"]])
        self.assertEqual(self.target, dict(record_id="group", field="/member_measurement_ids"))
        self.assertFalse(list(absence.errors(self.record)))


class LostValueTests(unittest.TestCase):
    def setUp(self):
        self.source = b"&P999998 = Example\n1. 2(disz) [...]\n"
        b = RecordBuilder("P999998", self.source)
        ref = b.anchor(2, 0, 2)
        text = "The designation after two is lost."
        self.record = b.record
        self.item = dict(id="item", type_id=None)
        self.record["entries"].append(dict(id="entry", items=[self.item]))
        self.record["reasoning"].append(dict(id="why", text=text, evidence_refs=[ref]))
        self.record["qualifications"].append(dict(
            id="q", support="unresolved", reasoning_ref="why", null_reason="not_written",
            targets=[dict(record_id="item", field="/type_id")]))
        self.plan = [["q", "not_written", "unreadable", [["item", "/type_id"]],
                      [[ref, 2, "2(disz) [...]"]], text]]

    def test_loss_does_not_restore_a_value(self):
        expected = deepcopy(self.record)
        expected["qualifications"][0]["null_reason"] = "unreadable"
        absence.losses(self.record, self.plan, self.source)
        self.assertEqual(self.record, expected)
        with self.assertRaises(ValueError):
            absence.losses(self.record, self.plan, self.source)

    def test_damage_elsewhere_is_insufficient(self):
        self.item["type_id"] = "barley"
        with self.assertRaisesRegex(ValueError, "positive"):
            absence.losses(self.record, self.plan, self.source)
        self.item["type_id"] = None
        self.plan[0][4][0][1] = 3
        with self.assertRaisesRegex(ValueError, "anchor"):
            absence.losses(self.record, self.plan, self.source)
