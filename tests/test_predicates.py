"""Predicate evidence must identify the asserted act on its own part."""

from copy import deepcopy
from unittest import TestCase

from maintenance import predicates
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import _witness


class PredicateTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(disz) udu\n2. zi-ga u4 3(disz)-kam\n"
        editor = RecordBuilder("P999998", self.raw)
        self.record = editor.record
        self.record["document"]["parts"].append(
            dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=4)]))
        ref = editor.anchor(2, 0, 2)
        self.action = dict(id="a", type="issue", state="stated", evidence=[ref])
        self.entry = dict(id="e", kind="detail", part_id="p", evidence=[ref], action=self.action)
        self.record["entries"].append(self.entry)
        self.step = dict(line=3, offset=0, cue="zi-ga", words=["zi-ga", "u4", "3(disz)-kam"],
                         targets=[["e", "a", digest(encode(["e", self.action, None]))]])

    def apply(self):
        return predicates.repair(self.record, [self.step], self.raw)

    def test_selects_predicate_without_the_date(self):
        prior = deepcopy(self.action)
        edit, = self.apply()
        literal, _ = _witness(self.record["document"], self.raw)
        self.assertEqual(literal[edit["evidence"]], "zi-ga")
        prior["evidence"].append(edit["evidence"])
        self.assertEqual(self.action, prior)

    def test_no_propagation_to_unrelated_entry(self):
        self.record["entries"].append(dict(id="other", kind="detail", part_id="p"))
        with self.assertRaisesRegex(ValueError, "changed closing issue"):
            self.apply()

    def test_no_reattachment_or_scope_expansion(self):
        self.apply()
        before = deepcopy(self.record)
        with self.assertRaisesRegex(ValueError, "changed scope"):
            self.apply()
        self.assertEqual(self.record, before)

    def test_rejects_changed_role_or_part(self):
        self.action["type"] = "receipt"
        with self.assertRaisesRegex(ValueError, "changed action"):
            self.apply()
        self.record["document"]["parts"][0]["line_ranges"][0]["end"] = 3
        with self.assertRaisesRegex(ValueError, "changed scope"):
            self.apply()
