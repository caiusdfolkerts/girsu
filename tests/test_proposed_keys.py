"""A disputed spelling and an independent reference have different scopes."""
from copy import deepcopy
from unittest import TestCase

from maintenance import alternatives, defaults, proposed_keys, selection, validator
from maintenance.author import RecordBuilder
from maintenance.storage import encode


class ReadingTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n@tablet\n1. ki lu2-[a-ta]\n"
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = r = editor.record
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=4)])]
        ev = editor.anchor(3, 0, 2)
        word = editor.anchor(3, 1, 2)
        person = editor.mention("person", [word], "tablet", "lu2-a")
        party = dict(id="party", role="source", ref=person, evidence=[ev])
        r["entries"].append(dict(id="entry", participants=[party], evidence=[ev]))
        self.spelling = dict(record_id=person, field="/search_form")
        self.ref = dict(record_id="party", field="/ref")
        self.role = dict(record_id="party", field="/role")
        impact = ["meaning", "evidence_dependence"]
        key = editor.qualify([self.spelling, self.ref, self.role], "ambiguous", impact,
                             "Name and case ending supplied.", [ev])
        held = dict(id=key, targets=[self.spelling, self.role], hold=True, support="ambiguous",
                    impact=impact, evidence=[word, ev], reason="The name ending and -ta are supplied.")
        keep = dict(id="local", targets=[self.ref], hold=False, support="well_supported",
                    impact=impact, evidence=[ev], reason="One designation follows ki.")
        self.panel = dict(context=[], prior=[key], reviews=[held, keep])

    def plan(self):
        return dict(self.panel, pin=proposed_keys.binding(self.r, self.panel))

    def test_only_the_proposed_fields_are_held(self):
        proposed_keys.repair(self.r, self.plan(), self.raw)
        q, scope = self.r["qualifications"]
        option, = q["alternatives"]["options"]
        self.assertEqual(scope["targets"], [self.ref])
        envelope = selection.envelope(encode(self.r), number=1)
        result = defaults.materialize(envelope, self.raw)
        self.assertEqual(result["coverage"]["selected"], 0)
        for view in (self.r, result["record"]):
            index = validator.local_index(view)
            self.assertIsNone(validator.resolve_target(index, self.spelling))
            self.assertIsNone(index["party"]["role"])
            self.assertEqual(index["party"]["ref"], self.spelling["record_id"])
        reading, _ = alternatives._project(self.r, q, option)
        ix = validator.local_index(reading)
        self.assertEqual(validator.resolve_target(ix, self.spelling), "lu2-a")
        self.assertEqual(ix["party"]["role"], "source")

    def test_change_in_decision_or_competing_claim_blocks_replay(self):
        plan = self.plan()
        plan["reviews"][0]["reason"] = "Changed."
        with self.assertRaises(ValueError):
            proposed_keys.repair(self.r, plan, self.raw)
        conflict = dict(deepcopy(self.r["qualifications"][0]), id="other")
        self.r["qualifications"].append(conflict)
        with self.assertRaises(ValueError):
            proposed_keys.repair(self.r, self.plan(), self.raw)

    def test_cannot_discard_or_withhold_the_reference(self):
        held, supported = self.panel["reviews"]
        self.panel["reviews"].remove(supported)
        before = encode(self.r)
        with self.assertRaises(ValueError):
            proposed_keys.repair(self.r, self.plan(), self.raw)
        held["targets"].append(self.ref)
        with self.assertRaises(ValueError):
            proposed_keys.repair(self.r, self.plan(), self.raw)
        self.assertEqual(before, encode(self.r))
