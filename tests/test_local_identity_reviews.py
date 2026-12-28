from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import identity_targets, local_basis, identity_limits
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class LocalIdentityReviewTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. a-tu sukkal\n2. giri3 a-tu sukkal\n"
        ed = self.editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = ed.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=5)])]
        self.refs = [ed.anchor(3, 0, 2), ed.anchor(4, 0, 3)]
        a = ed.mention("person", [ed.anchor(3, 0, 1)], "tablet", "a-tu")
        b = ed.mention("person", [ed.anchor(4, 1, 2)], "tablet", "a-tu")
        self.pair = [a, b]
        r["relations"] = [dict(id="same", type="local_coreference",
                               members=self.pair, evidence=self.refs)]
        r["entries"].append(dict(id="entry", part_id="tablet", kind="detail",
                                 evidence=self.refs,
                                 participants=[ed.link(a, "beneficiary", self.refs[:1]),
                                               ed.link(b, "intermediary", self.refs[1:])]))
        self.text = "The adjacent giri3 clause repeats A-tu with the same sukkal title."

    def reuse(self):
        key = self.editor.qualify([dict(record_id=self.pair[0], field="/search_form")],
                                  "well_supported", ["meaning"], self.text, self.refs)
        ix = local_index(self.record)
        pin = identity_targets._pin(self.record, ix, key, ["same"])
        return [dict(assessment=key, assess=["same"], pin=pin)]

    def fresh(self):
        step = dict(id="same", assess=["same"], lines=[3, 4], text=self.text)
        step["pin"] = local_basis._pin(self.record, local_index(self.record), self.editor.lines, step)
        return [step]

    def test_existing_joint_reason_needs_only_a_target(self):
        plan = self.reuse()
        old = deepcopy(self.record)
        identity_targets.repair(self.record, plan, self.raw)
        old["qualifications"][0]["targets"].append(dict(record_id="same", field="/members"))
        self.assertEqual(self.record, old)
        with self.assertRaises(ValueError):
            identity_targets.repair(self.record, plan, self.raw)

    def test_existing_reason_must_cover_both_occurrences(self):
        plan = self.reuse()
        self.record["reasoning"][0]["evidence_refs"].pop()
        with self.assertRaises(ValueError):
            identity_targets.repair(self.record, plan, self.raw)

    def test_no_repurposing_an_ambiguous_or_different_reason(self):
        plan = self.reuse()
        self.record["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            identity_targets.repair(self.record, plan, self.raw)
        self.record["qualifications"][0]["support"] = "well_supported"
        self.record["reasoning"][0]["text"] = "The bare name recurs."
        with self.assertRaises(ValueError):
            identity_targets.repair(self.record, plan, self.raw)

    def test_no_new_identity_from_matching_names(self):
        plan = self.fresh()
        self.record["relations"][0]["members"] = None
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, plan, self.raw)

    def test_fresh_assessment_requires_intact_scope_and_argument(self):
        plan = self.fresh()
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, [dict(plan[0], lines=[3])], self.raw)
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, [dict(plan[0], text="Same name.")], self.raw)
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, plan, self.raw + b"\n")
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, plan + plan, self.raw)
        self.assertFalse(self.record["qualifications"])
        local_basis.repair(self.record, plan, self.raw)
        self.assertEqual(self.record["relations"][0]["members"], self.pair)
        self.assertEqual(self.record["reasoning"][0]["evidence_refs"], self.refs)
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, plan, self.raw)

    def test_changed_role_or_held_name_blocks_assessment(self):
        plan = self.fresh()
        participant = self.record["entries"][0]["participants"][1]
        participant["role"] = "recipient"
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, plan, self.raw)
        participant["role"] = "intermediary"
        self.record["mentions"][1]["search_form"] = None
        with self.assertRaises(ValueError):
            local_basis.repair(self.record, plan, self.raw)

    def test_hold_is_case_bound_and_keeps_the_exact_candidate(self):
        r = self.record
        with self.assertRaises(ValueError):
            identity_limits._review(r, local_index(r))
        fixture = ("same", self.pair, ["beneficiary", "intermediary"],
                   [3, 4], "Test of a separately reviewed candidate.")
        with patch.dict(identity_limits._CASES, {"P999998": fixture}):
            step = identity_limits._review(r, local_index(r))[0]
            before = deepcopy(r)
            identity_limits.repair(r, [step], self.raw)
            self.assertIsNone(r["relations"][0]["members"])
            self.assertEqual(r["entries"], before["entries"])
            self.assertEqual(r["mentions"], before["mentions"])
            q, = r["qualifications"]
            self.assertEqual(q["support"], "ambiguous")
            self.assertEqual(r["document"]["important_uncertainty"], [q["id"]])
            self.assertFalse(q["alternatives"]["exhaustive"])
            self.assertEqual(q["alternatives"]["options"][0]["assignments"], [
                dict(target=dict(record_id="same", field="/members"), value=self.pair)])
            with self.assertRaises(ValueError):
                identity_limits.repair(r, [step], self.raw)

    def test_no_hold_with_an_existing_dependency(self):
        self.record["entries"][0]["context_relation_refs"] = ["same"]
        fixture = ("same", self.pair, ["beneficiary", "intermediary"],
                   [3, 4], "Test of a separately reviewed candidate.")
        with patch.dict(identity_limits._CASES, {"P999998": fixture}):
            with self.assertRaises(ValueError):
                identity_limits._review(self.record, local_index(self.record))
