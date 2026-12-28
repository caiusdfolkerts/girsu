"""Preserve local grain context without inferring an exact arithmetic scope."""

from copy import deepcopy
from unittest import TestCase

from maintenance import grain_panels
from maintenance.author import RecordBuilder


class GrainPanelTests(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. 2(disz) udu\n2. sze-bi 1(barig)\n"
        b = RecordBuilder("P999998", self.text)
        row = b.anchor(2, 0, 2)
        mark = b.anchor(3, 0, 1)
        result = b.anchor(3, 1, 2)
        self.record = b.record
        self.record["entries"].extend([
            dict(id="sheep", part_id="p", evidence=[row],
                 measurements=[dict(id="count", evidence=[row])]),
            dict(id="grain", part_id="p", evidence=[mark, result],
                 measurements=[dict(id="barley", function="amount", evidence=[result])])])
        self.step = dict(target="grain", line=3, amount="barley", label="sze-bi", mark=mark,
                         reason="The grain clause follows the sheep count.",
                         scope=[["sheep", 2, row]], relation=None)

    def apply(self):
        return grain_panels.repair(self.record, [self.step], self.text)

    def test_only_scope_and_assessment(self):
        entries = deepcopy(self.record["entries"])
        edit, = self.apply()
        clause, = self.record["relations"]
        self.assertEqual(edit["scope"], ["sheep"])
        self.assertEqual(clause["subject_id"], "grain")
        self.assertEqual(clause["scope_refs"], ["sheep"])
        self.assertEqual(self.record["entries"], entries)
        self.assertEqual(self.record["qualifications"][0]["targets"],
                         [dict(record_id=clause["id"], field="/scope_refs")])
        with self.assertRaises(ValueError):
            self.apply()

    def test_existing_marker(self):
        self.step["relation"] = "r"
        marker = dict(id="r", type="unclassified", subject_id="grain", native_label="sze-bi",
                      value=dict(code="unclassified", native_term="sze-bi"), evidence=[self.step["mark"]])
        self.record["relations"].append(marker)
        self.apply()
        self.assertEqual(self.record["relations"], [marker])
        self.assertEqual(marker["scope_refs"], ["sheep"])

    def test_changed_evidence_scope_or_assessment(self):
        for changes in (dict(line=2), dict(amount="count"), dict(label="sze#-bi#"),
                        dict(scope=self.step["scope"] * 2), dict(scope=[["grain", 2, "ev1"]])):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                grain_panels.repair(self.record, [dict(self.step, **changes)], self.text)
        self.record["entries"][0]["part_id"] = "envelope"
        with self.assertRaises(ValueError):
            self.apply()
        self.record["entries"][0]["part_id"] = "p"
        self.record["qualifications"].append(dict(
            targets=[dict(record_id="grain_grain", field="/scope_refs")]))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record["relations"], [])
