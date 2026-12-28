from copy import deepcopy
from unittest import TestCase

from maintenance import panel_days
from maintenance.storage import digest
from maintenance.validator import local_index


class SharedPanelTests(TestCase):
    def setUp(self):
        self.b = b"&P000001 = Example\n1. 1(disz) sila3 kasz\n2. u4 2(disz)-kam\n"
        self.day = dict(record_id="d", field="/day")
        self.record = dict(
            document=dict(source_id="P000001", important_uncertainty=["q"],
                          source_version=dict(sha256=digest(self.b), bytes=len(self.b), encoding="utf-8"),
                          dates=[dict(id="d", kind="calendar", day=None, evidence=["time"])],
                          evidence=[dict(id="row", spans=[dict(line=2, token_start=0, token_end=3)]),
                                    dict(id="time", spans=[dict(line=3, token_start=0, token_end=2)])]),
            entries=[dict(id="e" + n, kind="detail", evidence=["row"],
                          dates=[dict(id="link" + n, ref="d", role="reference_date", evidence=["time"])])
                     for n in ("1", "2")],
            qualifications=[dict(id="q", targets=[self.day.copy()], reasoning_ref="note",
                                 support="ambiguous", null_reason="unresolved",
                                 impact=["meaning", "permitted_use"])],
            reasoning=[dict(id="note", evidence_refs=["time"], premise_refs=[],
                            text="Day two or two days of coverage.")])
        self.step = dict(claim="q", date="d", links=["link1", "link2"], number=2)
        self.step["pin"] = panel_days.binding(self.record, local_index(self.record), self.step)

    def test_joint_scope(self):
        event, = panel_days.repair(self.record, [self.step], self.b)
        ix = local_index(self.record)
        for key in self.step["links"]:
            self.assertIsNone(ix[key]["role"])
            self.assertIsNone(ix[key]["ref"])
        self.assertIsNone(ix["d"]["day"])
        choice, = ix["q"]["alternatives"]["options"]
        self.assertEqual([x["value"] for x in choice["assignments"]],
                         [2, "reference_date", "d", "reference_date", "d"])
        self.assertEqual(ix[event["carrier"]]["targets"], [dict(record_id="d", field="/kind")])
        self.assertEqual(len(self.record["document"]["dates"]), 1)

    def test_bad_scope(self):
        for key, field, value in (("link2", "ref", None), ("d", "day", 2),
                                  ("time", "spans", [dict(line=2, token_start=0, token_end=2)])):
            trial = deepcopy(self.record)
            local_index(trial)[key][field] = value
            before = deepcopy(trial)
            with self.subTest(field=field), self.assertRaises(ValueError):
                panel_days.repair(trial, [self.step], self.b)
            self.assertEqual(trial, before)
        with self.assertRaises(ValueError):
            panel_days.repair(self.record, [self.step], self.b + b"\n")
