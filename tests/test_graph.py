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


if __name__ == "__main__":
    unittest.main()
