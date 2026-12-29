"""Old and prospective personnel positions have one shared restriction."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from girsu import Graph
from maintenance import amendments, defaults, future_actions, personnel_positions, selection, validator
from maintenance.storage import canonical, digest, encode


class PersonnelPositions(TestCase):
    @classmethod
    def setUpClass(cls):
        g = Graph()
        cls.sid = "P133753"
        cls.version, cls.plan = personnel_positions.decisions()[cls.sid]
        earlier, _ = future_actions.decisions()[cls.sid]
        record = g.resolve_record_pointer(earlier, source_id=cls.sid, include_history=True)["value"]
        cls.original = g._source_original(record)
        cls.raw, edits = amendments.successor(encode(record), cls.original)
        assert edits.keys() == {"future_actions"}
        cls.old = canonical(cls.raw)
        assert digest(cls.raw) == cls.version

    def test_only_the_nine_written_positions(self):
        actions = {(self.sid, self.version): {
            "personnel_positions": (personnel_positions.repair, self.plan)}}
        with patch.object(amendments, "plans", return_value=actions):
            raw, edits = amendments.successor(self.raw, self.original)
            self.assertIsNone(amendments.successor(raw, self.original))
        record = canonical(raw)
        self.assertEqual(validator.validate(record, self.original, predecessor=self.raw), [])
        env = selection.envelope(raw, number=1)
        selection.check_publication(env, self.original)
        result = defaults.materialize(env, self.original)
        before = defaults.materialize(selection.envelope(self.raw, number=1), self.original)
        self.assertEqual(result["diagnostics"], before["diagnostics"])
        edit, = edits["personnel_positions"]
        for prior, after in ((self.old, record), (before["record"], result["record"])):
            self.assertEqual(after["entries"], prior["entries"])
            self.assertEqual(after["relations"], prior["relations"])
            self.assertEqual(after["qualifications"][:-1], prior["qualifications"])
            self.assertEqual(after["reasoning"][:-1], prior["reasoning"])
            self.assertEqual(after["document"]["important_uncertainty"],
                             prior["document"]["important_uncertainty"])
            added = after["qualifications"][-1]
            self.assertEqual(added["id"], edit["id"])
            self.assertEqual(added["support"], "well_supported")
            self.assertEqual(added["impact"], ["permitted_use"])
            self.assertEqual(added["targets"], [
                dict(record_id=f"measure{i}", field="/adopted/components") for i in range(10, 19)])
            x = validator.local_index(after)
            reason = x[added["reasoning_ref"]]
            self.assertEqual(reason["premise_refs"], ["q15"])
            self.assertEqual([x[k]["spans"][0]["line"] for k in reason["evidence_refs"]],
                             [9, 10, 11, 13, 14, 15, 25, 26, 27])
            self.reject(after)

    def reject(self, r, plan=None, original=None):
        old = deepcopy(r)
        with self.assertRaises(ValueError):
            personnel_positions.repair(r, self.plan if plan is None else plan, original or self.original)
        self.assertEqual(old, r)

    def test_different_amount_action_or_scope(self):
        for key, field, value in (("action1", "state", "stated"),
                                  ("measure15", "adopted", None),
                                  ("measure17", "function", "rate"),
                                  ("q15", "support", "ambiguous"),
                                  ("rel11", "members", ["measure22", "measure10"]),
                                  ("rel12", "scope_refs", [])):
            with self.subTest(key=key):
                record = deepcopy(self.old)
                validator.local_index(record)[key][field] = value
                self.reject(record)

    def test_wrong_text_or_partial_panel(self):
        self.reject(self.old, original=self.original.replace(b"libir-am3", b"gibil-am3"))
        self.reject(self.old, plan=[])
        step = deepcopy(self.plan[0])
        step["amounts"].remove("measure15")
        self.reject(self.old, plan=[step])
