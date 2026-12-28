"""Function constraints on conditional account arithmetic."""
import unittest

from maintenance.graph.linear import Linear
from maintenance.graph.network import Network


def count(number):
    return {"dimension": "count", "components": {"count": str(number)}, "standard_ref": None}


def measurement(key, value, function="amount", **fields):
    return {"id": key, "function": function, "subject_ref": None, "adopted": value, **fields}


def network(first, second, total, state="complete"):
    membership = {"id": "m", "target_measurement_ref": total["id"], "state": state,
                  "member_measurement_ids": [first["id"], second["id"]]}
    record = {
        "document": {}, "mentions": [], "relations": [], "qualifications": [], "reasoning": [],
        "entries": [
            {"id": "e1", "kind": "detail", "measurements": [first, second]},
            {"id": "e2", "kind": "total", "measurements": [total], "membership": membership},
        ],
    }
    return Network(record, {"source_id": "P100000", "version_hash": "fixture"})


class NetworkTests(unittest.TestCase):
    def test_external_membership_and_subject_qualifications(self):
        recipe = {"id": "sum", "operation": "sum_members", "membership_id": "m"}
        graph = network(measurement("a", count(5)), measurement("b", count(7)),
                        measurement("c", count(12)))
        record = graph.record
        record["entries"].extend([
            {"id": "e3", "kind": "calculation", "measurements": [
                measurement("d", None, subject_ref="grain", derivation=recipe)]},
            {"id": "e4", "kind": "detail", "items": [{"id": "grain"}, {"id": "other"}]},
        ])
        record["qualifications"] = [
            {"id": "q1", "targets": [{"record_id": "m", "field": "/member_measurement_ids"}]},
            {"id": "q2", "targets": [{"record_id": "grain", "field": "/type_id"}]},
            {"id": "q3", "targets": [{"record_id": "other", "field": "/type_id"}]},
        ]
        graph = Network(record, graph.binding)
        result = graph.build()
        linear = Linear(graph).build()
        for row in (result["derivations"][0], result["inferences"][0],
                    linear["components"][0], linear["inferences"][0]):
            self.assertEqual([q["id"] for q in row["qualifications"]], ["q1", "q2"])
        scope = result["derivations"][0]["qualification_scope_ids"]
        self.assertTrue({"grain", "m"}.issubset(scope))
        self.assertNotIn("other", scope)
        self.assertEqual(result["inferences"][0]["value"], count(12))
        self.assertEqual(linear["inferences"][0]["value"], count(12))

    def test_inferred_input_inherits_separate_membership(self):
        graph = network(measurement("a", None), measurement("b", count(7)),
                        measurement("c", count(12)))
        record = graph.record
        record["entries"].append({"id": "e3", "kind": "calculation", "measurements": [
            measurement("d", None, derivation={"id": "copy", "operation": "copy",
                                               "input_measurement_ids": ["a"]})]})
        record["entries"].append({"id": "e4", "kind": "group",
                                 "membership": record["entries"][1].pop("membership")})
        record["qualifications"] = [
            {"id": "q1", "targets": [{"record_id": "m", "field": "/member_measurement_ids"}]}]
        result = Network(record, graph.binding).build()
        self.assertEqual(result["inferences"][1]["value"], count(5))
        self.assertIn("m", result["inferences"][1]["qualification_scope_ids"])
        self.assertEqual(result["inferences"][1]["qualifications"], record["qualifications"])

    def test_complete_scope_requires_quantity_functions(self):
        for function in (None, "rate"):
            for missing in ("member", "target"):
                with self.subTest(function=function, missing=missing):
                    member = measurement("a", None if missing == "member" else count(5))
                    total = measurement("c", None if missing == "target" else count(12))
                    (member if missing == "member" else total)["function"] = function
                    graph = network(member, measurement("b", count(7)), total)
                    result = graph.build()
                    self.assertFalse(result["inferences"])
                    self.assertEqual(result["equations"][0]["status"], "unresolved")
                    self.assertNotIn("target_minus_known_members", result["equations"][0])
                    self.assertFalse(Linear(graph).build()["inferences"])

    def test_partial_membership_only_sums_known_quantities(self):
        for state in ("complete", "partial"):
            with self.subTest(state=state):
                graph = network(measurement("a", count(5), None), measurement("b", count(7)),
                                measurement("c", count(12)), state)
                equation = graph.build()["equations"][0]
                self.assertEqual(equation["status"], "unresolved")
                self.assertNotIn("known_members_sum", equation)
        graph = network(measurement("a", count(5)), measurement("b", count(7)),
                        measurement("c", None, "rate"), "partial")
        equation = graph.build()["equations"][0]
        self.assertEqual(equation["status"], "partial_subtotal_only")
        self.assertEqual(equation["known_members_sum"], count(12))
        self.assertNotIn("target_minus_known_members", equation)

    def test_copy_cannot_promote_a_held_function(self):
        for function in (None, "rate"):
            with self.subTest(function=function):
                recipe = {"id": "copy", "operation": "copy", "input_measurement_ids": ["a"]}
                graph = network(measurement("a", count(5)), measurement("b", None),
                                measurement("c", None, function, derivation=recipe), "partial")
                result = graph.build()
                self.assertFalse(result["inferences"])
                self.assertEqual(result["derivations"][0]["status"], "unresolved")
                self.assertNotIn("computed", result["derivations"][0])
                self.assertEqual(graph.values["a"], count(5))
                self.assertIsNone(graph.values["c"])

    def test_recipe_cannot_use_an_unclassified_operand(self):
        recipe = {"id": "copy", "operation": "copy", "input_measurement_ids": ["a"]}
        graph = network(measurement("a", count(5), None), measurement("b", count(7)),
                        measurement("c", None, derivation=recipe))
        result = graph.build()
        self.assertFalse(result["inferences"])
        self.assertEqual(result["derivations"][0]["status"], "unresolved")
        self.assertNotIn("computed", result["derivations"][0])
        self.assertIsNone(graph.values["c"])

    def test_adopted_rate_numerator_and_explicit_multiplication(self):
        rate = {"numerator": count(2), "denominator": count(1), "population_ref": "flock"}
        recipe = {"id": "product", "operation": "multiply", "input_measurement_ids": ["a", "b"]}
        graph = network(measurement("a", rate, "rate"), measurement("b", count(5), subject_ref="flock"),
                        measurement("c", None, derivation=recipe), "partial")
        result = graph.build()
        self.assertEqual(result["inferences"][0]["value"], count(10))
        self.assertEqual(result["equations"][0]["status"], "unresolved")
        recipe = {"id": "copy", "operation": "copy", "input_measurement_ids": ["a"]}
        graph = network(measurement("a", count(2)), measurement("b", count(5)),
                        measurement("c", rate, "rate", derivation=recipe), "partial")
        result = graph.build()
        self.assertFalse(result["inferences"])
        self.assertEqual(result["derivations"][0]["computed"], rate["numerator"])
        self.assertEqual(graph.values["c"], rate)

    def test_native_standard_on_conditional_remainder(self):
        for label in (None, "atf:lugal"):
            def capacity(amount):
                value = dict(dimension="capacity", components={"gur": str(amount)}, standard_ref=None)
                if label:
                    value["native_standard"] = {"native_term_id": label}
                return value

            graph = network(measurement("a", None), measurement("b", capacity(7)),
                            measurement("c", capacity(12)))
            inference, = graph.build()["inferences"]
            self.assertEqual(inference["value"], capacity(5))
            self.assertEqual(inference["assertion_layer"], "derived_conditional")
            absent = any(c.startswith("Standard unspecified") for c in inference["conditions"])
            self.assertEqual(absent, label is None)

    def test_valid_complete_memberships(self):
        for function, dimension, unit in (("amount", "count", "count"), ("duration", "time", "u4"),
                                          ("relative_work", "relative_work", "ratio")):
            with self.subTest(function=function):
                def value(number):
                    return {"dimension": dimension, "components": {unit: str(number)}, "standard_ref": None}

                graph = network(measurement("a", None, function), measurement("b", value(7), function),
                                measurement("c", value(12), function))
                result = graph.build()
                self.assertEqual(result["inferences"][0]["value"], value(5))
                self.assertEqual(result["equations"][0]["status"], "componentwise_consistent")


if __name__ == "__main__":
    unittest.main()
