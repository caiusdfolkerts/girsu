"""Amount spans and lexical selections have distinct roles in publication."""

import unittest

from maintenance.validator import item_words


def span(line, start, end, **bounds):
    return dict(line=line, token_start=start, token_end=end, **bounds)


class ItemWordsTests(unittest.TestCase):
    def setUp(self):
        self.original = (
            b"1. 2(u) 1(asz) 4(barig) 3(ban2) gur\n"
            b"2. nig2-ka9-ak sze a-sza3 en-nu-lum-ma\n"
            b"3. 2(u) 1(asz) 4(barig) 3(ban2) gur\n"
            b"4. siki 4(disz)-kam igi-5(disz)-gal2-bi\n"
            b"5. 1(disz) sila3\n"
            b"6. 1(disz) sila3 dug\n"
        )
        self.anchors = {
            "whole": [span(1, 0, 5)], "first": [span(1, 0, 2)],
            "second": [span(1, 2, 3)], "third": [span(1, 3, 4)],
            "noun": [span(2, 1, 2)], "clause": [span(2, 0, 4)],
            "other": [span(3, 0, 5)], "grade": [span(4, 0, 3)],
            "number": [span(3, 0, 4)],
            "joined": [span(1, 0, 5), span(2, 1, 2)],
            "slice": [span(1, 2, 3, character_start=0, character_end=1)],
            "bare": [span(5, 0, 2)], "one": [span(5, 0, 1)],
            "size": [span(6, 0, 2)], "vessel": [span(6, 0, 3)],
        }
        self.item = dict(id="item", designation=["whole", "noun"])
        self.measure = dict(id="amount", subject_ref="item", function="amount",
                            expression=dict(terms=[
                                dict(number=n, evidence=[k]) for n, k in
                                (("21", "first"), ("4", "second"), ("3", "third"))
                            ]))
        self.record = dict(
            document=dict(evidence=[dict(id=k, spans=v) for k, v in self.anchors.items()]),
            entries=[dict(items=[self.item], measurements=[self.measure])])

    def errors(self):
        return list(item_words.errors(self.record, self.original))

    def test_complete_amount_spliced_into_item_key(self):
        for selection in (["whole", "noun"], ["whole", "clause"], ["joined"],
                          ["first", "second", "third", "noun"]):
            self.item["designation"] = selection
            self.assertEqual(self.errors(), ["item/designation includes its own amount amount"])

    def test_bare_amount_and_size_with_noun(self):
        self.item["designation"] = ["whole"]
        self.assertTrue(self.errors())
        term = dict(number="1", evidence=["one"])
        self.measure["expression"]["terms"] = [term]
        self.item["designation"] = ["bare"]
        self.assertTrue(self.errors())
        self.item["designation"] = ["vessel"]
        term["evidence"] = ["size"]
        self.assertFalse(self.errors())

    def test_other_occurrence_grade_same_line_and_substring(self):
        for selection in (["other", "noun"], ["grade", "noun"],
                          ["first", "slice", "third", "noun"], ["first", "noun"],
                          ["whole", "number"]):
            self.item["designation"] = selection
            self.assertFalse(self.errors(), selection)

    def test_distinct_subjects_functions_and_incomplete_terms(self):
        self.measure["subject_ref"] = "other_item"
        self.assertFalse(self.errors())
        self.measure["subject_ref"] = "item"
        for function in ("rate", "duration", "relative_work"):
            self.measure["function"] = function
            self.assertFalse(self.errors(), function)
        self.measure["function"] = "amount"
        self.measure["expression"]["terms"][0]["number"] = None
        self.assertFalse(self.errors())
