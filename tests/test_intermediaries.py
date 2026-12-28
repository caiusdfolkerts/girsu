from copy import deepcopy
from unittest import TestCase

from maintenance import intermediaries
from maintenance.author import RecordBuilder


class IntermediaryTests(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Example\n1. giri3 ba-zi\n"
        b = RecordBuilder("P999999", self.raw)
        phrase = b.anchor(2, 0, 2)
        who = b.mention("person", [b.anchor(2, 1, 2)], "tablet", "ba-zi")
        self.link = dict(id="p", role="unclassified", native_label="giri3", ref=who, evidence=[phrase])
        self.entry = dict(id="e", part_id="tablet", evidence=[phrase], participants=[self.link])
        self.record = b.record
        self.record["entries"].append(self.entry)
        self.step = dict(mention=who, name="ba-zi", line=2, caption=["giri3 ba-zi"],
                         evidence=[phrase], entries=["e"], links=["p"], hosts=[[phrase]],
                         reason="The separate marker identifies the intermediary.")

    def apply(self):
        return intermediaries.repair(self.record, [self.step], self.raw)

    def test_keep_native_marker_at_exact_scope(self):
        old = deepcopy(self.link)
        link, relation = self.apply()
        self.assertEqual(link["prior"], old)
        self.assertEqual(relation["scope"], ["e"])
        self.assertEqual(self.link["role"], "intermediary")
        self.assertNotIn("native_label", self.link)
        marker, = self.record["relations"]
        self.assertEqual(marker["native_label"], "giri3")
        self.assertEqual(marker["subject_id"], old["ref"])
        self.assertEqual(marker["scope_refs"], ["e"])
        self.assertEqual(self.link["evidence"], old["evidence"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_changed_scope_and_competing_intermediary(self):
        self.step["entries"].append("other")
        with self.assertRaises(ValueError):
            self.apply()
        self.step["entries"].pop()
        self.entry["participants"].append(dict(id="p2", role="intermediary", ref="another"))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.link["role"], "unclassified")

    def test_do_not_silently_change_a_branch_or_prior_assessment(self):
        target = dict(record_id="p", field="/role")
        self.record["qualifications"] = [dict(targets=[target])]
        with self.assertRaises(ValueError):
            self.apply()
        self.record["qualifications"] = [dict(targets=[], alternatives=dict(
            options=[dict(assignments=[dict(target=target)])]))]
        with self.assertRaises(ValueError):
            self.apply()
