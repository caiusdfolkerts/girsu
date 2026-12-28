"""Marked account functions and surrounding, unmarked postings."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import recaps
from maintenance.storage import digest, encode


class RecapTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. szunigin 4(disz) geme2 1(barig)-ta\n"
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        ev = dict(id="ev", spans=[dict(line=2, token_start=1, token_end=2)])
        term = dict(id="t", number="4", evidence=["ev"])
        self.amount = dict(id="a", function="amount", evidence=["ev"], adopted=None,
                           expression=dict(terms=[term]))
        self.entry = dict(id="e", kind="detail", measurements=[self.amount])
        doc = dict(source_id="P123456", source_version=source, evidence=[ev])
        self.record = dict(document=doc, entries=[self.entry])
        self.raw = encode(self.record)
        self.plan = {"P123456": (digest(self.raw), {"e": (2, "subtotal", "Class recap.")})}

    def test_limit_to_the_leading_amount(self):
        self.assertIn("szunigin", next(recaps.errors(self.record, self.text)))
        self.amount["function"] = "rate"
        self.assertFalse(list(recaps.errors(self.record, self.text)))
        self.amount["function"] = "amount"
        for marker in (b"[szunigin]", b"szunigin#", b"u4 szunigin"):
            text = self.text.replace(b"szunigin", marker)
            self.assertFalse(list(recaps.errors(self.record, text)))
        self.record["document"]["evidence"][0]["spans"][0].update(token_start=3, token_end=4)
        self.assertFalse(list(recaps.errors(self.record, self.text)))

    def test_summary_variants_and_worker_days(self):
        for marker in (b"szunigin", b"szunigin2", b"szu-nigin", b"szu-nigin2"):
            text = self.text.replace(b"szunigin", marker)
            for function in ("relative_work", "amount"):
                self.amount["function"] = function
                self.assertIn("detail", next(recaps.errors(self.record, text)))
            self.entry["kind"] = "subtotal"
            self.assertFalse(list(recaps.errors(self.record, text)))
            self.entry["kind"] = "detail"

    def test_no_invented_operands_or_results(self):
        original = deepcopy(self.record)
        with patch.object(recaps, "decisions", return_value=self.plan):
            self.assertFalse(recaps.repair(self.record, b"other", self.text))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                recaps.repair(self.record, self.raw, self.text + b"\n")
            changes = recaps.repair(self.record, self.raw, self.text)
            self.assertEqual(changes[0]["path"], "/entries/0/kind")
            original["entries"][0]["kind"] = "subtotal"
            self.assertEqual(self.record, original)
            self.assertFalse(list(recaps.errors(self.record, self.text)))
            self.assertFalse(recaps.repair(self.record, encode(self.record), self.text))

    def test_wrong_entry_binding(self):
        with patch.object(recaps, "decisions", return_value=self.plan):
            self.entry["id"] = "other"
            with self.assertRaisesRegex(ValueError, "missing summary"):
                recaps.repair(self.record, self.raw, self.text)

    def test_scoped_recap_requires_its_own_amount_and_exact_marker(self):
        plan = [["e", 2, "szunigin", "a", "subtotal", "This class precedes the final total."]]
        for field, value in (("adopted", None), ("function", "rate"), ("id", "other")):
            self.amount.update(adopted={"components": {"count": "4"}}, function="amount", id="a")
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "quantified summary"):
                self.amount[field] = value
                recaps.reclassify(self.record, plan, self.text)
        self.amount["id"] = "a"
        with self.assertRaisesRegex(ValueError, "recap reading"):
            recaps.reclassify(self.record, [["e", 2, "szunigin2", *plan[0][3:]]], self.text)
        before = deepcopy(self.record)
        before["entries"][0]["kind"] = "subtotal"
        recaps.reclassify(self.record, plan, self.text)
        self.assertEqual(self.record, before)
