"""Small independent examples for the allotment caption replay."""
from copy import deepcopy
import unittest

from maintenance import allotment_captions as mod
from maintenance.author import RecordBuilder


class AllotmentCaptionTest(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 4(asz) sze gur\n2. sze szuku-ra ba-zi\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.cue = b.anchor(3, 0, 3)
        grain = b.item("barley", [b.anchor(2, 1, 2)])
        action = b.action("issue", "source_asserts_completed", [self.cue])
        m = dict(id="m1", subject_ref=grain["id"], function="amount",
                 adopted=dict(dimension="capacity", components={"gur": "4"}))
        self.e = dict(id="e1", kind="detail", items=[grain], action=action,
                      measurements=[m], evidence=[b.anchor(2, 0, 3)])
        self.r["entries"].append(self.e)
        basis = b.qualify([dict(record_id=action["id"], field="/type")], "well_supported",
                          ["meaning"], "The allotment is issued.", [self.cue])
        self.step = dict(entries=["e1"], cue=self.cue, phrase="sze szuku-ra ba-zi", mode="issued",
                         basis=basis, start=0, line=3, reason="Keep the allotment caption on the issue.")

    def pin(self):
        return [dict(self.step, pin=mod.binding(self.r, self.step))]

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, plan or self.pin(), raw or self.raw)
        self.assertEqual(self.r, old)

    def test_retains_issue_and_amount(self):
        entries = deepcopy(self.r["entries"])
        plan = self.pin()
        mod.repair(self.r, plan, self.raw)
        self.assertEqual(self.r["entries"], entries)
        rel, = self.r["relations"]
        self.assertEqual(rel["value"]["native_term"], self.step["phrase"])
        self.assertEqual(rel["subject_id"], "e1")
        self.reject(plan)
        self.reject()

    def test_immutable_basis_and_source(self):
        plan = self.pin()
        self.reject(plan + plan)
        self.reject(raw=self.raw + b"\n")
        self.step["phrase"] = "sze ur5-ra ba-zi"
        self.reject()
        self.step["phrase"] = "sze szuku-ra ba-zi"
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject(plan)
        self.reject()

    def test_no_extension_to_other_postings(self):
        self.e["items"][0]["type_id"] = "flour"
        self.reject()
        self.e["items"][0]["type_id"] = "barley"
        self.e["action"]["type"] = "receipt"
        self.reject()
        self.e["action"]["type"] = "issue"
        self.e["measurements"][0]["function"] = "rate"
        self.reject()
        self.e["measurements"][0]["function"] = "amount"
        self.step["mode"] = "shared"
        self.reject()
