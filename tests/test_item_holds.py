"""Item classification is distinct from the measurement and its subject reference."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import amendments, item_holds
from maintenance.storage import canonical, digest, encode
from maintenance.validator import local_index


class ItemHoldTests(TestCase):
    def setUp(self):
        self.text = b"&P000001 = Example\n1. 1(ban2) [...]\n2. 2(ban2)\n"
        self.record = {
            "document": dict(
                source_id="P000001", revision=2, important_uncertainty=["q1", "q2"],
                source_version=dict(sha256=digest(self.text), bytes=len(self.text)),
                evidence=[dict(id="ev1", spans=[dict(line=2, token_start=1, token_end=2)]),
                          dict(id="ev2", spans=[dict(line=3, token_start=0, token_end=1)])]),
            "entries": [dict(id="entry", items=[
                dict(id="i1", designation=["ev1"], native_term_id="atf:%5B...%5D",
                     type_id="unclassified"),
                dict(id="i2", designation=None, native_term_id=None, type_id="unclassified")],
                measurements=[dict(id="m1", subject_ref="i1", adopted={"components": {"ban2": "1"}})])],
            "reasoning": [dict(id="r1", evidence_refs=["ev1"], premise_refs=[], text="Broken name."),
                          dict(id="r2", evidence_refs=["ev2"], premise_refs=[], text="No material noun.")],
            "qualifications": [
                dict(id="q1", support="unresolved", impact=["meaning"], reasoning_ref="r1",
                     targets=[dict(record_id="i1", field="/type_id"),
                              dict(record_id="m1", field="/subject_ref")]),
                dict(id="q2", support="unresolved", impact=["meaning"], reasoning_ref="r2",
                     targets=[dict(record_id="i2", field="/type_id")])]}
        self.plan = [
            dict(claim="q1", items=["i1"], cause="unreadable",
                 split=dict(claim="q3", reason="r3", text="The material is lost.")),
            dict(claim="q2", items=["i2"], cause="not_written")]
        for step in self.plan:
            step["binding"] = item_holds._binding(local_index(self.record), step)

    def test_decisions(self):
        pins = item_holds.decisions()
        self.assertEqual(len(pins), 34)
        steps = [step for _, plan in pins.values() for step in plan]
        self.assertEqual(sum(len(s["items"]) for s in steps), 122)
        self.assertEqual(sum("split" in s for s in steps), 3)
        for version, plan in pins.values():
            self.assertRegex(version, r"^[a-f0-9]{64}$")
            seen = set()
            for step in plan:
                self.assertRegex(step["binding"], r"^[a-f0-9]{64}$")
                self.assertFalse(seen.intersection(step["items"]))
                seen.update(step["items"])

    def test_shared_hold_preserves_measurement_and_native_designation(self):
        raw = encode(self.record)
        plans = {"P000001": (digest(raw), {"item_holds": (item_holds.repair, self.plan)})}
        with patch.object(amendments, "plans", return_value=plans):
            updated, edits = amendments.successor(raw, self.text)
            self.assertIsNone(amendments.successor(updated, self.text))
        self.assertEqual(len(edits["item_holds"]), 2)
        result = canonical(updated)
        index = local_index(result)
        for key in ("i1", "i2"):
            self.assertIsNone(index[key]["type_id"])
            self.assertEqual(index[key]["designation"], local_index(self.record)[key]["designation"])
        self.assertEqual(index["m1"], local_index(self.record)["m1"])
        self.assertEqual(index["q1"]["targets"], [dict(record_id="m1", field="/subject_ref")])
        self.assertNotIn("null_reason", index["q1"])
        self.assertEqual(index["q3"]["null_reason"], "unreadable")
        self.assertEqual(index["r3"]["evidence_refs"], ["ev1"])
        self.assertEqual(index["q2"]["null_reason"], "not_written")
        self.assertEqual(result["document"]["important_uncertainty"], ["q1", "q2", "q3"])

    def test_refuses_partial_changes_when_later_step_conflicts(self):
        for field, value in (("support", "well_supported"), ("alternatives", {}),
                             ("null_reason", "unreadable")):
            record = deepcopy(self.record)
            record["qualifications"][1][field] = value
            before = deepcopy(record)
            with self.subTest(field=field), self.assertRaises(ValueError):
                item_holds.repair(record, self.plan, self.text)
            self.assertEqual(record, before)
        for plan in (self.plan + self.plan, [dict(self.plan[0], split=None)]):
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                item_holds.repair(self.record, plan, self.text)
            self.assertEqual(self.record, before)

    def test_refuses_changed_witness_and_competing_qualification(self):
        with self.assertRaises(ValueError):
            item_holds.repair(self.record, self.plan, self.text + b"\n")
        other = dict(id="q4", support="well_supported", reasoning_ref="r2",
                     targets=[dict(record_id="i2", field="/type_id")])
        self.record["qualifications"].append(other)
        with self.assertRaises(ValueError):
            item_holds.repair(self.record, self.plan, self.text)
        self.assertEqual(local_index(self.record)["i1"]["type_id"], "unclassified")
