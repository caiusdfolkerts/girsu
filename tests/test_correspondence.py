"""Isolate V1 correspondence guards on the two workforce panels of P122885."""

from copy import deepcopy
from pathlib import Path
import unittest

from girsu import Graph
from maintenance.accounts import validate_accounting
from maintenance.graph.network import Network
from maintenance.validator import _witness
from maintenance.validator.common import local_index


class CorrespondenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        graph = Graph(Path(__file__).resolve().parents[1])
        cls.fixture = record = graph.evidence_record("P122885")
        cls.evidence, _ = _witness(record["document"], graph._source_original(record))
        # The original release used two unclassified relations. Exercise the
        # same example before and after rebuilding the canonical selection.
        index = local_index(record)
        for key, members, qid in (("rel16", ["measure1", "measure6"], "q13"),
                                  ("rel18", ["measure2", "measure7"], "q15")):
            if "documentary_correspondence" in index[key]:
                continue
            context = "rel15"
            assertion = dict(scope="source_local_tablet_envelope",
                             item_pairs=[dict(left_item_id="item1", right_item_id="item6")],
                             context_relation_refs=[context])
            anchors = [ev for k in members + [context] for ev in index[k]["evidence"]]
            index[key].clear()
            index[key].update(id=key, type="repeated_representation", members=members,
                              evidence=anchors, documentary_correspondence=assertion)
            index[qid]["targets"] = [dict(record_id=key, field=path)
                                      for path in ("/members", "/documentary_correspondence")]
            index[index[qid]["reasoning_ref"]]["premise_refs"] = members + [context]

    def setUp(self):
        self.record = deepcopy(self.fixture)
        self.index = local_index(self.record)

    def errors(self):
        return validate_accounting(self.record, self.evidence)

    def test_count_and_rate_use_independent_population_mappings(self):
        self.assertEqual(self.errors(), [])
        del self.index["rel18"]["documentary_correspondence"]
        self.assertIn("repeated_compatibility rel18: values", self.errors())
        self.assertNotIn("documentary_correspondence rel16", self.errors())

    def test_schema_valid_but_unsupported_changes(self):
        for mutate in (
            lambda i: i["rel18"]["members"].reverse(),
            lambda i: i["e5"].update(part_id="part1"),
            lambda i: i["rel18"]["evidence"].remove("ev56"),
            lambda i: i["rel18"]["evidence"].remove("ev55"),
            lambda i: i["reason19"]["premise_refs"].remove("rel15"),
            lambda i: i["reason19"]["premise_refs"].remove("measure7"),
            lambda i: i["q15"]["impact"].remove("meaning"),
            lambda i: i["q15"]["targets"].pop(),
            lambda i: i["q15"]["targets"].pop(0),
            lambda i: i["q12"].update(support="ambiguous"),
            lambda i: i["link22"].update(role="recipient"),
            lambda i: [i[k].update(role="associated_person") for k in ("link1", "link22")],
            lambda i: i["rel15"].update(members=["m2", "m8"]),
            lambda i: i["measure7"].update(adopted=None),
            lambda i: i["measure7"]["adopted"]["numerator"].update(components={"barig": "2"}),
            lambda i: i["measure7"]["adopted"]["numerator"].pop("native_standard"),
            lambda i: i["measure7"]["adopted"].update(population_ref="item8"),
            lambda i: i["item6"].update(type_id="unclassified"),
            lambda i: i["item6"].update(attributes={"status": dict(value="atf:x", evidence=["ev51"])}),
            lambda i: i["rel18"]["documentary_correspondence"]["item_pairs"].append(
                dict(left_item_id="item2", right_item_id="item7")),
        ):
            with self.subTest(line=mutate.__code__.co_firstlineno):
                self.record = deepcopy(self.fixture)
                mutate(local_index(self.record))
                self.assertIn("documentary_correspondence rel18", self.errors())

    def test_dependent_uncertainty_cannot_be_overridden(self):
        q = self.index["q15"]
        for key, field in (("rel18", "/documentary_correspondence/item_pairs"),
                           ("rel15", "/members"), ("term7", "/number"),
                           ("item6", "/type_id"), ("link22", "/role"),
                           ("e5", "/part_id"), ("e5", "/measurements"),
                           ("e5", "/participants"), ("e5", "/items")):
            with self.subTest(key=key, field=field):
                extra = dict(q, id="conflict", support="unresolved",
                             targets=[dict(record_id=key, field=field)])
                self.record["qualifications"].append(extra)
                self.assertIn("documentary_correspondence rel18", self.errors())
                self.record["qualifications"].pop()
        self.record["qualifications"].append(
            dict(q, id="date", support="ambiguous", targets=[dict(record_id="e5", field="/dates")]))
        self.index["q1"]["support"] = "unresolved"  # unrelated granary
        self.assertEqual(self.errors(), [])

    def test_two_entry_ids_cannot_turn_one_witness_into_two(self):
        self.index["measure6"]["evidence"] = ["ev18"]
        self.index["term6"]["evidence"] = ["ev17"]
        self.index["rel16"]["evidence"].remove("ev51")
        self.assertIn("documentary_correspondence rel16", self.errors())

    def test_same_item_still_needs_a_resolved_type(self):
        self.index["measure7"]["subject_ref"] = "item2"
        self.assertEqual(self.errors(), [])
        self.index["item2"]["type_id"] = None
        self.assertIn("documentary_correspondence rel18", self.errors())

    def test_network_preserves_each_map_and_its_own_assessment(self):
        network = Network(self.record, dict(source_id="P122885", version_hash="fixture"))
        edges = {e["assertion"]["local_id"]: e for e in network.edges()
                 if e["type"] == "repeated_representation"}
        for key, qid in (("rel16", "q13"), ("rel18", "q15")):
            edge = edges[key]
            self.assertFalse(edge["additive"])
            self.assertIn(self.index[qid], edge["qualifications"])
            self.assertEqual(edge["documentary_correspondence"],
                             self.index[key]["documentary_correspondence"])
            self.assertEqual([p["local_id"] for p in edge["endpoints"]],
                             self.index[key]["members"])
