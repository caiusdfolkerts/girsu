from copy import deepcopy
from unittest import TestCase

from maintenance import day_extents
from maintenance.storage import digest
from maintenance.validator import local_index


class DayExtentTests(TestCase):
    def setUp(self):
        self.b = b"&P000001 = Example\n1. 1(disz) sila3 i3 u4 2(disz)-kam\n"
        self.field = dict(record_id="d", field="/day")
        self.record = dict(
            document=dict(source_id="P000001", important_uncertainty=["q"],
                          source_version=dict(sha256=digest(self.b), bytes=len(self.b),
                                              encoding="utf-8"),
                          dates=[dict(id="d", kind="calendar", day=None, evidence=["time"])],
                          evidence=[dict(id=k, spans=[dict(line=2, token_start=a, token_end=b)])
                                    for k, a, b in (("posting", 0, 3), ("time", 3, 5))]),
            entries=[dict(id="e", kind="detail", evidence=["posting"],
                          items=[dict(id="oil", type_id="oil")],
                          measurements=[dict(id="amount", subject_ref="oil", function="amount",
                                             adopted=dict(components=dict(sila3="1")), evidence=["posting"])],
                          dates=[dict(id="link", role="reference_date", ref="d", evidence=["time"])])],
            qualifications=[dict(id="q", support="ambiguous", null_reason="unresolved",
                                 targets=[self.field], reasoning_ref="note",
                                 impact=["meaning", "permitted_use"])],
            reasoning=[dict(id="note", evidence_refs=["time"], premise_refs=[],
                            text="Day two or two days of coverage.")])
        self.step = dict(claim="q", entry="e", date="d", link="link", line=2,
                         number=2, subject="oil")
        self.step["pin"] = day_extents.binding(self.record, local_index(self.record), self.step)

    def test_calendar_and_duration(self):
        before = deepcopy(self.record)
        edit, = day_extents.repair(self.record, [self.step], self.b)
        ix = local_index(self.record)
        self.assertEqual(ix["amount"], local_index(before)["amount"])
        self.assertIsNone(ix["link"]["ref"])
        self.assertIsNone(ix["link"]["role"])
        self.assertIsNone(ix["d"]["day"])
        self.assertIsNone(ix[edit["measurement"]]["adopted"])
        self.assertEqual(ix[edit["duration"]]["measurement_ref"], edit["measurement"])
        first, second = ix["q"]["alternatives"]["options"]
        self.assertEqual([x["value"] for x in first["assignments"]], [2, None, "reference_date", "d"])
        self.assertEqual([x["value"] for x in second["assignments"]],
                         [None, dict(components=dict(u4="2"), dimension="time", standard_ref=None),
                          "duration", edit["duration"]])
        self.assertEqual(ix[edit["carrier"]]["support"], "ambiguous")

    def test_refuses_changes_before_mutating(self):
        for key, field, value in (("d", "day", 2), ("link", "role", "document_date"),
                                  ("q", "support", "well_supported"), ("oil", "type_id", "bread")):
            trial = deepcopy(self.record)
            local_index(trial)[key][field] = value
            before = deepcopy(trial)
            with self.subTest(field=field), self.assertRaises(ValueError):
                day_extents.repair(trial, [self.step], self.b)
            self.assertEqual(trial, before)
        with self.assertRaises(ValueError):
            day_extents.repair(self.record, [self.step], self.b + b"\n")
