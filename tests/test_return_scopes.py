"""One receipt with a separate repayment predicate."""
from copy import deepcopy
import unittest

from maintenance import return_scopes as mod
from maintenance.author import RecordBuilder


class ReturnScopeTest(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Receipt\n1. 2(asz) sze gur\n2. szu ba-ti\n3. su-su-dam\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = r = b.record
        a, v, c = b.anchor(2, 0, 3), b.anchor(3, 0, 2), b.anchor(4, 0, 1)
        self.receipt = dict(id="e1", part_id="p", kind="detail", evidence=[a],
                            measurements=[dict(id="m1", function="amount", evidence=[a])],
                            action=dict(id="a1", type="receipt", state="source_asserts_completed",
                                        evidence=[v]))
        self.stage = dict(id="e2", part_id="p", kind="detail", evidence=[c],
                          action=dict(id="a2", type="return", state="owed", evidence=[c]))
        self.rel = dict(id="z", type="unclassified", subject_id="e1", native_label="su-su-dam",
                        value=dict(code="unclassified", native_term="su-su-dam"), evidence=[c])
        r["entries"].extend([self.receipt, self.stage])
        r["relations"].append(self.rel)
        self.step = dict(receipt="e1", stage="e2", existing="z", refs=[a, v, c], basis=[], line=4,
                         words="su-su-dam", reason="The receipt is followed by a return due.", marks=[])

    def plan(self):
        return [dict(self.step, pin=mod.binding(self.r, self.step))]

    def reject(self, plan=None, original=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, plan or self.plan(), original or self.raw)
        self.assertEqual(self.r, before)

    def test_existing_caption(self):
        old = deepcopy(self.r["entries"])
        plan = self.plan()
        mod.repair(self.r, plan, self.raw)
        self.assertEqual(self.rel["scope_refs"], ["e2"])
        self.assertEqual(self.r["entries"], old)
        self.assertEqual(self.r["qualifications"][0]["targets"],
                         [dict(record_id="z", field="/scope_refs")])
        self.reject(plan)

    def test_new_caption(self):
        self.step["existing"] = None
        self.reject()
        self.r["relations"].clear()
        edits = mod.repair(self.r, self.plan(), self.raw)
        self.assertTrue(edits[0]["added"])
        z, = self.r["relations"]
        self.assertEqual((z["subject_id"], z["scope_refs"], z["type"]),
                         ("e2", ["e1"], "unclassified"))

    def test_competing_or_separate_witness(self):
        self.stage["part_id"] = "envelope"
        self.reject()
        self.stage["part_id"] = "p"
        self.r["entries"].append(dict(id="e3", part_id="p", measurements=[dict(id="m2")]))
        self.reject()

    def test_reversed_completion_and_duplicate(self):
        self.reject(self.plan() * 2)
        self.stage["action"]["state"] = "source_asserts_completed"
        self.reject()
        self.stage["action"]["state"] = "owed"
        self.receipt["action"]["state"] = "referenced"
        self.reject()

    def test_changed_anchor_or_existing_link(self):
        self.reject(original=self.raw + b"\n")
        plan = self.plan()
        self.step["line"] = 3
        self.reject()
        self.step["line"] = 4
        self.rel["scope_refs"] = ["e2"]
        self.reject(plan)
        self.reject()
