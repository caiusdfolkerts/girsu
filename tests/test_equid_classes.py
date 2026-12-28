from copy import deepcopy
from unittest import TestCase

from maintenance import equid_classes
from maintenance.author import RecordBuilder


class EquidClassTests(TestCase):
    def setUp(self):
        self.original = (b"&P999998 = Example\n"
                         b"1. 1(disz) dur3\n"
                         b"2. szunigin 1(disz) dur3\n")
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        for line, kind, value in [(2, "detail", "donkey"), (3, "subtotal", "unclassified")]:
            start = line - 2
            word = b.anchor(line, start + 1, start + 2)
            number = b.anchor(line, start, start + 1)
            item = dict(id=f"item{line}", designation=[word], native_term_id="atf:dur3", type_id=value)
            amount = dict(id=f"measure{line}", function="amount", subject_ref=item["id"],
                          adopted=dict(dimension="count", components={"count": "1"}),
                          expression=dict(id=f"expr{line}", rule="entity_count",
                                          terms=[dict(id=f"term{line}", evidence=[number], number="1")]))
            self.record["entries"].append(dict(id=f"entry{line}", part_id="part1", kind=kind,
                                               items=[item], measurements=[amount]))
        b.qualify([dict(record_id="item2", field="/type_id")],
                  "well_supported", ["meaning"], "The local dur3 is a donkey class.",
                  self.record["entries"][0]["items"][0]["designation"])
        self.step = dict(entry="entry3", item="item3", line=3, parallel="item2",
                         control="entry2", control_line=2, term="atf:dur3",
                         basis=self.record["qualifications"][0]["id"],
                         reason="The explicit subtotal repeats the written class.")

    def test_only_type_changes(self):
        expected = deepcopy(self.record)
        expected["entries"][1]["items"][0]["type_id"] = "donkey"
        edit, = equid_classes.repair(self.record, [self.step], self.original)
        self.assertEqual(edit["id"], "item3")
        self.assertEqual(self.record, expected)

    def test_invalid_claims_and_cues_fail_atomically(self):
        before = deepcopy(self.record)
        for change in (dict(line=2), dict(term="atf:ansze"), dict(control="entry3"),
                       dict(basis="q_unknown"), dict(reason=""), dict(control_line=3)):
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                equid_classes.repair(self.record, [self.step, {**self.step, **change, "item": "item4"}],
                                    self.original)
            self.assertEqual(self.record, before)
            with self.assertRaises((ValueError, KeyError)):
                equid_classes.repair(self.record, [{**self.step, **change}], self.original)
            self.assertEqual(self.record, before)

    def test_preexisting_type_assessment_is_protected(self):
        self.record["qualifications"][0]["targets"].append(dict(record_id="item3", field="/type_id"))
        with self.assertRaises(ValueError):
            equid_classes.repair(self.record, [self.step], self.original)
