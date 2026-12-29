from copy import deepcopy
from unittest import TestCase

from maintenance import recap_counterparts as pairs
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RecapCounterpartTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n@tablet\n1. 1(disz) dumu 1(ban2)\n"
                    b"2. szunigin 1(disz) dumu 1(ban2)\n3. sze-bi 1(ban2)\n")
        b = self.b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        for n, (key, stop, kind) in enumerate((
                ("detail", 3, "detail"), ("recap", 4, "total"), ("grain", 2, "subtotal")), 3):
            ev = b.anchor(n, 0, stop)
            m = dict(id="m_" + key, function="amount", evidence=[ev], adopted=None)
            self.r["entries"].append(dict(id=key, kind=kind, part_id="tablet", evidence=[ev],
                                          measurements=[m]))
        self.step = dict(host="grain", line=5, caption="sze-bi", positions=[4], scope=["recap"],
                         axis="count", context=[], relation=None, claim=None,
                         reason="The grain follows the child recap. Both amounts stay open.")

    def plan(self, **kw):
        rows = [dict(self.step, **kw)]
        return dict(rows=rows, pin=pairs.binding(self.r, rows))

    def earlier(self):
        rid = self.b.entry_attribute("grain", "sze-bi", [self.b.anchor(5, 0, 1)], "unclassified")
        local_index(self.r)[rid]["scope_refs"] = ["detail"]
        qid = self.b.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
            ["meaning", "permitted_use"], "The grain also refers to the earlier child posting.",
            [self.b.anchor(3, 0, 3)])
        self.step.update(relation=rid, claim=qid)
        return rid, qid

    def test_new_caption_keeps_held_amount(self):
        entries = deepcopy(self.r["entries"])
        plan = self.plan()
        edit, = pairs.repair(self.r, plan, self.raw)
        ix = local_index(self.r)
        self.assertEqual(self.r["entries"], entries)
        self.assertEqual(ix[edit["id"]]["scope_refs"], ["recap"])
        self.assertEqual(ix[edit["assessment"]]["support"], "well_supported")
        self.assertIn("permitted_use", ix[edit["assessment"]]["impact"])
        with self.assertRaises(ValueError):
            pairs.repair(self.r, plan, self.raw)

    def test_earlier_context_and_reason_survive(self):
        rid, qid = self.earlier()
        ix = local_index(self.r)
        reason = ix[ix[qid]["reasoning_ref"]]
        before = deepcopy(reason)
        pairs.repair(self.r, self.plan(), self.raw)
        self.assertEqual(ix[rid]["scope_refs"], ["detail", "recap"])
        self.assertEqual(len(self.r["relations"]), 1)
        self.assertEqual(len(self.r["qualifications"]), 1)
        self.assertEqual(reason["text"], before["text"] + " " + self.step["reason"])
        self.assertEqual(reason["evidence_refs"][0], before["evidence_refs"][0])

    def test_guard_class_and_caption(self):
        for extra in (dict(axis="area"), dict(line=4), dict(positions=[3]),
                      dict(scope=["detail"], positions=[3]), dict(caption="siki-bi"),
                      dict(scope=["recap", "recap"], positions=[4, 4])):
            before = deepcopy(self.r)
            with self.assertRaises(ValueError):
                pairs.repair(self.r, self.plan(**extra), self.raw)
            self.assertEqual(self.r, before)
        plan = self.plan()
        with self.assertRaises(ValueError):
            pairs.repair(self.r, plan, self.raw + b"\n")
        plan["rows"][0]["reason"] = "Other claim."
        with self.assertRaises(ValueError):
            pairs.repair(self.r, plan, self.raw)

    def test_existing_link_or_held_scope(self):
        rid, qid = self.earlier()
        ix = local_index(self.r)
        with self.assertRaises(ValueError):
            pairs.repair(self.r, self.plan(relation=None, claim=None), self.raw)
        ix[qid]["support"] = "unresolved"
        with self.assertRaises(ValueError):
            pairs.repair(self.r, self.plan(), self.raw)
        ix[qid]["support"] = "well_supported"
        ix[rid]["scope_refs"].append("recap")
        with self.assertRaises(ValueError):
            pairs.repair(self.r, self.plan(), self.raw)
