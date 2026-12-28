"""Reconstruction checks against the published source and witness layers."""
import hashlib
import json
from pathlib import Path
import unittest

from girsu import Graph, walk
from maintenance.defaults import _diagnostics, materialize


class DefaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph(Path(__file__).resolve().parents[1])

    def inputs(self, source):
        row = self.graph.record_envelope(source, current_only=False)
        return row, self.graph._source_original(json.loads(row["record_json"]))

    def rebuild(self, envelope, original, record):
        raw = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        version = hashlib.sha256(raw.encode()).hexdigest()
        return materialize(dict(envelope, record_json=raw, version_hash=version), original)

    def hold(self, record, owner, field, value):
        target = dict(record_id=owner, field=field)
        option = dict(id="new_option", assignments=[dict(target=target, value=value)])
        record["qualifications"].append(dict(
            id="new_qualification", support="ambiguous", reasoning_ref="reason1",
            targets=[target], alternatives=dict(exhaustive=False, options=[option])))

    def test_examples(self):
        for sid in ("P100144", "P100150", "P102673", "P105740", "P108499",
                    "P110130", "P110248", "P113491", "P120655", "P142506", "P145460", "P204204"):
            with self.subTest(source=sid):
                envelope, original = self.inputs(sid)
                self.assertEqual(materialize(envelope, original),
                                 next(self.graph.rows("default_records", sid)))

    def test_witness_and_version(self):
        envelope, original = self.inputs("P102673")
        with self.assertRaisesRegex(ValueError, "witness"):
            materialize(envelope, original + b" ")
        with self.assertRaisesRegex(ValueError, "version"):
            materialize(dict(envelope, record_json=envelope["record_json"] + " "), original)

    def test_receipt_completion_does_not_decide_the_recipient(self):
        entries = self.graph.record("P375059")["entries"]
        self.assertEqual(len(entries), 5)
        for entry in entries:
            self.assertEqual(entry["action"]["type"], "receipt")
            self.assertIsNone(entry["action"]["state"])
            self.assertEqual([p["ref"] for p in entry["participants"] if p["role"] == "recipient"],
                             ["m7"])

    def test_journey_origins_survive_an_unresolved_traveller_group(self):
        journey = self.graph.record("P206208")["entries"][6]
        self.assertIsNone(journey["group_members"])
        self.assertEqual([(p["ref"], p["role"]) for p in journey["places"]],
                         [("m7", "origin"), ("m8", "origin")])

    def test_held_rate_does_not_erase_the_next_written_expression(self):
        first, second = self.graph.record("P142506")["entries"][:2]
        self.assertIsNone(first["measurements"][1]["expression"])
        measure = second["measurements"][1]
        self.assertIsNone(measure["adopted"])
        expression = measure["expression"]
        self.assertEqual(expression["rule"], "unresolved")
        self.assertEqual([(t["number"], t["unit"]) for t in expression["terms"]],
                         [("20", None), ("2", "barig"), ("3", "ban2"), ("1", "sila3")])

    def test_historical_title_retention(self):
        # The older explicit retention instruction belongs to these bytes alone.
        version = "5c2fc1ddd8fe13a2325d7ce50322a00469f843d9dc76b1cb7e2513f5bc499b81"
        envelope, = self.graph.rows("history", "P105740", version)
        original = self.graph._source_original(json.loads(envelope["record_json"]))
        row = materialize(envelope, original)
        self.assertEqual(row["record"]["relations"][4]["value"]["code"], "administrator")
        branch, = (a for a in row["branches"] if a["is_identified_branch"])
        self.assertEqual((branch["status"], branch["choice"]), ("selected", "current"))
        self.assertEqual(branch["targets"], ["/relations/4/value/code"])
        self.assertIsNone(self.graph.pointer("P105740", "/relations/4/value/code"))

    def test_rebuild_edited_record(self):
        envelope, original = self.inputs("P102673")
        record = json.loads(envelope["record_json"])
        term = record["entries"][21]["measurements"][0]["expression"]["terms"][0]
        self.assertIsNone(term["number"])
        first = record["qualifications"][13]["alternatives"]["options"][0]
        first["assignments"][0]["value"] = "9"
        result = self.rebuild(envelope, original, record)
        self.assertIsNone(result["record"]["entries"][21]["measurements"][0]["adopted"])
        self.assertIsNone(result["record"]["entries"][44]["measurements"][0]["adopted"])
        self.assertEqual(result["record"]["qualifications"][13]["branch_evidence"]["version_hash"],
                         result["version_hash"])
        self.assertEqual(result["coverage"]["selected"], 0)

    def test_matching_name_without_positive_clause_is_held(self):
        envelope, original = self.inputs("P108499")
        record = json.loads(envelope["record_json"])
        record["reasoning"][9]["text"] = "This proposed restoration cannot be established."
        result = self.rebuild(envelope, original, record)
        self.assertIsNone(result["record"]["mentions"][6]["search_form"])
        self.assertEqual(result["branches"][0]["status"], "held")

    def test_reversed_recipes_and_withheld_membership(self):
        envelope, original = self.inputs("P102673")
        for owner, field, value in (("term1", "/number", "1"),
                                    ("membership1", "/state", "partial"),
                                    ("membership1", "/member_measurement_ids", ["measure1"])):
            with self.subTest(field=field):
                record = json.loads(envelope["record_json"])
                record["entries"].reverse()
                self.hold(record, owner, field, value)
                result = self.rebuild(envelope, original, record)
                values = {m["id"]: m["adopted"] for e in result["record"]["entries"]
                          for m in e.get("measurements") or ()}
                self.assertIsNone(values["measure44"])
                self.assertIsNone(values["measure47"])
                self.assertEqual(values["measure5"]["components"]["count"], "217")
                self.assertEqual(values["measure45"]["components"]["count"], "177")
                diagnostics = {d["measurement_id"]: d for d in result["diagnostics"]}
                self.assertEqual(diagnostics["measure44"]["premise_measurement_ids"],
                                 ["measure1", "measure2", "measure3", "measure4"])
                self.assertIn(diagnostics["measure44"]["pointer"],
                              diagnostics["measure47"]["changed_dependencies"])

    def test_held_measurements_hide_recipe_as_well_as_value(self):
        envelope, original = self.inputs("P132255")
        record = json.loads(envelope["record_json"])
        entry = record["entries"][1]
        q = next(q for q in record["qualifications"] if q["id"] == "q4")
        option, = q["alternatives"]["options"]
        target = dict(record_id=entry["id"], field="/measurements")
        measurement = dict(entry["measurements"][0], id="replacement",
                           adopted=option["assignments"][0]["value"])
        measurement["derivation"] = dict(measurement["derivation"], id="new_calc")
        q["targets"].append(target)
        option["assignments"] = [dict(target=target, value=[measurement])]
        result = self.rebuild(envelope, original, record)
        self.assertIsNone(result["record"]["entries"][1]["measurements"])
        self.assertEqual(result["record"]["entries"][0]["measurements"],
                         record["entries"][0]["measurements"])
        self.assertEqual(entry["measurements"][0]["id"], "measure3")

    def test_withheld_joint_authority(self):
        envelope, original = self.inputs("P102673")
        record = json.loads(envelope["record_json"])
        self.hold(record, "membership2", "/member_measurement_ids", ["measure10"])
        result = self.rebuild(envelope, original, record)
        branch = next(b for b in result["branches"] if b["qualification_id"] == "q84")
        self.assertEqual(branch["status"], "held")
        self.assertIsNone(result["record"]["entries"][44]["measurements"][0]["adopted"])

    def test_linked_inputs(self):
        # A rate depends on a group and a duration even when the recipe
        # names only the two numerical operands.
        for field in ("entries/0/group_members", "document/dates/0/measurement_ref",
                      "entries/1/measurements/0/adopted", "relations/0/members"):
            with self.subTest(field=field):
                rate = dict(id="rate", adopted=dict(population_ref="group", time_basis_ref="period"))
                duration = dict(id="duration", adopted={"components": {"u4": "2"}})
                result = dict(id="result", adopted={"components": {"sila3": "8"}},
                              derivation=dict(operation="multiply", input_measurement_ids=["rate", "n"]))
                record = dict(document=dict(dates=[dict(id="period", measurement_ref="duration")]),
                              entries=[dict(id="group", kind="group", group_members=None),
                                       dict(measurements=[duration, rate, dict(id="n", adopted={}), result])],
                              relations=[dict(id="repeat", type="repeated_representation",
                                              members=["result", "copy"])])
                ids = {v["id"]: p for p, v in walk(record) if isinstance(v, dict) and "id" in v}
                changed = "/" + field
                diagnostics = _diagnostics(record, ids, {changed}, {})
                self.assertIsNone(result["adopted"])
                self.assertEqual(diagnostics[0]["changed_dependencies"], [changed])


if __name__ == "__main__":
    unittest.main()
