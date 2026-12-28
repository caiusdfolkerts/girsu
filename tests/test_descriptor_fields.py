from copy import deepcopy
from unittest import TestCase

from maintenance import descriptor_fields
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class DescriptorFieldsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. 2(disz) gu4 amar ga\n2. amar ga\n"
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        head = editor.anchor(3, 1, 4)
        self.r = editor.record
        self.item = dict(id="item1", type_id="ox", native_term_id="atf:gu4%20amar%20ga", designation=[head])
        self.item["attributes"] = dict(age_class=dict(value=self.item["native_term_id"], evidence=[head]))
        self.r["entries"].append(dict(id="entry1", kind="detail", items=[self.item]))
        self.row = ["item1", "age_class", "gu4 amar ga", [[3, 2, 4]], "amar ga"]

    def reject(self, plan):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            descriptor_fields.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, before)

    def test_age_within_designation(self):
        before = deepcopy(self.item)
        edit, = descriptor_fields.repair(self.r, [self.row], self.raw)
        evidence = edit["evidence"]
        self.assertEqual(local_index(self.r)[evidence]["spans"],
                         [dict(line=3, token_start=2, token_end=4)])
        self.assertEqual(edit["previous"], before["native_term_id"])
        before["attributes"]["age_class"] = dict(value="atf:amar%20ga", evidence=[evidence])
        self.assertEqual(self.item, before)

    def test_strict_character_bounds_and_word_order(self):
        plan = [[*self.row[:3], [[3, 1, 2, 0, 2], [3, 3, 4]], "gu\nga"]]
        edit, = descriptor_fields.repair(self.r, plan, self.raw)
        self.assertEqual(edit["value"], "atf:gu%20ga")

    def test_matching_words_outside_prior_evidence(self):
        self.reject([[*self.row[:3], [[4, 0, 2]], "amar ga"]])

    def test_unchanged_or_impossible_extent(self):
        for span in ([3, 1, 4], [3, 2, 4, 0, 1], [3, 2, 4, 1], [True, 1, 4]):
            self.reject([[*self.row[:3], [span], "gu4 amar ga"]])

    def test_stale_selection_and_duplicate_assignment(self):
        self.reject([self.row, self.row])
        self.reject([[*self.row[:-1], "amar"]])
        self.reject([[*self.row[:2], "gu4", *self.row[3:]]])

    def test_unsettled_reading(self):
        for field in ("/attributes", "/attributes/age_class", "/attributes/age_class/value"):
            target = dict(record_id="item1", field=field)
            self.r["qualifications"] = [dict(id="q1", targets=[target], support="unresolved")]
            self.reject([self.row])
