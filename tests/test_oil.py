from copy import deepcopy
import unittest

from maintenance import oil


def example():
    return dict(
        document=dict(source_id="P000001", evidence=[
            dict(id=key, spans=[dict(line=5, token_start=n, token_end=n + 1)])
            for n, key in enumerate(("n", "unit", "oil"))]),
        entries=[dict(id="entry", items=[dict(id="item", type_id="oil", designation=["oil"])],
                      measurements=[dict(
                          id="m", function="amount", subject_ref="item", evidence=["n", "unit"],
                          expression=dict(rule="native_vector", terms=[
                              dict(id="term", number="2", op="add", unit="atf:id-gur2",
                                   evidence=["n"], unit_evidence=["unit"])]),
                          adopted=dict(dimension="count", components={"atf:id-gur2": "2"},
                                       standard_ref=None))])],
        qualifications=[], reasoning=[], relations=[], mentions=[])


class OilDecisions(unittest.TestCase):
    def setUp(self):
        self.plan = [["m", "item", "count", ["n", "unit", "oil"]]]

    def test_pins(self):
        rows = oil.decisions()
        self.assertEqual(len(rows), 59)
        self.assertEqual(sum(len(plan) for _, plan in rows.values()), 248)
        self.assertEqual(sum(len(step) == 5 for _, plan in rows.values() for step in plan), 105)
        for version, _ in rows.values():
            self.assertRegex(version, r"^[0-9a-f]{64}$")

    def test_axis_only(self):
        for axis in ("count", "capacity"):
            record = example()
            measure, = record["entries"][0]["measurements"]
            measure["adopted"]["dimension"] = axis
            prior = deepcopy(record)
            edits = oil.repair(record, [["m", "item", axis, ["n", "unit", "oil"]]])
            self.assertEqual(edits[0]["prior"], axis)
            self.assertIsNone(measure["adopted"]["dimension"])
            self.assertEqual(measure["adopted"]["components"], {"atf:id-gur2": "2"})
            q, = record.pop("qualifications")
            reason, = record.pop("reasoning")
            self.assertEqual(q["null_reason"], "unresolved")
            self.assertEqual(q["targets"], [{"record_id": "m", "field": "/adopted/dimension"}])
            self.assertEqual(q["alternatives"]["options"][0]["assignments"][0]["value"], axis)
            self.assertEqual(reason["evidence_refs"], ["n", "unit", "oil"])
            measure["adopted"]["dimension"] = axis
            del prior["qualifications"], prior["reasoning"]
            self.assertEqual(record, prior)

    def test_reject_stale_or_already_qualified_fields(self):
        record = example()
        with self.assertRaisesRegex(ValueError, "changed oil evidence"):
            oil.repair(record, [["m", "item", "count", ["n", "oil"]]])
        with self.assertRaisesRegex(ValueError, "changed oil quantity"):
            oil.repair(record, [["m", "item", "capacity", ["n", "unit", "oil"]]])
        record["qualifications"].append(dict(id="q1", targets=[dict(record_id="m", field="/adopted")]))
        with self.assertRaisesRegex(ValueError, "already qualified"):
            oil.repair(record, self.plan)

    def test_reuse_dedicated_assessment(self):
        record = example()
        q = dict(id="q1", support="well_supported", reasoning_ref="why",
                 targets=[dict(record_id="m", field="/adopted")])
        reason = dict(id="why", text="Keep the native oil amount.", evidence_refs=["oil"],
                      premise_refs=[])
        record["qualifications"].append(q)
        record["reasoning"].append(reason)
        plan = [["m", "item", "count", ["n", "unit", "oil"], "q1"]]
        q["targets"].append(dict(record_id="item", field="/type_id"))
        with self.assertRaisesRegex(ValueError, "dedicated"):
            oil.repair(record, plan)
        q["targets"].pop()
        oil.repair(record, plan)
        self.assertEqual(len(record["qualifications"]), 1)
        self.assertEqual(q["targets"], [dict(record_id="m", field="/adopted/dimension")])
        self.assertEqual(reason["evidence_refs"], ["oil", "n", "unit"])

    def test_supported_extension_keeps_original_axis(self):
        record = example()
        record["document"]["source_id"] = "P122996"
        measure, = record["entries"][0]["measurements"]
        measure["id"] = "measure32"
        measure["adopted"]["dimension"] = "capacity"
        q = dict(id="q10", support="well_supported", reasoning_ref="why",
                 targets=[dict(record_id="measure27", field="/adopted")])
        reason = dict(id="why", text="Comparison.", evidence_refs=["oil"],
                      supporting_evidence_refs=["parallel"])
        record["qualifications"].append(q)
        record["reasoning"].append(reason)
        prior = deepcopy(measure)
        oil.repair(record, [["measure32", "item", "capacity", ["oil", "unit", "n"], "q10"]])
        self.assertEqual(measure, prior)
        self.assertEqual(q["targets"][-1], dict(record_id="measure32", field="/adopted/dimension"))
        self.assertEqual(reason["evidence_refs"], ["oil", "unit", "n"])
        self.assertEqual(reason["supporting_evidence_refs"], ["parallel"])
