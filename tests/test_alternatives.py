"""Regression checks for source-local, atomic candidate validation."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from girsu import Graph

if find_spec("jsonschema_rs"):
    from maintenance.alternatives import _project, validate_alternatives
    from maintenance.validator.common import extract_evidence, local_index, reference_errors, source_lines


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class Alternatives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph()

    def record(self, sid):
        return self.graph.evidence_record(sid)

    def test_symmetric_open_slot(self):
        record = self.record("P135669")
        original = deepcopy(record)
        index = local_index(record)
        q = index["q72"]
        pairs = []
        for option in q["alternatives"]["options"]:
            clone, _ = _project(record, q, option)
            relation = local_index(clone)["rel6"]
            pairs.append((relation["subject_id"], relation["object_id"]))
        self.assertEqual(pairs, [("m32", "m9"), ("m31", "m32")])
        self.assertEqual(record, original)
        self.assertEqual(validate_alternatives(record), [])

    def test_atomic_rate(self):
        record = self.record("P133012")
        option = local_index(record)["opt4"]
        quantity = option["assignments"][2]["value"]
        quantity["population_ref"] = "m2"
        problems = validate_alternatives(record)
        self.assertTrue(any("population_ref" in problem["detail"] for problem in problems))
        option["assignments"][1]["value"] = "amount"
        problems = validate_alternatives(record)
        self.assertTrue(any(problem["reason"] == "candidate_type" for problem in problems))

    def test_candidate_rate_denominator(self):
        record = self.record("P133012")
        index = local_index(record)
        option = index["opt4"]
        rate = option["assignments"][2]["value"]
        rate["denominator"]["components"]["count"] = "0"
        self.assertTrue(any("rate_zero_denominator" in d["detail"]
                            for d in validate_alternatives(record)))
        rate["denominator"]["components"]["count"] = "1"
        index["measure2"].update(function="rate", adopted=rate)
        index["q12"]["alternatives"].update(options=[option], exhaustive=False)
        for field, value, message in (("components", {"count": "0"}, "rate_zero_denominator"),
                                      ("components", {"bushel": "1"}, "unbound bushel"),
                                      ("components", {"atf:phantom": "1"}, "unbound atf:phantom"),
                                      ("components", {"gur": "0", "ban2": "1"}, "zero_component"),
                                      ("standard_ref", "invented", "unknown standard")):
            target = dict(record_id="measure2", field="/adopted/denominator/" + field)
            index["q12"]["targets"] = [target]
            option["assignments"] = [dict(target=target, value=value)]
            self.assertTrue(any(message in d["detail"] for d in validate_alternatives(record)))

    def test_native_candidate_requires_local_unit_evidence(self):
        record = self.record("P105796")
        lines = source_lines(self.graph._source_original(record))
        anchors = record["document"]["evidence"]
        evidence = {e["id"]: extract_evidence(e, lines) for e in anchors}
        proposal, = local_index(record)["opt14"]["assignments"]
        self.assertEqual(proposal["value"], "atf:dug")
        self.assertEqual(validate_alternatives(record, evidence), [])
        for spelling in ("atf:sila3", "atf:bushel", "atf:%64ug"):
            with self.subTest(unit=spelling):
                proposal["value"] = spelling
                self.assertTrue(any("native_unit_evidence term4" in issue["detail"]
                                    for issue in validate_alternatives(record, evidence)))

    def test_native_sign_without_a_registered_quantity(self):
        record = self.record("P100902")
        lines = source_lines(self.graph._source_original(record))
        evidence = {e["id"]: extract_evidence(e, lines) for e in record["document"]["evidence"]}
        term = local_index(record)["term4"]
        self.assertEqual(term["unit"], "atf:asz%40c")
        self.assertEqual(validate_alternatives(record, evidence), [])
        term["unit"] = "atf:asz"
        self.assertTrue(any("native_unit_evidence term4" in issue["detail"]
                            for issue in validate_alternatives(record, evidence)))

    def test_unit_candidate_without_whole_amount(self):
        record = self.record("P133012")
        index = local_index(record)
        target = dict(record_id="term2", field="/unit")
        index["q12"]["targets"].append(target)
        assignment = dict(target=target, value="bushel")
        index["opt4"]["assignments"] = [assignment]
        self.assertIsNone(index["measure2"]["adopted"])
        self.assertTrue(any("unknown_unit term2" in issue["detail"]
                            for issue in validate_alternatives(record)))
        assignment["value"] = "sila3"
        self.assertEqual(validate_alternatives(record), [])

    def test_assignment_target_and_nonmutation(self):
        record = self.record("P135669")
        option = local_index(record)["option1"]
        option["assignments"].append(deepcopy(option["assignments"][0]))
        original = deepcopy(record)
        problems = validate_alternatives(record)
        self.assertTrue(any("overlapping" in problem["detail"] for problem in problems))
        self.assertEqual(record, original)
        option["assignments"][1]["target"]["field"] = "/object_id"
        self.assertTrue(any("undeclared" in issue["detail"] for issue in validate_alternatives(record)))

    def test_overlap_across_parent_and_child_ids(self):
        record = self.record("P111610")
        index = local_index(record)
        action = index["entry3"]["action"]
        for field in ("/action/state", "/action"):
            first = {"record_id": "entry3", "field": field}
            second = {"record_id": action["id"], "field": "/state"}
            q = {"targets": [first, second]}
            assignments = [
                {"target": first, "value": action["state"] if field.endswith("state") else action},
                {"target": second, "value": "referenced"},
            ]
            for bundle in (assignments, assignments[::-1]):
                with self.assertRaisesRegex(ValueError, "overlapping"):
                    _project(record, q, {"assignments": bundle})

    def test_partial_dimension_assignment_checks_entire_vector(self):
        record = self.record("P517260")
        index = local_index(record)
        index["measure5"]["adopted"]["dimension"] = None
        q = index["q17"]
        target = {"record_id": "measure5", "field": "/adopted/dimension"}
        assignment = {"target": target, "value": "mass"}
        q["targets"].append(target)
        q["support"] = "ambiguous"
        q["alternatives"] = {"exhaustive": False, "options": [
            {"id": "dimension_option", "assignments": [assignment]}
        ]}
        self.assertTrue(any("dimension measure5: count" in error["detail"]
                            for error in validate_alternatives(record)))
        assignment["value"] = "count"
        self.assertEqual(validate_alternatives(record), [])

    def test_candidate_standard_needs_local_designation(self):
        record = self.record("P111610")
        index = local_index(record)
        lines = source_lines(self.graph._source_original(record))
        evidence = {a["id"]: extract_evidence(a, lines) for a in record["document"]["evidence"]}
        measure = index["measure2"]
        measure["evidence"].append("ev12")
        q = index["q2"]
        target = {"record_id": "measure2", "field": "/adopted/standard_ref"}
        q["targets"].append(target)
        q["alternatives"] = {"exhaustive": False, "options": [
            {"id": "standard_option", "assignments": [{"target": target, "value": "gur_lugal"}]}
        ]}
        self.assertTrue(any("standard_evidence measure2" in error["detail"]
                            for error in validate_alternatives(record, evidence)))

    def test_competing_oil_dimensions_stay_conditional(self):
        record = self.record("P100959")
        index = local_index(record)
        self.assertIsNone(index["measure8"]["adopted"]["dimension"])
        self.assertEqual(validate_alternatives(record), [])

    def test_invalid_symmetric_endpoint(self):
        record = self.record("P135669")
        option = local_index(record)["option1"]
        option["assignments"][0]["value"] = "m32"
        self.assertTrue(any("symmetric order" in issue["detail"] for issue in validate_alternatives(record)))
        option["assignments"][0]["value"] = "missing"
        self.assertTrue(any("invalid endpoint" in issue["detail"] for issue in validate_alternatives(record)))

    def test_parent_cannot_belong_to_child_group(self):
        record = self.record("P318012")
        index = local_index(record)
        family = index["rel35"]
        roster = index["entry115"]
        option = index["option7"]
        parent = next(a for a in option["assignments"] if a["target"]["field"] == "/object_id")
        parent["value"] = "m21"
        self.assertTrue(any(d["option_id"] == "option7" and "self-parentage" in d["detail"]
                            for d in validate_alternatives(record)))
        self.assertIsNone(family["object_id"])
        self.assertIsNone(roster["group_members"])
        family["object_id"] = "m21"
        roster["group_members"] = ["entry114"]
        index["entry114"]["group_members"] = ["m21"]
        self.assertIn("self-parentage rel35: m21", reference_errors(record))
        family["subject_id"] = "m21"
        self.assertIn("self-parentage rel35: m21", reference_errors(record))
        family["object_id"] = "m22"
        self.assertFalse(any("self-parentage" in e for e in reference_errors(record)))

    def test_candidate_expression(self):
        record = self.record("P113491")
        option = local_index(record)["option1"]
        option["assignments"] = [option["assignments"][0]]
        self.assertTrue(any("components disagree" in issue["detail"] for issue in validate_alternatives(record)))
        option["assignments"][0]["value"] = "6/2"
        self.assertTrue(any("nonreduced" in issue["detail"] for issue in validate_alternatives(record)))

    def test_explicit_evaluation_needs_operands(self):
        record = self.record("P113491")
        index = local_index(record)
        q = index["q74"]
        option = index["option1"]
        measure = index["measure33"]
        expr = measure["expression"]
        expr["rule"] = "unresolved"
        index["term65"]["number"] = None
        adopted = measure["adopted"]
        measure["adopted"] = None
        target = {"record_id": "measure33", "field": "/adopted"}
        q["targets"] = [target]
        option["assignments"] = [{"target": target, "value": adopted}]
        # A proposed reading alone is still permitted.
        self.assertEqual(validate_alternatives(record), [])
        for owner, field in (("expr33", "/rule"), ("measure33", "/expression/rule"),
                             ("measure33", "/expression")):
            with self.subTest(field=field):
                rule = {"record_id": owner, "field": field}
                value = dict(expr, rule="native_vector") if field == "/expression" else "native_vector"
                q["targets"] = [target, rule]
                option["assignments"] = [{"target": target, "value": adopted},
                                         {"target": rule, "value": value}]
                self.assertTrue(any("incomplete operands" in issue["detail"]
                                    for issue in validate_alternatives(record)))
                option["assignments"] = [option["assignments"][1]]
                self.assertEqual(validate_alternatives(record), [])
                number = {"record_id": "term65", "field": "/number"}
                if field != "/expression":
                    q["targets"].append(number)
                    option["assignments"].append({"target": number, "value": "1"})
                else:
                    value["terms"] = deepcopy(expr["terms"])
                    value["terms"][0]["number"] = "1"
                option["assignments"].append({"target": target, "value": adopted})
                self.assertEqual(validate_alternatives(record), [])

    def test_whole_measurement_list_checks_nested_expression(self):
        record = self.record("P113491")
        index = local_index(record)
        target = {"record_id": "entry29", "field": "/measurements"}
        index["q74"]["targets"] = [target]
        measurements = deepcopy(index["entry29"]["measurements"])
        index["option1"]["assignments"] = [{"target": target, "value": measurements}]
        self.assertEqual(validate_alternatives(record), [])
        expression = next(m["expression"] for m in measurements if m["id"] == "measure33")
        expression["terms"][0]["number"] = None
        self.assertTrue(any("incomplete operands" in issue["detail"]
                            for issue in validate_alternatives(record)))
        expression["terms"][0]["number"] = "7"
        self.assertTrue(any("components disagree" in issue["detail"]
                            for issue in validate_alternatives(record)))

    def test_repeated_attachment(self):
        record = self.record("P283821")
        party = local_index(record)["link7"]
        party.update(role="unclassified", native_label="kiszib3")
        errors = validate_alternatives(record)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["option_id"], "option1")
        self.assertIn("duplicate attachment", errors[0]["detail"])

    def test_successor_options(self):
        for sid in ("P100153", "P113491", "P130011", "P132955", "P133012", "P135906",
                    "P136145", "P201235", "P202664", "P205540", "P207133", "P283821",
                    "P315663", "P416112"):
            with self.subTest(sid=sid):
                record = self.record(sid)
                if record["document"]["revision"] > 1:
                    self.assertEqual(validate_alternatives(record), [])


if __name__ == "__main__":
    unittest.main()
