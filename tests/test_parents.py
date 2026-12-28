from copy import deepcopy
from unittest import TestCase

from maintenance import parents
from maintenance.author import RecordBuilder


class LegendParentTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. a\n2. dumu ba\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.record["document"]["parts"] = [dict(id="p", kind="composite_seal_legend")]
        child = b.mention("person", [b.anchor(2, 0, 1)], "p", "a")
        parent = b.mention("person", [b.anchor(3, 1, 2)], "p", "ba")
        clause = b.anchor(3, 0, 2)
        self.record["relations"] = [
            dict(id="o", type="seal_owner", subject_id=child, object_id="p"),
            dict(id="f", type="child_of", subject_id=child, object_id=parent, evidence=[clause])]
        old = "The legend names the father."
        b.qualify([dict(record_id="f", field="/type")], "well_supported",
                  ["meaning"], old, [clause])
        self.plan = dict(child=child, parent=parent, kin="f", owner="o", line=[3, "2. dumu ba"],
                         reasons=[["q1", "reason1", old, "The legend names the parent."]])

    def test_only_explanation_changes(self):
        expected = deepcopy(self.record)
        expected["reasoning"][0]["text"] = self.plan["reasons"][0][3]
        parents.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, expected)

    def test_require_the_named_parent_and_previous_assessment(self):
        for change in (dict(parent=self.plan["child"]), dict(line=[3, "2. dumu a"]),
                       dict(reasons=[["q1", "reason1", "Other father.", "Other parent."]])):
            with self.assertRaises(ValueError):
                parents.repair(self.record, dict(self.plan, **change), self.raw)
        self.record["relations"][1]["subject_id"] = self.plan["parent"]
        with self.assertRaises(ValueError):
            parents.repair(self.record, self.plan, self.raw)
