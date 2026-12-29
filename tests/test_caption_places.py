"""Small independent caption examples and protection of neighbouring claims."""
from copy import deepcopy
import unittest

from maintenance import caption_places as mod
from maintenance.author import RecordBuilder


class CaptionPlaceTest(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. sza3 ki-nu-nir{ki} nigin6{ki}\n2. uri5{ki}-ta\n"
        self.b = RecordBuilder("P999998", self.raw)
        self.r = self.b.record
        self.plans = []
        for n, family, phrase in ((2, "district", "sza3 ki-nu-nir{ki} nigin6{ki}"),
                                  (3, "provenance", "uri5{ki}-ta")):
            cue = self.b.anchor(n, 0, len(phrase.split()))
            key = self.b.add("entries", dict(kind="group", evidence=[cue], part_id="part1"), "e")
            rid = self.b.add("relations", dict(subject_id=key, native_label=phrase,
                             type="unclassified", value=dict(code="unclassified", native_term=phrase),
                             evidence=[cue]), "rel")
            self.plans.append(dict(line=n, start=0, family=family, phrase=phrase, relations=[rid],
                                   cue=cue, entries=[key], reason="Retain the caption place."))

    def pinned(self):
        return [dict(step, pin=mod.binding(self.r, step)) for step in self.plans]

    def reject(self, plan=None, raw=None):
        saved = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, plan or self.pinned(), raw or self.raw)
        self.assertEqual(self.r, saved)

    def test_existing_scope_and_different_places(self):
        rid = self.plans[1]["relations"][0]
        self.b.qualify([dict(record_id=rid, field="/scope_refs")], "unresolved", ["meaning"],
                       "Posting scope withheld.", [self.plans[1]["cue"]])
        original = deepcopy(self.r["relations"])
        claim = deepcopy(self.r["qualifications"][0])
        mod.repair(self.r, self.pinned(), self.raw)
        self.assertEqual(self.r["relations"], original)
        self.assertEqual(self.r["qualifications"][0], claim)
        self.assertEqual([m["search_form"] for m in self.r["mentions"]],
                         ["ki-nu-nir{ki}", "nigin6{ki}", "uri5{ki}"])
        self.assertEqual([place_link["role"] for e in self.r["entries"] for place_link in e["places"]],
                         ["reference_location", "reference_location", "origin"])
        self.reject()

    def test_one_shared_occurrence(self):
        self.plans.pop(0)
        step = self.plans[0]
        third = self.b.add("entries", dict(kind="detail", evidence=[step["cue"]], part_id="part1"), "e")
        r = self.r["relations"][1].copy()
        del r["id"]
        step["relations"].append(self.b.add("relations", dict(r, subject_id=third), "rel"))
        step["entries"].append(third)
        mod.repair(self.r, self.pinned(), self.raw)
        self.assertEqual(len(self.r["mentions"]), 1)
        self.assertEqual([e["places"][0]["ref"] for e in self.r["entries"][1:]],
                         [self.r["mentions"][0]["id"]] * 2)
        self.assertNotIn("places", self.r["entries"][0])

    def test_changed_or_contested_host(self):
        plan = self.pinned()
        self.reject(raw=self.raw + b"\n")
        self.reject(plan=plan * 2)
        self.plans[1]["entries"][0] = self.plans[0]["entries"][0]
        self.reject()
        self.plans[1]["entries"][0] = self.r["entries"][1]["id"]
        rid = self.plans[1]["relations"][0]
        self.b.qualify([dict(record_id=rid, field="/subject_id")], "unresolved", ["meaning"],
                       "Bearer unclear.", [self.plans[1]["cue"]])
        self.reject(plan)
        self.reject()

    def test_misalignment_or_existing_place(self):
        self.plans[1]["start"] = 1
        self.reject()
        self.plans[1]["start"] = 0
        self.plans[1]["family"] = "district"
        self.reject()
        self.plans[1]["family"] = "provenance"
        self.b.mention("place", [self.plans[1]["cue"]], "part1", "uri5{ki}")
        self.reject()
