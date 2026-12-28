"""Regression cases for evidence graph reconstruction and proof integrity."""
import hashlib
import json
from pathlib import Path
import unittest

from girsu import Graph
from maintenance.graph import connected, index_binding, rebuild
from maintenance.graph.accounting import encode
from maintenance.graph.bounds import closure


class GraphReconstruction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = Graph(Path(__file__).resolve().parents[1])

    def inputs(self, *identifiers):
        records = [next(self.reader.rows("records", sid)) for sid in identifiers]
        sources = [self.reader.source(sid) for sid in identifiers]
        return records, sources

    def test_connected_matches_examples(self):
        for sid in ("P100144", "P100150", "P102673", "P145460", "P100166"):
            records, sources = self.inputs(sid)
            actual = connected(records[0], sources[0])
            self.assertEqual(actual, next(self.reader.rows("connected", sid)))
            self.assertFalse(actual["identity_unions"])
            self.assertEqual(index_binding("connected", actual),
                             {"source_id": sid, "version_hash": records[0]["version_hash"]})

    def test_wrong_version_rejected(self):
        records, sources = self.inputs("P100144")
        records[0]["record_json"] += " "
        with self.assertRaisesRegex(ValueError, "canonical hash"):
            connected(records[0], sources[0])

    def test_temporal_and_alternatives(self):
        for sid in ("P108515", "P119659", "P102673", "P114385"):
            build = rebuild(*self.inputs(sid))
            for name in ("temporal", "alternatives", "alternative_connections"):
                self.assertEqual(list(build[name]), list(self.reader.rows(name, sid)))

    def test_shared_id_stability_and_retirement(self):
        records, sources = self.inputs("P100144", "P100146")
        build = rebuild(records, sources, hub_max=100)
        hubs = list(build["shared_hubs"])
        self.assertTrue(hubs)
        self.assertTrue(all(h["id"] > 100 for h in hubs))
        repeated = rebuild(records[::-1], sources[::-1], hubs=hubs, hub_max=build.hub_max)
        self.assertEqual(list(repeated["shared_hubs"]), hubs)
        self.assertEqual(list(repeated["shared_incidences"]), list(build["shared_incidences"]))
        single = rebuild(records[:1], sources[:1], hubs=hubs, hub_max=build.hub_max)
        self.assertEqual(list(single["shared_hubs"]), [])
        self.assertEqual(single.hub_max, build.hub_max)

    def test_proof_locators_and_logical_streams(self):
        build = rebuild(*self.inputs("P102673", "P110130", "P100166"))
        datasets = ["accounting_accounts", "accounting_linear_systems"]
        rows = {name: list(build[name]) for name in datasets}
        for name in datasets:
            data = b"".join(encode(row) + b"\n" for row in rows[name])
            self.assertEqual(build.artifacts[name]["sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(build.artifacts[name]["bytes"], len(data))
            for row in rows[name]:
                sid = row["binding"]["source_id"]
                self.assertEqual(row, next(self.reader.rows(name, sid)))
        conclusions = list(build["accounting_conclusions"])
        self.assertTrue(conclusions)
        for conclusion in conclusions:
            self.assertEqual(conclusion["conclusion_id"], hashlib.sha256(encode(conclusion["key"])).hexdigest())
            for proof in conclusion["proofs"]:
                name = next(n for n, article in build.artifacts.items() if article["name"].endswith(proof["artifact"]))
                source = rows[name][proof["jsonl_line"] - 1]
                referenced = source["inferences"][int(proof["json_pointer"].split("/")[-1])]
                self.assertEqual(referenced["value"], conclusion["key"]["typed_value"])
                self.assertEqual(referenced["output"]["json_pointer"], conclusion["target"]["json_pointer"])
                self.assertEqual(proof["artifact_sha256"], build.artifacts[name]["sha256"])
        self.assertEqual(conclusions, list(build["accounting_conclusions"]))
        self.assertEqual(list(build["count_bounds"]), list(self.reader.rows("count_bounds", "P110130")))

    def test_sign_aware_closure(self):
        premises = [{"variable": "x", "rule": "nonnegative_physical_count_premise"}]
        equations = [{"coefficients": {"x": "1", "y": "-1"}, "rhs": "-7/3"}]
        result = closure(premises, equations)
        self.assertEqual(result["status"], "fixed_point")
        self.assertEqual(result["bounds"][1]["value"], "7/3")
        self.assertEqual(result["proofs"][1]["certificate"]["terms"][0]["proof_id"], "bound1")
        self.assertFalse(result["conflicts"])

    def test_canonical_mutation_does_not_change_default(self):
        records, sources = self.inputs("P100144")
        original = json.loads(records[0]["record_json"])
        original["document"]["edition"] = "Example"
        raw = encode(original) + b"\n"
        records[0]["record_json"] = raw.decode()
        records[0]["version_hash"] = hashlib.sha256(raw).hexdigest()
        sources[0]["current_version_hash"] = records[0]["version_hash"]
        build = rebuild(records, sources)
        self.assertEqual(next(build["connected"])["binding"]["version_hash"], records[0]["version_hash"])
        self.assertNotEqual(self.reader.evidence_record("P100144")["document"]["edition"], "Example")


class GraphFieldScope(unittest.TestCase):
    def test_quantity_features_are_shared_on_rate_components_too(self):
        from maintenance.graph.shared import assignment_feature

        owners = {"m": ("measurement", {})}
        for path in ("/adopted", "/adopted/numerator", "/adopted/denominator"):
            for key, value, expected in (
                ("dimension", "mass", ("controlled_concept", "quantity.dimension", "mass")),
                ("standard_ref", "s", ("controlled_reference", "interpreted_standard", "s")),
            ):
                target = {"record_id": "m", "field": path + "/" + key}
                with self.subTest(path=path, key=key):
                    self.assertEqual(assignment_feature({"target": target, "value": value}, owners), expected)

    def test_candidate_occurrence_uses_the_same_feature_as_the_attribute(self):
        from maintenance.graph.shared import assignment_feature

        target = {"record_id": "d", "field": "/occurrence/value"}
        for value, expected in ((2, None), ("atf:min", ("exact_lexical_feature", "native_id", "atf:min"))):
            self.assertEqual(assignment_feature({"target": target, "value": value}, {"d": ("date", {})}),
                             expected)

    def test_candidate_population_is_an_item_or_group(self):
        from maintenance.graph.alternatives import endpoint_error

        def invalid(owner_kind, **fields):
            return endpoint_error(("measurement", {}), "population_ref", (owner_kind, fields))

        self.assertFalse(invalid("item"))
        self.assertFalse(invalid("entry", kind="group"))
        self.assertTrue(invalid("entry", kind="detail"))
        self.assertTrue(invalid("measurement"))

    def test_candidate_scope_is_distinct_from_endpoint(self):
        from maintenance.graph.connected import references

        def edge(field):
            assignment = {"target": {"record_id": "r", "field": field}, "value": ["e"]}
            return list(references(assignment, "assignment"))

        self.assertEqual(edge("/scope_refs"), [("reference:scope:value", "/value/0", "e")])
        self.assertEqual(edge("/members"), [("reference:encoded_endpoint:value", "/value/0", "e")])
        self.assertEqual(edge("/native_label"), [])

    def test_candidate_attribute_needs_another_source(self):
        from maintenance.graph.shared import Hubs

        target = {"record_id": "i", "field": "/attributes/material/value"}
        item = {"id": "i", "attributes": {"material": {"value": None}}}
        option = {"id": "o", "assignments": [{"target": target, "value": "atf:siki"}]}
        q = {"id": "q", "targets": [target], "alternatives": {"exhaustive": False, "options": [option]}}
        candidate = {"entries": [{"id": "e", "items": [item]}], "relations": [], "reasoning": [],
                     "qualifications": [q]}
        observed = {"entries": [{"id": "e", "items": [{"id": "i", "native_term_id": "atf:siki"}]}],
                    "relations": [], "reasoning": [], "qualifications": []}
        hubs = Hubs()
        hubs.add(candidate)
        hubs.finish()
        self.assertEqual(hubs.hubs(), [])
        hubs.add(observed)
        hubs.finish()
        self.assertEqual(hubs.hubs(), [{"id": 1, "kind": "exact_lexical_feature", "namespace": "native_id",
                                       "value": "atf:siki", "records": 2, "incidences": 2}])
        row = {"source_id": "P100000", "version_hash": "fixture", "record_no": 1}
        owner = "/qualifications/0/alternatives/options/0"
        assignment = owner + "/assignments/0"
        self.assertEqual(hubs.incidences(row, candidate)["incidences"],
                         [[1, owner, assignment + "/value", "value",
                           {"assignment": assignment, "target": "/entries/0/items/0/attributes/material/value"}]])
        self.assertIsNone(item["attributes"]["material"]["value"])

    def test_account_entry_preserves_local_qualification_scope(self):
        from maintenance.graph.network import Network

        def target(key, field):
            return {"record_id": key, "field": field}

        entry = {"id": "e", "kind": "detail", "action": {"id": "a", "type": None},
                 "participants": [{"id": "p", "role": None, "ref": "m"}],
                 "dates": [{"id": "d", "role": None, "ref": "t"}],
                 "places": [{"id": "l", "ref": None}], "purposes": [{"id": "u", "ref": None}],
                 "items": [{"id": "i", "attributes": {"sex": {"value": None}}}]}
        local = [target("a", "/type"), target("p", "/role"), target("d", "/role"),
                 target("l", "/ref"), target("u", "/ref"), target("i", "/attributes/sex/value")]
        quals = [{"id": f"q{n}", "targets": [t]} for n, t in enumerate(local)]
        quals.append({"id": "joint", "targets": local[:2]})
        other = [{"id": key, "targets": [t]} for key, t in (
            ("mention", target("m", "/kind")), ("date", target("t", "/day")),
            ("adjacent", target("e2", "/kind")))]
        record = {"document": {"dates": [{"id": "t", "day": None}]}, "mentions": [{"id": "m", "kind": None}],
                  "entries": [entry, {"id": "e2", "kind": "detail"}], "relations": [],
                  "reasoning": [], "qualifications": quals + other}
        account = Network(record, {"source_id": "P100000", "version_hash": "fixture"}).build()
        self.assertEqual(account["entries"][0]["qualifications"], quals)
        self.assertEqual(account["entries"][1]["qualifications"], other[-1:])


if __name__ == "__main__":
    unittest.main()
