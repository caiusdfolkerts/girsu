from copy import deepcopy
from unittest import TestCase

from maintenance import operator_context
from maintenance.author import RecordBuilder
from maintenance.validator import local_index, publication


class OperatorContextTests(TestCase):
    def fixture(self, line="1(u) la2 1(disz) udu", *, held=False):
        original = f"&P999998 = Example\n1. {line}\n".encode()
        b = RecordBuilder("P999998", original, "Example", "inventory")
        part = b.add("parts", dict(kind="tablet", parent_id=None,
                                  line_ranges=[dict(start=2, end=3)]))
        first = b.anchor(2, 0, 1)
        second = b.anchor(2, 2, 3)
        clause = b.anchor(2, 0, 4)
        b.quantity_panel(part, "detail", [clause], [
            dict(type_id="sheep", designation=[b.anchor(2, 3, 4)],
                 rule="entity_count", dimension="count", adopt=not held, evidence=[clause],
                 terms=[b.term([first], "count"), b.term([second], "count", "subtract")])])
        b.coverage("complete")
        m = b.record["entries"][0]["measurements"][0]
        if held:
            b.qualify([dict(record_id=m["id"], field="/adopted"),
                       dict(record_id=m["expression"]["terms"][0]["id"], field="/number")],
                      "unresolved", ["meaning"], "The first coefficient is lost.", [clause],
                      null_reason="unreadable")
        return b

    def test_publication_requires_the_sign_on_the_operand(self):
        b = self.fixture("[x] la2 1(disz) udu", held=True)
        step, = operator_context.candidates(b.record, b.original)
        issue = step["term"] + ": retain the written la2 in the subtrahend evidence"
        self.assertIn(issue, list(publication.errors(b.record, b.original)))
        operator_context.repair(b.record, [step], b.original)
        self.assertNotIn(issue, list(publication.errors(b.record, b.original)))

    def test_unknown_left_operand(self):
        b = self.fixture("[x] la2 1(disz) udu", held=True)
        before = deepcopy(b.record)
        step, = operator_context.candidates(b.record, b.original)
        change, = operator_context.repair(b.record, [step], b.original)
        m = local_index(b.record)[step["measurement"]]
        self.assertIsNone(m["adopted"])
        self.assertIsNone(m["expression"]["terms"][0]["number"])
        right = m["expression"]["terms"][1]
        self.assertEqual(right["evidence"], [change["evidence"]] + change["prior"])
        self.assertEqual(b.literal(right["evidence"]).split(), ["la2", "1(disz)"])
        self.assertEqual(b.record["qualifications"], before["qualifications"])
        b.build()

    def test_damaged_operator_requires_prior_damage_assessment(self):
        b = self.fixture("1(u) la2# 1(disz) udu")
        self.assertEqual(list(operator_context.candidates(b.record, b.original)), [])
        m = b.record["entries"][0]["measurements"][0]
        marker = b.anchor(2, 1, 2)
        b.qualify([dict(record_id=m["id"], field="/expression")], "well_supported",
                  ["evidence_dependence"], "The damaged sign remains legible.", [marker],
                  reading_marks=[dict(condition="damaged", evidence_ref=marker)])
        step, = operator_context.candidates(b.record, b.original)
        edit, = operator_context.repair(b.record, [step], b.original)
        self.assertEqual(edit["evidence"], marker)
        b.build()

    def test_uncertain_operator_and_failed_plan(self):
        for line in ("1(u) la2? 1(disz) udu", "1(u) [la2] 1(disz) udu",
                     "1(u) la2-ia3 1(disz) udu"):
            b = self.fixture(line)
            self.assertEqual(list(operator_context.candidates(b.record, b.original)), [])
        b = self.fixture()
        step, = operator_context.candidates(b.record, b.original)
        before = deepcopy(b.record)
        with self.assertRaises(ValueError):
            operator_context.repair(b.record, [step, dict(step, term="wrong")], b.original)
        self.assertEqual(before, b.record)
        term = local_index(b.record)[step["term"]]
        b.qualify([dict(record_id=term["id"], field="/op")], "ambiguous",
                  ["meaning"], "The operation is disputed.", term["evidence"])
        self.assertEqual(list(operator_context.candidates(b.record, b.original)), [])
