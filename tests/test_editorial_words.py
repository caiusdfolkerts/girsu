from copy import deepcopy
from unittest import TestCase

from maintenance import editorial_words as ew
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class EditorialWordTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. usz2 1(ban2) ur-ab-ba\n2. iti mu-szu-du7-ta\n"
                    b"3. sze-bi 2(ban2)\n# calculation: 2 months\n$ illegible\n"
                    b"$ (Bor. 1(disz) sila3 i3)\n")
        editor = RecordBuilder("P999998", self.raw)
        refs = [editor.anchor(n, 0, end) for n, end in ((2, 3), (3, 2), (4, 2), (5, 4))]
        note = refs[-1]
        item = editor.item("service", [note])
        measure = dict(id="m1", function="duration", subject_ref=item["id"], evidence=[note],
                       adopted=None, expression=dict(terms=[
                           dict(id="t1", number=None, unit="month", evidence=[note])]))
        entry = editor.add("entries", dict(evidence=refs, items=[item], measurements=[measure]))
        targets = [dict(record_id="m1", field="/adopted"), dict(record_id="t1", field="/number")]
        option = dict(id="opt1", assignments=[dict(target=targets[1], value="2")])
        claim = editor.qualify(targets, "ambiguous", ["meaning"], "Editorial month count.", [note],
                               null_reason="not_written", alternatives=dict(exhaustive=False, options=[option]))
        self.plan = [dict(item=item["id"], entry=entry, anchors=[note], evidence=refs,
                          result="unclassified", claim=claim, reason="Allowance period only.")]
        loss = editor.anchor(6, 0, 2)
        item = editor.item(None, [loss])
        entry = editor.add("entries", dict(evidence=[loss], items=[item]))
        editor.qualify([dict(record_id=item["id"], field="/type_id")], "unresolved", ["meaning"],
                       "Lost passage.", [loss], null_reason="unreadable")
        self.plan.append(dict(item=item["id"], entry=entry, anchors=[loss], evidence=[loss], result=None))
        oil = editor.anchor(7, 4, 5)
        item = editor.item("oil", [oil])
        entry = editor.add("entries", dict(evidence=[editor.anchor(7, 0, 5)], items=[item],
                                           measurements=[dict(id="m2", subject_ref=item["id"], adopted=None)]))
        self.plan.append(dict(item=item["id"], entry=entry, anchors=[oil], evidence=[oil], result="oil"))
        self.record = editor.record
        self.bind()

    def bind(self):
        for step in self.plan:
            step["pin"] = ew.binding(self.record, local_index(self.record), step)

    def reject(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            ew.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, before)

    def test_evidence_and_candidates_preserved(self):
        before = deepcopy(self.record)
        changes = ew.repair(self.record, self.plan, self.raw)
        ix = local_index(self.record)
        self.assertEqual(local_index(before)["m1"], ix["m1"])
        self.assertEqual(local_index(before)["q1"], ix["q1"])
        self.assertEqual(local_index(before)["q2"], ix["q2"])
        self.assertIsNone(ix["item1"]["native_term_id"])
        self.assertEqual(ix["item1"]["type_id"], "unclassified")
        self.assertIsNone(ix["item2"]["native_term_id"])
        self.assertIsNone(ix["item2"]["type_id"])
        self.assertEqual(ix["item3"]["native_term_id"], "atf:i3")
        self.assertEqual(ix[changes[0]["assessment"]]["support"], "well_supported")
        self.reject()

    def test_adopted_month_count_rejected(self):
        local_index(self.record)["t1"]["number"] = "2"
        self.bind()
        self.reject()

    def test_missing_workforce_cannot_sustain_service(self):
        self.plan[0]["result"] = "service"
        self.bind()
        self.reject()

    def test_last_posting_drift_rejects_all(self):
        self.record["entries"][-1]["measurements"][0]["adopted"] = {"components": {"sila3": "1"}}
        self.bind()
        self.reject()
