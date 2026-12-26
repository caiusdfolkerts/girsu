"""Reconstruction checks against the published source and witness layers."""
import hashlib
import json
from pathlib import Path
import unittest

from girsu import Graph
from maintenance.defaults import materialize


class DefaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph(Path(__file__).resolve().parents[1])

    def inputs(self, source):
        row = self.graph.record_envelope(source, current_only=False)
        return row, self.graph._source_original(json.loads(row["record_json"]))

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

    def test_rebuild_edited_record(self):
        envelope, original = self.inputs("P102673")
        record = json.loads(envelope["record_json"])
        term = record["entries"][21]["measurements"][0]["expression"]["terms"][0]
        self.assertIsNone(term["number"])
        first = record["qualifications"][13]["alternatives"]["options"][0]
        first["assignments"][0]["value"] = "9"
        raw = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        version = hashlib.sha256(raw.encode()).hexdigest()
        result = materialize(dict(envelope, record_json=raw, version_hash=version), original)
        self.assertIsNone(result["record"]["entries"][21]["measurements"][0]["adopted"])
        self.assertIsNone(result["record"]["entries"][44]["measurements"][0]["adopted"])
        self.assertEqual(result["record"]["qualifications"][13]["branch_evidence"]["version_hash"], version)
        self.assertEqual(result["coverage"]["selected"], 0)

    def test_matching_name_without_positive_clause_is_held(self):
        envelope, original = self.inputs("P108499")
        record = json.loads(envelope["record_json"])
        record["reasoning"][9]["text"] = "This proposed restoration cannot be established."
        raw = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        version = hashlib.sha256(raw.encode()).hexdigest()
        result = materialize(dict(envelope, record_json=raw, version_hash=version), original)
        self.assertIsNone(result["record"]["mentions"][6]["search_form"])
        self.assertEqual(result["branches"][0]["status"], "held")


if __name__ == "__main__":
    unittest.main()
