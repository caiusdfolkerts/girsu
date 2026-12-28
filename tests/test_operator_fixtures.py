from copy import deepcopy
from unittest import TestCase

from maintenance import operator_links
from maintenance.author import RecordBuilder
from maintenance.validator import local_index, publication


class OperatorLinksTests(TestCase):
    def fixture(self, line="1(u) la2 1(disz) udu", *, full=True, right=2):
        original = f"&P999998 = Example\n1. {line}\n".encode()
        b = RecordBuilder("P999998", original, "Example", "inventory")
        part = b.add("parts", dict(kind="tablet", parent_id=None,
                                  line_ranges=[dict(start=2, end=3)]))
        first = b.anchor(2, 0, 1)
        second = b.anchor(2, right, right + 1)
        clause = b.anchor(2, 0, right + 2)
        b.quantity_panel(part, "detail", [clause], [
            dict(type_id="sheep", designation=[b.anchor(2, right + 1, right + 2)],
                 rule="entity_count", dimension="count", adopt=True,
                 evidence=[clause] if full else [first, second],
                 terms=[b.term([first], "count"), b.term([second], "count", "subtract")])])
        b.coverage("complete")
        return b

    def test_publication_requires_the_sign_on_the_operand(self):
        b = self.fixture()
        step, = operator_links.candidates(b.record, b.original)
        issue = step["term"] + ": retain the written la2 in the subtrahend evidence"
        self.assertIn(issue, list(publication.errors(b.record, b.original)))
        operator_links.repair(b.record, [step], b.original)
        self.assertNotIn(issue, list(publication.errors(b.record, b.original)))

    def test_exact_operator_and_measurement(self):
        for full in (True, False):
            with self.subTest(full=full):
                b = self.fixture(full=full)
                before = deepcopy(b.record)
                step, = operator_links.candidates(b.record, b.original)
                edit, = operator_links.repair(b.record, [step], b.original)
                self.assertEqual(edit["measurement_added"], not full)
                ix = local_index(b.record)
                self.assertEqual(b.literal(ix[step["term"]]["evidence"]), "la2 1(disz)")
                self.assertEqual(b.literal([edit["prior"][0]]), "1(disz)")
                self.assertEqual(ix[step["measurement"]]["adopted"]["components"], {"count": "9"})
                if not full:
                    self.assertEqual(b.literal([edit["measurement_ref"]]), "la2")
                self.assertEqual(before["qualifications"], b.record["qualifications"])
                self.assertEqual(list(operator_links.candidates(b.record, b.original)), [])
                b.build()

    def test_reject_stale_or_repeated_decisions_atomically(self):
        b = self.fixture()
        step, = operator_links.candidates(b.record, b.original)
        before = deepcopy(b.record)
        for plan in ([step, step], [step, dict(step, term="wrong")],
                     [dict(step, offset=0)], [dict(step, pin="bad")]):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                operator_links.repair(b.record, plan, b.original)
            self.assertEqual(b.record, before)
        with self.assertRaises(ValueError):
            operator_links.repair(b.record, [step], b.original.replace(b"la2", b"la3"))
        self.assertEqual(b.record, before)

    def test_block_uncertainty_and_nonadjacent_marker(self):
        for line, right in (("1(u) la2? 1(disz) udu", 2),
                            ("1(u) la2 [1(disz)] udu", 2),
                            ("1(u) la2-ia3 1(disz) udu", 2),
                            ("1(u) la2 x 1(disz) udu", 3)):
            b = self.fixture(line, right=right)
            self.assertEqual(list(operator_links.candidates(b.record, b.original)), [])
        b = self.fixture()
        term = b.record["entries"][0]["measurements"][0]["expression"]["terms"][1]
        b.qualify([dict(record_id=term["id"], field="/number")], "ambiguous",
                  ["meaning"], "The count is disputed.", term["evidence"])
        self.assertEqual(list(operator_links.candidates(b.record, b.original)), [])
