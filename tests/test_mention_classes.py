from copy import deepcopy
from unittest import TestCase

from maintenance import mention_classes as kinds
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class MentionClassesTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. a-tu dumu nu-banda3\n2. giri3 a-tu\n"
        self.ed = e = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = r = e.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=5)])]
        self.refs = [e.anchor(3, 0, 3)]
        self.child = e.mention("person", [e.anchor(3, 0, 1)], "tablet", "a-tu")
        self.parent = e.mention("person", [e.anchor(3, 2, 3)], "tablet", "nu-banda3")
        r["relations"] = [dict(id="fil", type="child_of", subject_id=self.child,
                               object_id=self.parent, evidence=self.refs)]
        self.kind = dict(record_id=self.parent, field="/kind")
        self.key = dict(record_id=self.parent, field="/search_form")
        self.text = "The parent could be designated by a personal name or by office."
        self.q = e.qualify([self.kind, self.key], "ambiguous", ["meaning"], self.text, self.refs)
        self.ix = local_index(r)

    def plan(self, **kw):
        step = dict(id=self.parent, claim=self.q, **kw)
        step["pin"] = kinds._pin(self.r, local_index(self.r), step)
        return [step]

    def test_exact_key_and_parent_survive_both_readings(self):
        old = deepcopy(self.r)
        plan = self.plan(text=self.text, lexical="The text writes nu-banda3 intact.")
        edit, = kinds.repair(self.r, plan, self.raw)
        self.assertEqual(self.r["relations"], old["relations"])
        ix = local_index(self.r)
        self.assertIsNone(ix[self.parent]["kind"])
        self.assertEqual(ix[self.parent]["search_form"], "nu-banda3")
        self.assertEqual(ix[self.q]["targets"], [self.key])
        self.assertEqual(ix[self.q]["support"], "well_supported")
        choice = ix[edit["assessment"]]
        self.assertFalse(choice["alternatives"]["exhaustive"])
        self.assertEqual([o["assignments"] for o in choice["alternatives"]["options"]],
                         [[dict(target=self.kind, value=v)]
                          for v in ("person", "unnamed_role_holder")])
        with self.assertRaises(ValueError):
            kinds.repair(self.r, plan, self.raw)

    def test_held_lexical_reading_stays_held(self):
        self.ix[self.parent]["search_form"] = None
        self.ix[self.q]["null_reason"] = "unresolved"
        kinds.repair(self.r, self.plan(text=self.text), self.raw)
        self.assertIsNone(self.ix[self.parent]["search_form"])
        self.assertEqual(self.ix[self.q]["null_reason"], "unresolved")
        self.assertEqual(self.ix[self.q]["targets"], [self.key])

    def test_held_kind_only_reuses_original_assessment(self):
        self.ix[self.parent]["kind"] = None
        self.ix[self.q].update(targets=[self.kind], null_reason="unresolved")
        kinds.repair(self.r, self.plan(), self.raw)
        self.assertEqual(len(self.r["qualifications"]), 1)
        self.assertIn("alternatives", self.ix[self.q])

    def test_reject_changed_witness_text_or_kinship(self):
        plan = self.plan(text=self.text)
        with self.assertRaises(ValueError):
            kinds.repair(self.r, plan, self.raw + b"\n")
        with self.assertRaises(ValueError):
            kinds.repair(self.r, [dict(plan[0], text="Different basis.")], self.raw)
        self.ix["fil"]["object_id"] = self.child
        with self.assertRaises(ValueError):
            kinds.repair(self.r, plan, self.raw)

    def test_reject_other_assessment_or_unanchored_occurrence(self):
        self.ix[self.ix[self.q]["reasoning_ref"]]["evidence_refs"] = [self.ed.anchor(4, 0, 2)]
        with self.assertRaises(ValueError):
            self.plan(text=self.text)
        self.ix[self.ix[self.q]["reasoning_ref"]]["evidence_refs"] = self.refs
        self.ed.qualify([self.kind], "well_supported", ["meaning"], "Other decision.", self.refs)
        with self.assertRaises(ValueError):
            self.plan(text=self.text)
