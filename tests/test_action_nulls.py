"""Preserve coupled choices and distinguish missing phase language from disputed stage."""

from copy import deepcopy
from unittest import TestCase

from maintenance import action_nulls


class ActionNullTests(TestCase):
    def setUp(self):
        self.clause = "e2-kiszib3-ba ba-ku4?"
        self.original = ("1. " + self.clause).encode()
        self.plan = [["action1", "q1", "ev", 1, self.clause, "receipt"]]
        self.action = dict(id="action1", type=None, state="unspecified", evidence=["ev"])
        fields = [dict(record_id="action1", field=f) for f in ("/type", "/state")]
        self.option = dict(id="opt1", assignments=[
            dict(target=fields[0], value="receipt"),
            dict(target=fields[1], value="source_asserts_completed")])
        self.q = dict(id="q1", targets=fields, reasoning_ref="why", support="ambiguous",
                      null_reason="unreadable", impact=["meaning", "permitted_use"],
                      alternatives=dict(exhaustive=False, options=[self.option]))
        self.reason = dict(id="why", evidence_refs=["ev"], text="Conditional warehouse entry.")
        self.span = dict(line=1, token_start=0, token_end=2)
        self.r = dict(entries=[dict(id="entry1", action=self.action)],
                      evidence=[dict(id="ev", spans=[self.span])], reasoning=[self.reason],
                      qualifications=[self.q])

    def apply(self):
        action_nulls.repair(self.r, self.plan, self.original)

    def test_only_stage_changes_and_no_second_application(self):
        prior = deepcopy(self.r)
        self.apply()
        prior["entries"][0]["action"]["state"] = None
        self.assertEqual(self.r, prior)
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_independent_reading_or_reversed_option(self):
        self.action["type"] = "reference"
        with self.assertRaises(ValueError):
            self.apply()
        self.action["type"] = None
        self.option["assignments"][1]["value"] = "intended"
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_changed_evidence(self):
        self.original = self.original.replace(b"ku4?", b"ku4")
        with self.assertRaises(ValueError):
            self.apply()

    def test_single_stage_assessment(self):
        self.action.update(type="other", native_label="ni-ib2-ku4-ku4")
        self.span["token_end"] = 1
        self.plan[0][-2:] = ["ni-ib2-ku4-ku4", "iterative"]
        self.original = b"1. ni-ib2-ku4-ku4"
        del self.q["alternatives"], self.q["null_reason"], self.q["targets"][0]
        self.reason["text"] = "No phase."
        with self.assertRaises(ValueError):
            self.apply()
        self.reason["text"] = "Retain the clause without deciding completed versus prospective movement."
        self.apply()
        self.assertEqual(self.q["null_reason"], "unresolved")
        self.assertIsNone(self.action["state"])
        self.assertEqual(self.action["type"], "other")
