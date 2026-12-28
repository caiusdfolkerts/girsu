import unittest
from copy import deepcopy

from maintenance import register_heads
from maintenance.author import RecordBuilder


class RegisterHeadTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = witness\n1. nar e2-balag-me\n2. tug2 ur-mes HAR-szu\n"
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"].append(dict(id="p", kind="tablet", line_ranges=[dict(start=1, end=4)]))
        for key, n, start, end in (("house", 2, 1, 2), ("name", 3, 1, 2), ("row", 3, 0, 3)):
            d["evidence"].append(dict(id=key, spans=[dict(line=n, token_start=start, token_end=end)]))
        self.record["mentions"] = [
            dict(id="m1", kind="institution", literal="e2-balag-me", search_form="e2-balag-me",
                 part_id="p", evidence=["house"]),
            dict(id="m2", kind="person", literal="ur-mes", search_form="ur-mes",
                 part_id="p", evidence=["name"])]
        self.record["entries"] = [dict(id="e", kind="detail", part_id="p", evidence=["row"],
                                      participants=[dict(id="l", role="beneficiary", ref="m2", evidence=["row"])])]
        self.plan = [dict(mode="institution", key="m1", line=2, words=["nar", "e2-balag-me"],
                          old="e2-balag-me", new="e2-balag", basis="The closing plural belongs to nar."),
                     dict(mode="label", key="m2", line=3, words=["tug2", "ur-mes", "HAR-szu"],
                          span=[2, 3], host="e", host_refs=["row"], label="HAR-szu",
                          basis="The native designation accompanies the name.")]

    def apply(self):
        return register_heads.repair(self.record, self.plan, self.raw)

    def test_native_labels_and_lexical_boundary(self):
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["mentions"][0]["search_form"], "e2-balag")
        self.assertEqual(self.record["mentions"][0]["literal"], "e2-balag-me")
        self.assertEqual(self.record["entries"], before["entries"])
        rel, = self.record["relations"]
        self.assertEqual((rel["subject_id"], rel["native_label"], rel["scope_refs"]),
                         ("m2", "HAR-szu", ["e"]))

    def test_reject_foreign_occurrence_or_changed_clause(self):
        self.record["mentions"][0]["kind"] = "place"
        with self.assertRaises(ValueError):
            self.apply()
        self.record["mentions"][0]["kind"] = "institution"
        self.plan[0]["words"] = ["nar", "e2-gal-me"]
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_wrong_bearer(self):
        self.plan = self.plan[1:]
        self.record["entries"][0]["participants"][0]["ref"] = "m1"
        with self.assertRaises(ValueError):
            self.apply()
