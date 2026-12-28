"""Posting days can be distinct from the final month and year."""

from copy import deepcopy
from unittest import TestCase

from maintenance import day_roles


class InternalDayTests(TestCase):
    def setUp(self):
        self.text = b"@tablet\n1. u4 4(disz)-kam\n2. iti munu4-gu7\n"
        self.day = dict(id="d", kind="calendar", day=4, evidence=["ordinal"])
        self.link = dict(id="l", role="document_date", ref="d", evidence=["ordinal"])
        self.entry = dict(id="e", part_id="p", dates=[self.link, dict(
            id="m", ref="month", role="document_date", evidence=["close"])])
        document = dict(evidence=[dict(id="ordinal", spans=[dict(line=2)]),
                                  dict(id="close", spans=[dict(line=3)])],
                        dates=[self.day, dict(id="month", kind="calendar",
                                              month_name="munu4-gu7", evidence=["close"])],
                        parts=[dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=4)])])
        self.record = dict(document=document, entries=[self.entry], qualifications=[], relations=[])
        self.plan = [["e", "l", "d", "document_date", "entry_date", "Local day with its amount."]]

    def test_role_alone(self):
        expected = deepcopy(self.record)
        expected["entries"][0]["dates"][0]["role"] = "entry_date"
        day_roles.repair(self.record, self.plan, self.text)
        self.assertEqual(self.record, expected)
        with self.assertRaises(ValueError):
            day_roles.repair(self.record, self.plan, self.text)

    def test_held_day_survives(self):
        self.day["day"] = None
        self.record["qualifications"].append(dict(
            support="unresolved", targets=[dict(record_id="d", field="/day")]))
        self.plan[0][4] = "reference_date"
        day_roles.repair(self.record, self.plan, self.text)
        self.assertIsNone(self.day["day"])
        self.assertEqual(self.link["role"], "reference_date")

    def test_reject_held_role_and_wrong_date(self):
        for key, field in [("l", "/role"), ("e", "/dates")]:
            self.record["qualifications"] = [dict(
                support="ambiguous", targets=[dict(record_id=key, field=field)])]
            with self.assertRaises(ValueError):
                day_roles.repair(self.record, self.plan, self.text)
        self.record["qualifications"] = []
        with self.assertRaises(ValueError):
            day_roles.repair(self.record, self.plan, self.text.replace(b"u4", b"zi-ga u4"))
        with self.assertRaises(ValueError):
            day_roles.repair(self.record, self.plan * 2, self.text)
        self.entry["dates"].pop()
        with self.assertRaises(ValueError):
            day_roles.repair(self.record, self.plan, self.text)
        self.assertEqual(self.link["role"], "document_date")

    def test_recurring_occasion_requires_written_scope(self):
        self.day["day"] = 15
        self.entry["dates"].pop()
        self.plan[0][4] = "reference_date"
        label = "iti# 1(disz)-kam iti 1(u) 3(disz)-sze3"
        self.record["relations"] = [dict(id="r", subject_id="e", evidence=["close"],
                                         native_label=label)]
        text = f"@tablet\n1. u4-sakar u4 1(u) 5(disz)\n2. {label}\n".encode()
        with self.assertRaises(ValueError):
            day_roles.repair(self.record, self.plan, text.replace(b"iti#", b"iti"))
        day_roles.repair(self.record, self.plan, text)
        self.assertEqual(self.link["role"], "reference_date")
