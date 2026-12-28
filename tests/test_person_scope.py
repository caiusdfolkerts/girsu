from copy import deepcopy
from unittest import TestCase

from maintenance import person_scope, roster_links
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class PersonalScopeTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. nu-banda3 a-tu\n2. a-tu szu ba-ti\n"
        editor = self.editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=5)])]
        self.refs = [editor.anchor(3, 0, 2), editor.anchor(4, 0, 3)]
        self.first = editor.mention("person", [editor.anchor(3, 1, 2)], "tablet", "a-tu")
        self.last = editor.mention("person", [editor.anchor(4, 0, 1)], "tablet", "a-tu")
        r["entries"].append(dict(id="entry", part_id="tablet", kind="detail", evidence=self.refs,
                                 participants=[editor.link(self.first, "supervisor", self.refs[:1]),
                                               editor.link(self.last, "recipient", self.refs[1:])]))

    def scope(self, narrow=False):
        targets = [dict(record_id=self.first, field="/kind")]
        if narrow:
            targets.append(dict(record_id="entry", field="/participants"))
        self.note = "The name alone cannot identify the receiver with the supervisor."
        q = self.editor.qualify(targets, "ambiguous", ["meaning", "permitted_use"],
                                self.note, self.refs)
        step = dict(claim=q, people=[self.first], mode="narrow" if narrow else "use",
                    basis="" if narrow else "The nu-banda3 clause locally names A-tu.")
        step["pin"] = person_scope._pin(self.record, local_index(self.record), step)
        return [step]

    def group(self, hold=True):
        self.pair = [self.first, self.last]
        self.record["relations"] = [dict(id="same", type="local_coreference",
                                         members=self.pair, evidence=self.refs)]
        step = dict(id="same", assess=["same"], lines=[3, 4], hold=hold,
                    text="The two designations belong to one review of these clauses.")
        step["pin"] = roster_links._pin(self.record, local_index(self.record), self.editor.lines, step)
        return [step]

    def test_limit_restricts_use_only_and_keeps_reason(self):
        plan = self.scope()
        before = deepcopy(self.record)
        person_scope.repair(self.record, plan, self.raw)
        before["qualifications"][0].update(support="well_supported", impact=["permitted_use"])
        before["reasoning"][0]["text"] = plan[0]["basis"] + " " + self.note
        before["document"]["important_uncertainty"] = []
        self.assertEqual(self.record, before)
        with self.assertRaises(ValueError):
            person_scope.repair(self.record, plan, self.raw)

    def test_retain_mixed_scope_hold(self):
        plan = self.scope(narrow=True)
        before = deepcopy(self.record)
        person_scope.repair(self.record, plan, self.raw)
        before["qualifications"][0]["targets"].pop(0)
        self.assertEqual(self.record, before)

    def test_no_detached_or_competing_claim(self):
        plan = self.scope()
        before = deepcopy(self.record)
        for obj, change in (
                ("mentions", dict(kind=None)),
                ("mentions", dict(literal="[a-tu]")),
                ("reasoning", dict(evidence_refs=self.refs[1:])),
                ("reasoning", dict(text="A different interpretation.")),
                ("qualifications", dict(alternatives=dict(exhaustive=False, options=[])))):
            r = deepcopy(before)
            r[obj][0].update(change)
            with self.assertRaises(ValueError):
                person_scope.repair(r, plan, self.raw)

    def test_plan_and_witness_are_bound(self):
        step, = self.scope()
        for plan, raw in (([step, step], self.raw), ([step], self.raw + b"\n"),
                          ([dict(step, basis="A different claim.")], self.raw),
                          ([dict(step, mode="narrow", basis="")], self.raw)):
            with self.assertRaises(ValueError):
                person_scope.repair(self.record, plan, raw)

    def test_link_hold_preserves_roles_and_exact_candidate(self):
        plan = self.group()
        prior = deepcopy(self.record)
        roster_links.repair(self.record, plan, self.raw)
        self.assertIsNone(self.record["relations"][0]["members"])
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["mentions"], prior["mentions"])
        q, = self.record["qualifications"]
        self.assertEqual(q["support"], "ambiguous")
        self.assertFalse(q["alternatives"]["exhaustive"])
        self.assertEqual(q["alternatives"]["options"][0]["assignments"], [
            dict(target=dict(record_id="same", field="/members"), value=self.pair)])
        with self.assertRaises(ValueError):
            roster_links.repair(self.record, plan, self.raw)

    def test_reviewed_link_survives(self):
        plan = self.group(hold=False)
        prior = deepcopy(self.record)
        roster_links.repair(self.record, plan, self.raw)
        self.assertEqual(prior["relations"], self.record["relations"])
        q, = self.record["qualifications"]
        self.assertEqual(q["support"], "well_supported")
        self.assertEqual(q["targets"], [dict(record_id="same", field="/members")])

    def test_no_hold_on_another_path_or_dependency(self):
        step, = self.group()
        r = deepcopy(self.record)
        r["entries"][0]["context_relation_refs"] = ["same"]
        with self.assertRaises(ValueError):
            roster_links.repair(r, [step], self.raw)
        r = deepcopy(self.record)
        r["relations"].append(dict(r["relations"][0], id="other"))
        with self.assertRaises(ValueError):
            roster_links.repair(r, [step], self.raw)

    def test_no_substitution_or_silent_flip(self):
        step, = self.group()
        for change in (dict(hold=False), dict(lines=[3]), dict(text="Names match.")):
            with self.assertRaises(ValueError):
                roster_links.repair(self.record, [dict(step, **change)], self.raw)
        self.record["entries"][0]["participants"][0]["role"] = "beneficiary"
        with self.assertRaises(ValueError):
            roster_links.repair(self.record, [step], self.raw)
