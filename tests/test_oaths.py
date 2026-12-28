"""Replay only the selected oath, without promoting a finite act elsewhere."""
from copy import deepcopy
from unittest import TestCase

from maintenance import oaths
from maintenance.author import RecordBuilder


class OathTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. nam-erim2#-[am3]\n2. nam-erim2-bi i3-ku5\n"
        editor = RecordBuilder("P999998", self.raw)
        first = editor.anchor(2, 0, 1)
        second = editor.anchor(3, 0, 2)
        self.record = editor.record
        self.steps = []
        for n, ref, literal in ((1, first, "nam-erim2#-[am3]"), (2, second, "nam-erim2-bi i3-ku5")):
            action = dict(id=f"a{n}", type="other", state="source_asserts_completed",
                          native_label=literal, evidence=[ref])
            self.record["entries"].append(dict(id=f"e{n}", part_id="tablet",
                                              evidence=[ref], action=action))
            self.steps.append(dict(action=action["id"], entry=f"e{n}", anchor=ref,
                                   line=n + 1, literal=literal, participants=[],
                                   prior=deepcopy(action), kind="nominal", reason="Oath clause."))

    def test_scoped_nominal(self):
        before = deepcopy(self.record)
        edit, = oaths.repair(self.record, self.steps[:1], self.raw)
        first, second = self.record["entries"]
        self.assertEqual(second, before["entries"][1])
        self.assertEqual(first["action"]["state"], "stated")
        self.assertEqual(first["action"]["native_label"], "nam-erim2#-[am3]")
        claim, = self.record["qualifications"]
        self.assertEqual(claim["id"], edit["assessment"])
        self.assertEqual([x["condition"] for x in claim["reading_marks"]], ["damaged", "restored"])
        with self.assertRaises(ValueError):
            oaths.repair(self.record, self.steps[:1], self.raw)

    def test_reject_competing_or_changed_claims(self):
        first = self.steps[0]
        for change in (dict(line=3), dict(literal="nam-erim2-am3"), dict(entry="e2"),
                       dict(participants=[dict(ref="m1")]), dict(kind="required")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                oaths.repair(self.record, [dict(first, **change)], self.raw)
        self.record["qualifications"].append(dict(id="hold", support="ambiguous",
                                                  targets=[dict(record_id="a1", field="/state")]))
        with self.assertRaises(ValueError):
            oaths.repair(self.record, [first], self.raw)
        self.assertEqual(self.record["reasoning"], [])

    def test_finite_act_rejects_entire_plan(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            oaths.repair(self.record, self.steps, self.raw)
        self.assertEqual(self.record, before)
