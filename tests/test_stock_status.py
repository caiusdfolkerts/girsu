from copy import deepcopy
from unittest import TestCase

from maintenance import stock_status
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import _witness, line_tokens, local_index, native_term_id


class StockStatusTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 2(disz) udu 1(disz) sila3\n"
                    b"2. 4(disz) ab2 mu# 2(asz)\n3. 1(disz) gu4 2(disz) su-ga\n")
        editor = RecordBuilder("P999998", self.raw)
        self.r = editor.record
        self.plan = []
        for n, typ, stop in ((2, "sheep", 2), (3, "unclassified", 4), (4, "ox", 4)):
            ref = editor.anchor(n, 1, stop)
            ev, _ = _witness(self.r["document"], self.raw)
            tag = native_term_id([ref], ev)
            key = "i" + str(n)
            attrs = {"status": dict(value=tag, evidence=[ref])}
            item = dict(id=key, type_id=typ, native_term_id=tag, designation=[ref], attributes=attrs)
            self.r["entries"].append(dict(id="e" + str(n), items=[item], kind="detail"))
            if n > 2:
                age = editor.anchor(n, 2, 4 if n == 3 else 3)
                ev, _ = _witness(self.r["document"], self.raw)
                attrs["age_class"] = dict(value=native_term_id([age], ev), evidence=[age])
            claim = None
            if n == 3:
                claim = editor.qualify([dict(record_id=key, field=f)
                                        for f in ("/attributes/status/value", "/type_id")],
                                       "well_supported", ["meaning"], "Marked animal class.", [ref])
            self.plan.append([key, n, 1, ev[ref], claim, None])
        self.pin()

    def pin(self):
        x = local_index(self.r)
        _, lines = _witness(self.r["document"], self.raw)
        for step in self.plan:
            key, n, pos, label, claim, _ = step
            tokens = line_tokens(lines[n - 1])
            q = x[claim] if claim else None
            reason = x[q["reasoning_ref"]] if q else None
            step[-1] = digest(encode(["P999998", step[:-1], tokens, x[key], q, reason]))

    def test_bare_and_aged(self):
        expected = deepcopy(self.r)
        edits = stock_status.repair(self.r, self.plan[:2], self.raw)
        self.assertEqual(len(edits), 2)
        x = local_index(expected)
        del x["i2"]["attributes"]
        del x["i3"]["attributes"]["status"]
        q = expected["qualifications"][0]
        q["targets"][0]["field"] = "/attributes/age_class/value"
        reason = self.r["reasoning"][0]["text"]
        self.assertIn("ab2 mu# 2(asz)", reason)
        x[q["reasoning_ref"]]["text"] = reason
        self.assertEqual(self.r, expected)

    def rejected(self, plan):
        baseline = deepcopy(self.r)
        with self.assertRaises(ValueError):
            stock_status.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, baseline)

    def test_return_is_not_an_age_echo(self):
        self.rejected(self.plan)

    def test_independent_age_required(self):
        del local_index(self.r)["i3"]["attributes"]["age_class"]
        self.pin()
        self.rejected(self.plan[:2])

    def test_nonlocal_age_rejected(self):
        x = local_index(self.r)
        x["i3"]["attributes"]["age_class"] = x["i4"]["attributes"]["age_class"]
        self.pin()
        self.rejected(self.plan[:2])

    def test_protect_qualified_reading(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.rejected(self.plan[:2])

    def test_reject_duplicate_and_stale_review(self):
        self.rejected([self.plan[0]] * 2)
        self.r["reasoning"][0]["text"] = "Changed assessment."
        self.rejected(self.plan[:2])
