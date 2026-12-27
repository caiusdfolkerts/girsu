"""The replay preserves the written oil amount and only holds its physical axis."""
from copy import deepcopy
import unittest

from maintenance import oil_denominations as den
from maintenance.storage import digest


class OilDenominations(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. 2(disz) gin2 i3 2(disz) gin2 i3-udu\n"
        self.record = {
            "document": {
                "source_id": "P000001",
                "source_version": {"sha256": digest(self.raw), "bytes": len(self.raw)},
                "evidence": [
                    {"id": k, "spans": [{"line": 2, "token_start": a, "token_end": b}]}
                    for k, a, b in [("panel", 0, 6), ("number", 0, 1),
                                    ("unit", 1, 2), ("oil", 2, 3)]],
            },
            "entries": [
                {"id": "entry", "items": [{"id": "item", "designation": ["oil"], "type_id": "oil"}],
                 "measurements": [{
                     "id": "m", "subject_ref": "item", "evidence": ["panel"], "function": "amount",
                     "expression": {"id": "expr", "rule": "native_vector", "terms": [
                         {"id": "term", "evidence": ["number"], "number": "2",
                          "op": "add", "unit": "gin2"}]},
                     "adopted": {"components": {"gin2": "2"}, "dimension": "mass",
                                 "standard_ref": None},
                 }]},
            ],
            "qualifications": [], "reasoning": [], "mentions": [], "relations": [],
        }
        self.measure = self.record["entries"][0]["measurements"][0]
        self.step = {"key": "m", "item": "item", "type": "oil", "prior": "mass",
                     "terms": ["term"], "number": "2", "refs": ["panel", "oil", "number"],
                     "token": [2, 1, "gin2"]}
        self.plan = {"steps": [self.step]}

    def test_exact_pins(self):
        rows = den.decisions()
        self.assertEqual(len(rows), 138)
        self.assertEqual(sum(len(p["steps"]) for _, p in rows.values()), 405)
        for version, plan in rows.values():
            self.assertRegex(version, r"^[0-9a-f]{64}$")
            for step in plan["steps"]:
                self.assertIn(step["prior"], ("mass", "capacity"))
        self.assertNotIn("P210051", rows)
        self.assertNotIn("P205021", rows)

    def test_hold_preserves_native_amount_and_function(self):
        self.measure["function"] = None
        den.repair(self.record, self.plan, self.raw)
        self.assertIsNone(self.measure["function"])
        self.assertEqual(self.measure["adopted"], dict(
            components={"atf:gin2": "2"}, dimension=None, standard_ref=None))
        term, = self.measure["expression"]["terms"]
        self.assertEqual(term["unit_evidence"], ["oil_denom_ev_m"])
        self.assertEqual(term["unit"], "atf:gin2")
        q, = self.record["qualifications"]
        self.assertEqual(q["targets"], [dict(record_id="m", field="/adopted/dimension")])
        self.assertEqual(q["support"], "ambiguous")
        self.assertEqual(q["null_reason"], "unresolved")
        self.assertEqual([o["assignments"][0]["value"] for o in q["alternatives"]["options"]],
                         ["mass", "capacity"])

    def test_marked_unit_and_shared_positive_assessment(self):
        self.raw = self.raw.replace(b"gin2", b"gin2#", 1)
        self.record["document"]["source_version"] = dict(sha256=digest(self.raw),
                                                         bytes=len(self.raw))
        self.step["token"][-1] = "gin2#"
        q = dict(id="q1", targets=[dict(record_id="m", field="/adopted"),
                                   dict(record_id="term", field="/number")],
                 support="well_supported", reasoning_ref="why")
        self.record["qualifications"].append(q)
        self.record["reasoning"].append(dict(id="why", text="The two is legible.",
                                              evidence_refs=["number"], premise_refs=[]))
        prior = deepcopy(q)
        den.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.measure["adopted"]["components"], {"atf:gin2%23": "2"})
        self.assertEqual(q, prior)
        self.assertEqual(len(self.record["qualifications"]), 2)

    def test_reuse_native_anchor_and_targeted_assessment(self):
        self.step.update(prior="capacity", claim="q1")
        self.step["refs"].append("unit")
        self.measure["expression"]["terms"][0].update(unit="atf:gin2", unit_evidence=["unit"])
        self.measure["adopted"].update(dimension="capacity", components={"atf:gin2": "2"})
        self.record["qualifications"].append(dict(
            id="q1", support="well_supported", reasoning_ref="why",
            targets=[dict(record_id="m", field="/adopted/dimension")]))
        self.record["reasoning"].append(dict(
            id="why", text="Capacity in this panel.", evidence_refs=["oil"], premise_refs=[]))
        old = deepcopy(self.record["document"]["evidence"])
        den.repair(self.record, self.plan, self.raw)
        self.assertEqual(old, self.record["document"]["evidence"])
        q, = self.record["qualifications"]
        self.assertEqual((q["id"], q["support"]), ("q1", "ambiguous"))
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"],
                         ["oil", "panel", "number", "unit"])

    def test_reject_other_occurrence_and_changed_prior(self):
        for key, value in [("token", [2, 4, "gin2"]), ("number", "3"),
                           ("refs", ["oil"]), ("prior", "capacity")]:
            with self.subTest(key=key):
                plan = deepcopy(self.plan)
                plan["steps"][0][key] = value
                prior = deepcopy(self.record)
                with self.assertRaises(ValueError):
                    den.repair(self.record, plan, self.raw)
                self.assertEqual(self.record, prior)

    def test_reject_held_dimension_and_unrelated_edited_claim(self):
        q = dict(id="q1", reasoning_ref="why", support="ambiguous",
                 targets=[dict(record_id="m", field="/adopted/dimension")])
        self.record["qualifications"].append(q)
        self.record["reasoning"].append(dict(
            id="why", text="Other evidence.", evidence_refs=["oil"], premise_refs=[]))
        with self.assertRaisesRegex(ValueError, "unexpected dimension"):
            den.repair(self.record, self.plan, self.raw)
        q["support"] = "well_supported"
        q["targets"].append(dict(record_id="term", field="/number"))
        self.step["claim"] = "q1"
        with self.assertRaisesRegex(ValueError, "dedicated"):
            den.repair(self.record, self.plan, self.raw)
