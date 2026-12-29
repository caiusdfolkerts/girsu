"""The grain classification hold must leave the entire native account usable."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from girsu import Graph
from maintenance import alternatives, amendments, defaults, grain_scope, selection, validator
from maintenance.storage import canonical, digest, encode


class GrainScope(TestCase):
    @classmethod
    def setUpClass(cls):
        graph = Graph()
        cls.sid = "P114581"
        cls.version, cls.plan = grain_scope.decisions()[cls.sid]
        cls.old = graph.resolve_record_pointer(
            cls.version, source_id=cls.sid, include_history=True)["value"]
        cls.raw = encode(cls.old)
        cls.original = graph._source_original(cls.old)
        assert digest(cls.raw) == cls.version

    def successor(self):
        actions = {(self.sid, self.version): {"grain_scope": (grain_scope.repair, self.plan)}}
        with patch.object(amendments, "plans", return_value=actions):
            raw, edits = amendments.successor(self.raw, self.original)
            self.assertIsNone(amendments.successor(raw, self.original))
            self.assertIsNone(amendments.successor(encode(dict(self.old, relations=[])), self.original))
        return raw, edits["grain_scope"]

    def test_six_categories_and_one_outgoing_membership(self):
        raw, edits = self.successor()
        self.assertEqual(len(edits), 6)
        record = canonical(raw)
        self.assertEqual(validator.validate(record, self.original, predecessor=self.raw), [])
        self.assertEqual(alternatives.validate_alternatives(record), [])
        selected = selection.envelope(raw, number=1)
        with self.assertRaisesRegex(ValueError, "term2: cite the written unit"):
            selection.check_publication(selected, self.original)
        final, logged = amendments.successor(raw, self.original)
        self.assertEqual([e["id"] for e in logged["unit_citations"]], ["term2", "term4"])
        selection.check_publication(selection.envelope(final, number=1), self.original)
        self.assertEqual(validator.validate(canonical(final), self.original, predecessor=raw), [])
        result = defaults.materialize(selected, self.original)
        self.assertEqual(result["coverage"]["typed_sets"], 6)
        self.assertEqual(result["coverage"]["selected"], 0)
        self.assertEqual(result["diagnostics"], [])
        self.assertEqual({q["qualification_id"]: q["status"] for q in result["branches"]},
                         {f"q{i}": "held" for i in range(3, 9)})
        self.assertEqual(record["entries"], result["record"]["entries"])
        original = validator.local_index(self.old)
        ix = validator.local_index(record)
        for k in ("item1", "item2", "item3", "q1", "q2", "q10", "q13", "q15",
                  "rel6", "rel8", "membership1", *(f"measure{i}" for i in range(1, 10))):
            self.assertEqual(ix[k], original[k])
        for i in range(4, 10):
            q = ix[f"q{i - 1}"]
            self.assertEqual(q["support"], "ambiguous")
            self.assertEqual(q["null_reason"], "unresolved")
            self.assertIsNone(ix[f"item{i}"]["type_id"])
            self.assertFalse(q["alternatives"]["exhaustive"])
            option, = q["alternatives"]["options"]
            clone, targets = alternatives._project(record, q, option)
            self.assertEqual(targets, {(f"item{i}", "/type_id")})
            candidate = validator.local_index(clone)
            self.assertEqual(candidate[f"item{i}"]["type_id"], "barley")
            self.assertEqual(candidate["membership1"], ix["membership1"])
            self.assertTrue(all(candidate[f"item{j}"]["type_id"] is None for j in range(4, 10) if j != i))
            refs = ix[q["reasoning_ref"]]["evidence_refs"]
            self.assertTrue({"ev2", "ev3", "ev8", *ix[f"measure{i}"]["evidence"]} <= set(refs))

    def test_inverse_canonical_and_default(self):
        raw, edits = self.successor()
        before = defaults.materialize(selection.envelope(self.raw, number=1), self.original)
        after = defaults.materialize(selection.envelope(raw, number=1), self.original)
        for old, new in ((self.old, canonical(raw)), (before["record"], after["record"])):
            restored = deepcopy(new)
            index = validator.local_index(restored)
            for edit in reversed(edits):
                index[edit["id"]]["type_id"] = edit["before"]
                for key in ("prior_claim", "prior_reason"):
                    obj = index[edit[key]["id"]]
                    obj.clear()
                    obj.update(edit[key])
            for key in ("important_uncertainty", "revision", "supersedes"):
                restored["document"][key] = old["document"][key]
            self.assertEqual(encode(restored), encode(old))

    def test_changed_source_scope_and_prior(self):
        def reject(record, plan, raw):
            before = deepcopy(record)
            with self.assertRaises(ValueError):
                grain_scope.repair(record, plan, raw)
            self.assertEqual(before, record)
        reject(self.old, self.plan[:-1], self.original)
        reject(self.old, self.plan, self.original + b"\n")
        changed = deepcopy(self.old)
        grain_scope.repair(changed, self.plan, self.original)
        reject(changed, self.plan, self.original)
        for alter in (lambda ix: ix["membership1"]["member_measurement_ids"].append("measure3"),
                      lambda ix: ix["rel8"]["scope_refs"].remove("entry3"),
                      lambda ix: ix["item6"].update(type_id="unclassified"),
                      lambda ix: ix["q3"].update(support="ambiguous"),
                      lambda ix: ix["measure9"]["adopted"]["components"].update(gur="317")):
            record = deepcopy(self.old)
            alter(validator.local_index(record))
            rows = [{k: v for k, v in step.items() if k != "pin"} for step in self.plan]
            pin = grain_scope.binding(record, rows)
            reject(record, [dict(step, pin=pin) for step in rows], self.original)
