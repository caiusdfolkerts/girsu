"""Restrictions on vessel ratings attach to the affected values."""
import unittest
from copy import deepcopy

from maintenance import boat_replay as module
from maintenance.storage import digest


class VesselRatingTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. 3(disz) ma2 1(gesz2) gur\n"
        self.size = dict(id="size", function="amount", adopted=dict(dimension="capacity"),
                         evidence=["line"], expression=dict(terms=[dict(evidence=["line"])]))
        self.q = dict(id="q1", reasoning_ref="why", impact=["meaning"], support="well_supported",
                      targets=[dict(record_id="size", field="/function")])
        self.why = dict(id="why", text="The size is a class.", evidence_refs=["line"])
        self.record = {
            "document": dict(source_id="P000001",
                             source_version=dict(sha256=digest(self.raw), bytes=len(self.raw)),
                             evidence=[dict(id="line", spans=[dict(line=2, token_start=0, token_end=4)])]),
            "entries": [dict(id="entry", evidence=["line"], measurements=[self.size])],
            "qualifications": [self.q],
            "reasoning": [self.why],
        }
        literals, _ = module._witness(self.record["document"], self.raw)
        signature = module.binding(self.record, module.local_index(self.record), self.q, ["size"], literals)
        self.step = dict(q="q1", ids=["size"], adopted=["size"], binding=signature,
                         append="No cargo total follows.")

    def test_explicit_limit_keeps_function_and_quantity(self):
        prior = deepcopy(self.record["entries"])
        module.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record["entries"], prior)
        self.assertEqual(self.q["targets"][-1], dict(record_id="size", field="/adopted"))
        self.assertEqual(self.q["impact"], ["meaning", "permitted_use"])
        self.assertEqual(self.why["text"], "The size is a class. No cargo total follows.")
        with self.assertRaises(ValueError):
            module.repair(self.record, [self.step], self.raw)

    def test_changed_evidence_assessment_and_targets_fail_before_edit(self):
        for bad in [dict(self.step, ids=[]), dict(self.step, adopted=["another"]),
                    dict(self.step, binding="0" * 64), dict(self.step, append="   ")]:
            old = deepcopy(self.record)
            with self.assertRaises(ValueError):
                module.repair(self.record, [bad], self.raw)
            self.assertEqual(self.record, old)
        self.why["text"] = "Possibly cargo."
        with self.assertRaises(ValueError):
            module.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.q["impact"], ["meaning"])
