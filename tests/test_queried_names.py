from copy import deepcopy
from unittest import TestCase

from maintenance import queried_names as names
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class QueriedNames(TestCase):
    def make(self, move=False):
        raw = b"&P999998 = test\n1. ki da-da dumu ur-szar#?\n"
        b = RecordBuilder("P999998", raw)
        child = b.mention("person", [b.anchor(2, 1, 2)], "tablet", "da-da")
        parent = b.mention("person", [b.anchor(2, 3, 4)], "tablet", "ur-szar")
        rel = b.add("relations", dict(type="child_of", subject_id=child, object_id=parent,
                                      evidence=[b.anchor(2, 2, 4)]), "rel")
        step = dict(mention=parent, line=2, lines=[2], literal="ur-szar#?", spelling="ur-szar",
                    text="The parent name after dumu includes the damaged and queried szar.")
        if move:
            q = b.qualify([dict(record_id=child, field="/search_form")], "well_supported",
                          ["meaning", "evidence_dependence", "permitted_use"],
                          "The parent spelling depends on queried szar.", [b.anchor(2, 0, 4)])
            step["move"] = [child, rel, q]
        step["pin"] = names._pin(b.record, local_index(b.record), step)
        return b.record, [step], raw

    def test_scoped_name(self):
        for move in (True, False):
            record, plan, raw = self.make(move)
            prior = deepcopy(record)
            names.repair(record, plan, raw)
            self.assertEqual(record["mentions"], prior["mentions"])
            self.assertEqual(record["relations"], prior["relations"])
            q, = record["qualifications"]
            m = record["mentions"][1]
            self.assertEqual(q["targets"], [dict(record_id=m["id"], field="/search_form")])
            self.assertEqual(q["support"], "well_supported")
            self.assertEqual(q["reading_marks"], [
                dict(condition=c, evidence_ref=m["evidence"][0]) for c in ("damaged", "queried")])
            if move:
                self.assertEqual(q["id"], prior["qualifications"][0]["id"])
            with self.assertRaises(ValueError):
                names.repair(record, plan, raw)

    def test_reject_changed_context(self):
        for change in ("spelling", "reason", "filiation", "witness", "repeated"):
            with self.subTest(change=change):
                record, plan, raw = self.make(True)
                if change == "spelling":
                    record["mentions"][1]["search_form"] = None
                if change == "reason":
                    record["reasoning"][0]["text"] = "The child spelling needs assessment."
                if change == "filiation":
                    record["relations"][0]["type"] = "unclassified"
                if change == "witness":
                    raw = raw.replace(b"szar#?", b"szar")
                if change == "repeated":
                    plan *= 2
                prior = deepcopy(record)
                with self.assertRaises(ValueError):
                    names.repair(record, plan, raw)
                self.assertEqual(record, prior)

    def test_reject_assessed_key_even_if_repinned(self):
        record, plan, raw = self.make(True)
        step, = plan
        record["qualifications"][0]["targets"][0]["record_id"] = step["mention"]
        step["pin"] = names._pin(record, local_index(record), step)
        with self.assertRaises(ValueError):
            names.repair(record, plan, raw)
