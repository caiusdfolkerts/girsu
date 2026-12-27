from hashlib import sha256
import unittest

from maintenance import oil_portions
from maintenance.accounts import evaluate_recipe, expression_components


ORIGINAL = b"&P000001\n1. 2(disz) id-gur2 i3\n"


def example():
    return dict(
        document=dict(source_id="P000001",
                      source_version=dict(sha256=sha256(ORIGINAL).hexdigest(), bytes=len(ORIGINAL)),
                      evidence=[
                          dict(id="num", spans=[dict(line=2, token_start=0, token_end=1)]),
                          dict(id="phrase", spans=[dict(line=2, token_start=1, token_end=3)])]),
        entries=[dict(id="entry", items=[dict(id="item", type_id="unclassified",
                                              designation=["phrase"])],
                      measurements=[dict(
                          id="m", function="amount", subject_ref="item", evidence=["num", "phrase"],
                          expression=dict(id="expr", rule="entity_count", terms=[
                              dict(id="term", number="2", op="add", unit="count", evidence=["num"])]),
                          adopted=dict(dimension="count", components={"count": "2"},
                                       standard_ref=None))])],
        qualifications=[], reasoning=[], relations=[], mentions=[])


class OilPortions(unittest.TestCase):
    def setUp(self):
        self.plan = dict(steps=[["m", "item", "term", "2", "count", 2, 1, "portion_unit_m", None]],
                         reasons=[])

    def test_exact_plan_sizes(self):
        plans = oil_portions.decisions()
        self.assertEqual(len(plans), 18)
        self.assertEqual(sum(len(plan["steps"]) for _, plan in plans.values()), 43)
        self.assertEqual(len(plans["P202109"][1]["steps"]), 8)
        self.assertEqual(len(plans["P108490"][1]["steps"]), 4)

    def test_native_magnitude_and_count_candidate(self):
        record = example()
        oil_portions.repair(record, self.plan, ORIGINAL)
        measure, = record["entries"][0]["measurements"]
        self.assertEqual(measure["adopted"], dict(dimension=None, components={"atf:id-gur2": "2"},
                                                  standard_ref=None))
        self.assertEqual(expression_components(measure["expression"]), {"atf:id-gur2": "2"})
        self.assertEqual(measure["expression"]["terms"][0]["unit_evidence"], ["portion_unit_m"])
        self.assertEqual(record["document"]["evidence"][-1]["spans"],
                         [dict(line=2, token_start=1, token_end=2)])
        q, = record["qualifications"]
        self.assertEqual(q["alternatives"]["options"][0]["assignments"],
                         [dict(target=dict(record_id="m", field="/adopted/dimension"),
                               value="count")])

    def test_same_unit_comparison(self):
        record = example()
        oil_portions.repair(record, self.plan, ORIGINAL)
        measure, = record["entries"][0]["measurements"]
        other = dict(adopted=dict(components={"atf:id-gur2": "1"}, dimension=None,
                                  standard_ref=None))
        result = evaluate_recipe(dict(operation="divide", input_measurement_ids=["m", "other"]),
                                 {"m": measure, "other": other}, {})
        self.assertEqual(result[-1], {"ratio": "2"})

    def test_changed_evidence_rejected(self):
        record = example()
        self.plan["steps"][0][6] = 2
        with self.assertRaisesRegex(ValueError, "missing local denomination"):
            oil_portions.repair(record, self.plan, ORIGINAL)

    def test_preserve_other_qualified_fields(self):
        record = example()
        q = dict(id="q1", reasoning_ref="why", support="well_supported",
                 targets=[dict(record_id="item", field="/type_id"),
                          dict(record_id="m", field="/adopted")])
        record["qualifications"].append(q)
        record["reasoning"].append(dict(id="why", evidence_refs=["phrase"], text="One count."))
        self.plan["steps"][0][-1] = "q1"
        self.plan["reasons"] = [["why", "One count.", "Keep the written native unit."]]
        oil_portions.repair(record, self.plan, ORIGINAL)
        self.assertEqual(q["targets"], [dict(record_id="item", field="/type_id"),
                                        dict(record_id="m", field="/expression")])
        self.assertEqual(record["reasoning"][0]["evidence_refs"], ["phrase", "portion_unit_m"])
