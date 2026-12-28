from copy import deepcopy
from unittest import TestCase

from maintenance import held_targets
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class HeldTargetsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. iti [...]\n2. mu a-[ba]\n3. [x] tab? gurusz#\n"
        self.editor = e = RecordBuilder("P999998", self.raw, document_type="account")
        self.r = r = e.record
        self.ev = [e.anchor(3, 0, 2), e.anchor(4, 0, 2)]
        r["document"]["dates"].append(dict(id="date1", kind="calendar", month_name=None,
                                           year_formula="mu a-ba", evidence=self.ev))
        self.month = dict(record_id="date1", field="/month_name")
        self.year = dict(record_id="date1", field="/year_formula")
        self.pos = e.qualify([self.month, self.year], "well_supported", ["evidence_dependence"],
                             "Preserve the supplied calendar reading.", self.ev)
        self.hold = e.qualify([self.month], "unresolved", ["meaning"], "Month lost.", self.ev[:1],
                              null_reason="unreadable")

    def plan(self, **kw):
        step = dict(claim=self.pos, held=self.month, line=3, text="Only the year is supplied.")
        step.update(kw)
        step["pin"] = held_targets._pin(self.r, local_index(self.r), step)[0]
        return [step]

    def test_calendar_keeps_year_and_hold(self):
        plan = self.plan()
        before = deepcopy(self.r)
        held_targets.repair(self.r, plan, self.raw)
        before["qualifications"][0]["targets"] = [self.year]
        before["reasoning"][0]["text"] = plan[0]["text"]
        self.assertEqual(self.r, before)
        with self.assertRaises(ValueError):
            held_targets.repair(self.r, plan, self.raw)

    def test_stale_plan_and_witness(self):
        plan = self.plan()
        for steps, raw in ((plan * 2, self.raw), (plan, self.raw + b"\n"),
                           ([dict(plan[0], text="A different year.")], self.raw)):
            with self.assertRaises(ValueError):
                held_targets.repair(self.r, steps, raw)

    def test_no_loss_of_dependency_or_candidate(self):
        plan = self.plan()
        for field in (self.pos, local_index(self.r)[self.pos]["reasoning_ref"]):
            trial = deepcopy(self.r)
            trial["reasoning"][1]["premise_refs"].append(field)
            with self.assertRaises(ValueError):
                held_targets.repair(trial, plan, self.raw)
        for obj, change in ((self.hold, dict(alternatives=dict(exhaustive=False, options=[]))),
                            (self.pos, dict(reading_marks=[])), ("date1", dict(month_name="a")),
                            ("date1", dict(year_formula=None)), ("date1", dict(year_formula="mu a"))):
            trial = deepcopy(self.r)
            local_index(trial)[obj].update(change)
            with self.assertRaises(ValueError):
                held_targets.repair(trial, plan, self.raw)

    def test_retirement_keeps_private_hold_and_shared_evidence(self):
        target = dict(record_id="m", field="/expression")
        self.r["entries"].append(dict(id="m", expression=None, adopted=None))
        q = self.editor.qualify([target], "well_supported", ["meaning"], "Inherit unit.", self.ev)
        self.editor.qualify([target], "unresolved", ["meaning"], "Lost.", self.ev,
                            null_reason="unreadable")
        rid = local_index(self.r)[q]["reasoning_ref"]
        for shared in (False, True):
            if shared:
                self.r["qualifications"].append(dict(local_index(self.r)[q], id="other",
                                                       targets=[self.year]))
            plan = self.plan(claim=q, held=target, text="")
            trial = deepcopy(self.r)
            held_targets.repair(trial, plan, self.raw)
            self.assertNotIn(q, local_index(trial))
            self.assertEqual(rid in local_index(trial), shared)
            self.assertEqual(trial["document"], self.r["document"])
            self.assertEqual(trial["qualifications"], [a for a in self.r["qualifications"] if a["id"] != q])

    def test_queried_status_cannot_supply_count(self):
        ev = [self.editor.anchor(5, 0, 3)]
        status = dict(value="atf:tab%3F", evidence=[self.editor.anchor(5, 1, 2)])
        self.r["entries"].append(dict(id="entry", items=[dict(id="p", type_id="personnel",
                                   attributes=dict(status=status))], measurements=[
            dict(id="m", subject_ref="p", function="amount", adopted=None,
                 expression=dict(id="expr", terms=[dict(id="term", number=None)]))]))
        target = dict(record_id="m", field="/adopted")
        q = self.editor.qualify([target], "well_supported", ["meaning"], "Retain the count.", ev)
        self.editor.qualify([target], "unresolved", ["meaning"], "Count lost.", ev,
                            null_reason="unreadable")
        plan = self.plan(claim=q, line=5, held=target, text="The qualifier tab? survives.", status="p")
        trial = deepcopy(self.r)
        local_index(trial)["term"]["number"] = "5"
        with self.assertRaises(ValueError):
            held_targets.repair(trial, plan, self.raw)
        held_targets.repair(self.r, plan, self.raw)
        self.assertEqual(local_index(self.r)[q]["targets"],
                         [dict(record_id="p", field="/attributes/status/value")])
        self.assertIsNone(local_index(self.r)["m"]["adopted"])
