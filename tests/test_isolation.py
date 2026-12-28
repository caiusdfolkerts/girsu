"""Tests for conditional references on otherwise valid records."""

from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from girsu import Graph
if find_spec("jsonschema_rs"):
    from maintenance.validator import local_index, validate


@unittest.skipUnless(find_spec("jsonschema_rs"), "maintenance dependency jsonschema-rs")
class Isolation(unittest.TestCase):
    def source(self, sid):
        graph = Graph()
        record = graph.evidence_record(sid)
        original = graph._source_original(record)
        self.assertEqual(validate(record, original), [])
        return record, original, local_index(record)

    def test_candidate_cannot_bind_an_adopted_unit(self):
        record, original, index = self.source("P123151")
        quantity = index["measure1"]["adopted"]
        option = dict(id="candidate_unit", assignments=[
            dict(target=index["q4"]["targets"][0], value=deepcopy(quantity))])
        index["q4"]["alternatives"] = dict(exhaustive=False, options=[option])
        self.assertEqual(validate(record, original), [])
        del quantity["unit_evidence"]
        self.assertTrue(any("unbound atf:dug" in error for error in validate(record, original)))

    def test_qualification_target_must_be_encoded(self):
        record, original, index = self.source("P132255")
        index["q1"]["targets"].append(dict(record_id="candidate2", field="/assignments"))
        self.assertTrue(any("candidate-only target" in error for error in validate(record, original)))


if __name__ == "__main__":
    unittest.main()
