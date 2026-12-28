from copy import deepcopy
from unittest import TestCase

from maintenance import place_phrases
from maintenance.author import RecordBuilder


class PlacePhraseTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = witness\n1. uri5{ki}-ma-sze3\n2. i7 kun-ta\n"
        editor = RecordBuilder("P999998", self.raw)
        ev = editor.anchor(2, 0, 1)
        self.other = editor.anchor(3, 0, 2)
        self.key = editor.mention("place", [ev], "tablet", "uri5{ki}-ma-sze3")
        self.link = editor.link(self.key, "destination", [ev])
        self.record = editor.record
        self.record["entries"].append(dict(id="e", kind="detail", part_id="tablet",
                                           evidence=[ev], places=[self.link]))
        self.step = dict(kind="direction", id=self.key, literal="uri5{ki}-ma-sze3",
                         related=self.link["id"], prior="uri5{ki}-ma-sze3", new="uri5{ki}-ma",
                         context={"2": ["uri5{ki}-ma-sze3"]}, additional=[],
                         basis="Final -sze3 marks the destination.")

    def apply(self):
        return place_phrases.repair(self.record, [self.step], self.raw)

    def test_outer_ending_only(self):
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["mentions"][0],
                         dict(before["mentions"][0], search_form="uri5{ki}-ma"))
        self.assertEqual(self.record["entries"], before["entries"])

    def test_do_not_strip_inner_endings(self):
        self.step["new"] = "uri5{ki}"
        with self.assertRaises(ValueError):
            self.apply()

    def test_changed_role_or_qualification(self):
        self.link["role"] = "origin"
        with self.assertRaises(ValueError):
            self.apply()
        self.link["role"] = "destination"
        self.record["qualifications"].append(dict(id="q", support="unresolved",
            targets=[dict(record_id=self.key, field="/search_form")]))
        with self.assertRaises(ValueError):
            self.apply()

    def test_boundary_requires_both_endings(self):
        self.link["role"] = "reference_location"
        self.step.update(kind="boundary", additional=[self.other])
        self.step["context"]["3"] = ["i7", "kun-sze3"]
        self.raw = self.raw.replace(b"kun-ta", b"kun-sze3")
        with self.assertRaises(ValueError):
            self.apply()
