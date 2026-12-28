"""Accounting regressions for native vectors, written totals and local scope."""
from importlib.util import find_spec
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if find_spec("jsonschema_rs"):
    from girsu import Graph
    from maintenance.accounts import (
        _royal_evidence, evaluate_recipe, expression_components, recipe_inputs, validate_accounting,
    )
    from maintenance.validator.common import extract_evidence, local_index, source_lines


def native(dimension, components, standard=None):
    return {"dimension": dimension, "components": components, "standard_ref": standard}


def amount(value, subject):
    return {"adopted": value, "subject_ref": subject, "function": "amount"}


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class AccountingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph(Path(__file__).resolve().parents[1])

    def source(self, sid):
        record = self.graph.evidence_record(sid)
        lines = source_lines(self.graph._source_original(record))
        evidence = {anchor["id"]: extract_evidence(anchor, lines)
                    for anchor in record["document"]["evidence"]}
        return record, evidence, local_index(record)

    def test_exact_native_vector(self):
        terms = [
            {"op": "add", "number": "2", "unit": "gur"},
            {"op": "subtract", "number": "1/2", "unit": "sila3"},
            {"op": "add", "number": "1/3", "unit": "sila3"},
            {"op": "add", "number": None, "unit": "gur", "deleted": True},
        ]
        expr = {"rule": "native_vector", "terms": terms}
        self.assertEqual(expression_components(expr), {"gur": "2", "sila3": "-1/6"})
        terms[3].pop("deleted")
        self.assertIsNone(expression_components(expr))
        terms[3]["number"] = "2/4"
        with self.assertRaises(ValueError):
            expression_components(expr)
        expr["rule"] = "unresolved"
        self.assertIsNone(expression_components(expr))

    def test_count_subtraction_and_cancellation(self):
        expr = {"rule": "entity_count", "terms": [
            {"op": "add", "number": "10", "unit": None},
            {"op": "subtract", "number": "1", "unit": None},
        ]}
        self.assertEqual(expression_components(expr), {"count": "9"})
        expr["terms"][1]["number"] = "10"
        self.assertEqual(expression_components(expr), {"count": "0"})

    def test_one_written_operand_cannot_supply_two_copies(self):
        record, evidence, index = self.source("P131476")
        repeated = deepcopy(index["term1"])
        repeated["id"] = "copy"
        index["expr1"]["terms"].append(repeated)
        index["measure1"]["adopted"]["components"]["count"] = "1800"
        self.assertIn("duplicate_operand copy", validate_accounting(record, evidence))

    def test_count_is_not_an_arithmetic_ratio(self):
        record, evidence, index = self.source("P131476")
        index["term1"]["unit"] = "ratio"
        index["expr1"]["rule"] = "native_vector"
        index["measure1"]["adopted"] = native("ratio", {"ratio": "900"})
        self.assertIn("ratio_qualification measure1", validate_accounting(record, evidence))

    def test_standard_requires_designation_not_personal_name(self):
        record, evidence, index = self.source("P111610")
        measure = index["measure2"]
        measure["adopted"]["standard_ref"] = "gur_lugal"
        measure["evidence"].append("ev12")
        self.assertIn("standard_evidence measure2", validate_accounting(record, evidence))
        for spelling in ("gur lugal", "gur# [lugal]-ta"):
            evidence["ev12"] = spelling
            self.assertNotIn("standard_evidence measure2", validate_accounting(record, evidence))

    def test_allowance_and_recap_cannot_supply_a_composite_standard(self):
        anchors = ["a", "b"]
        spans = {"a": [dict(line=5, token_start=0, token_end=4)],
                 "b": [dict(line=6, token_start=0, token_end=3)]}
        words = dict(a="1(barig) sze lugal-ta", b="sze-bi 1(asz) gur")
        self.assertFalse(_royal_evidence(anchors, words, spans))
        for wording in ("gur sze lugal", "<<gur>> lugal", "gur lugal-ab-ba"):
            self.assertFalse(_royal_evidence(anchors, dict(words, a=wording), spans))
        continued = dict(a="sze-bi 2(asz) sze gur", b="lugal")
        self.assertTrue(_royal_evidence(anchors, continued, spans))
        spans["b"][0].update(line=5, token_start=4, token_end=5)
        self.assertTrue(_royal_evidence(anchors, continued, spans))
        spans["b"][0].update(token_start=5, token_end=6)
        self.assertFalse(_royal_evidence(anchors, continued, spans))

    def test_separate_recap_and_computation(self):
        values = {
            "a": amount(native("capacity", {"gur": "1"}), "grain"),
            "b": amount(native("capacity", {"sila3": "2"}), "grain"),
            "written": amount(native("capacity", {"gur": "4"}), "grain"),
        }
        memberships = {"m": {"member_measurement_ids": ["a", "b"], "state": "complete",
                             "target_measurement_ref": "written"}}
        recipe = {"operation": "sum_members", "membership_id": "m"}
        self.assertEqual(recipe_inputs(recipe, memberships), ["a", "b"])
        self.assertEqual(evaluate_recipe(recipe, values, memberships),
                         ("capacity", (None, None), {"gur": "1", "sila3": "2"}))
        self.assertEqual(values["written"]["adopted"]["components"], {"gur": "4"})
        memberships["m"]["state"] = "partial"
        self.assertIsNone(evaluate_recipe(recipe, values, memberships))
        memberships["m"]["state"] = "complete"
        values["b"]["adopted"]["standard_ref"] = "gur_lugal"
        with self.assertRaisesRegex(ValueError, "standards"):
            evaluate_recipe(recipe, values, memberships)
        values["b"]["adopted"] = None
        self.assertIsNone(evaluate_recipe(recipe, values, memberships))

    def test_one_input_cannot_be_added_to_itself(self):
        values = {"n": amount(native("count", {"count": "5"}), "flock")}
        recipe = {"operation": "add", "input_measurement_ids": ["n", "n"]}
        with self.assertRaisesRegex(ValueError, "duplicate additive operand"):
            evaluate_recipe(recipe, values, {})
        recipe["operation"] = "subtract"
        self.assertEqual(evaluate_recipe(recipe, values, {})[-1], {"count": "0"})

    def test_rate_and_ratio(self):
        values = {
            "n": amount(native("count", {"count": "5"}), "flock"),
            "r": {"function": "rate", "subject_ref": "grain", "adopted": {
                "numerator": native("capacity", {"sila3": "3/2"}),
                "denominator": native("count", {"count": "1"}),
                "population_ref": "flock",
            }},
        }
        recipe = {"operation": "multiply", "input_measurement_ids": ["r", "n"]}
        self.assertEqual(evaluate_recipe(recipe, values, {}),
                         ("capacity", (None, None), {"sila3": "15/2"}))
        values["n"]["subject_ref"] = "other"
        with self.assertRaisesRegex(ValueError, "population"):
            evaluate_recipe(recipe, values, {})
        values["n"]["subject_ref"] = "flock"
        values["r"]["adopted"]["denominator"]["components"]["count"] = "0"
        with self.assertRaisesRegex(ValueError, "zero denominator"):
            evaluate_recipe(recipe, values, {})
        values["r"] = amount(native("count", {"count": "2"}), "flock")
        recipe["operation"] = "divide"
        self.assertEqual(evaluate_recipe(recipe, values, {}),
                         ("ratio", (None, None), {"ratio": "2/5"}))

    def test_dimension_only_uncertainty(self):
        record, evidence, index = self.source("P111745")
        self.assertEqual(validate_accounting(record, evidence), [])
        self.assertIsNone(index["measure22"]["adopted"]["numerator"]["dimension"])
        index["q6"]["targets"][0]["field"] = "/adopted/numerator"
        self.assertIn("ambiguous_adopted measure22", validate_accounting(record, evidence))

    def test_documentary_correspondence(self):
        record, evidence, index = self.source("P204992")
        self.assertEqual(validate_accounting(record, evidence), [])
        pair = index["rel10"]["documentary_correspondence"]["item_pairs"][0]
        pair["right_item_id"] = pair["left_item_id"]
        self.assertIn("documentary_correspondence rel10", validate_accounting(record, evidence))

    def test_qualified_witness_detail(self):
        record, evidence, index = self.source("P116312")
        self.assertEqual(validate_accounting(record, evidence), [])
        index["q6"]["targets"] = index["q6"]["targets"][:1]
        self.assertIn("repeated_subject rel8", validate_accounting(record, evidence))

    def test_compound_and_guarded_operands(self):
        record, evidence, index = self.source("P204466")
        self.assertEqual(validate_accounting(record, evidence), [])
        index["term204"]["number"] = "3"
        self.assertIn("numeral_fidelity term204", validate_accounting(record, evidence))

    def test_operand_order(self):
        record, evidence, index = self.source("P110517")
        self.assertEqual(validate_accounting(record, evidence), [])
        index["membership1"]["member_measurement_ids"].reverse()
        index["expr1"]["terms"].reverse()
        errors = validate_accounting(record, evidence)
        self.assertIn("member_order membership1", errors)
        self.assertIn("term_order measure1", errors)

    def test_complete_membership_dimensions(self):
        record, evidence, index = self.source("P110517")
        membership = index["membership1"]
        member = membership["member_measurement_ids"][0]
        index[member]["adopted"]["dimension"] = "length"
        errors = validate_accounting(record, evidence)
        self.assertTrue(any(error.startswith(f"membership_dimension membership1: {member}")
                            for error in errors))
        membership["state"] = "partial"
        self.assertFalse(any(error.startswith("membership_dimension")
                             for error in validate_accounting(record, evidence)))

    def test_monthly_subtotal_is_rate_numerator(self):
        for sid, mid in (("P205733", "measure9"), ("P361789", "measure6"),
                         ("P378064", "measure13")):
            with self.subTest(sid=sid):
                record, evidence, index = self.source(sid)
                self.assertEqual(validate_accounting(record, evidence), [])
                rate = index[mid]["adopted"]
                self.assertEqual(rate["denominator"]["components"], {"month": "1"})
                rate["time_basis_ref"] = "date1"
                errors = validate_accounting(record, evidence)
                self.assertTrue(any(error.startswith("membership_rate_basis") for error in errors))

    def test_complete_membership_rejects_rate_as_addend(self):
        record, evidence, index = self.source("P205733")
        index["membership2"]["member_measurement_ids"] = ["measure9"]
        errors = validate_accounting(record, evidence)
        self.assertIn("membership_rate_member membership2: measure9", errors)

    def test_avoid_double_counting_nested_recaps(self):
        record, evidence, index = self.source("P132999")
        self.assertEqual(validate_accounting(record, evidence), [])
        index["membership4"]["member_measurement_ids"].append("measure12")
        self.assertTrue(any(error.startswith("overlapping_members") for error in
                            validate_accounting(record, evidence)))

    def test_multiple_overlaps_have_a_stable_diagnostic(self):
        version = "8bc28951025863607975558f226eebba0b4d9bcebe6f210a9d832653afb87413"
        record = self.graph.resolve_record_pointer(
            version, source_id="P110590", include_history=True)["value"]
        lines = source_lines(self.graph._source_original(record))
        evidence = {a["id"]: extract_evidence(a, lines) for a in record["document"]["evidence"]}
        self.assertEqual(sorted(validate_accounting(record, evidence)),
                         ["member_order membership12", "overlapping_members measure74: measure27"])


if __name__ == "__main__":
    unittest.main()
