from copy import deepcopy
import unittest

from maintenance import absence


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
