from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import caption_support as mod
from maintenance.author import RecordBuilder
from maintenance.storage import digest
from maintenance.validator import local_index


class CaptionSupportTest(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. ki a-ta\n2. [i3-dub he-gal2]\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = r = b.record
        ev = b.anchor(3, 0, 2)
        m = b.mention("institution", [ev], "part1", None)
        self.p = p = b.link(m, "unclassified", [ev], native_label="i3-dub")
        r["entries"].append(dict(id="e1", part_id="part1", kind="detail",
                                 participants=[p], evidence=[ev]))
        q = b.qualify([dict(record_id=m, field="/search_form")], "ambiguous", ["meaning"],
                      "Name supplied.", [ev], null_reason="unresolved")
        other = b"&P999999 = Comparison\n1. i3-dub he-gal2-ta\n"
        version = dict(sha256=digest(other), bytes=len(other), encoding="utf-8")
        self.sources = {("P999999", digest(other)): other}
        self.step = dict(actor=m, role="unclassified", line=3, postings=[["e1", p["id"]]],
                         claims=[q], context=[], text="Association depends on supplied caption.",
                         readings=[[2, ["ki", "a-ta"]], [3, ["[i3-dub", "he-gal2]"]]],
                         peers=[["P999999", version, [[2, ["i3-dub", "he-gal2-ta"]]]]])
        self.pin()

    def pin(self):
        self.step["pin"] = mod._pin(self.r, local_index(self.r), self.step)

    def apply(self, plan=None):
        with patch.object(mod, "_sources", return_value=self.sources):
            return mod.repair(self.r, plan or [self.step], self.raw)

    def reject(self, plan=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.assertEqual(self.r, old)

    def test_only_coarse_adoption(self):
        old = deepcopy(self.r)
        edit, = self.apply()
        for k in ("entries", "relations", "mentions"):
            self.assertEqual(self.r[k], old[k])
        self.assertEqual(self.r["qualifications"][:-1], old["qualifications"])
        self.assertEqual([t["field"] for t in edit["targets"]], ["/kind", "/ref", "/role"])
        self.assertEqual(len(edit["comparisons"]), 1)
        self.reject()

    def test_mismatched_label_or_posting(self):
        self.reject([self.step, self.step])
        self.p["native_label"] = "he-gal2"
        self.pin()
        self.reject()
        self.p["native_label"] = "i3-dub"
        self.r["entries"][0]["participants"].append(dict(self.p, id="p_extra"))
        self.pin()
        self.reject()

    def test_mismatched_witness_or_claim(self):
        self.step["peers"][0][2][0][1][-1] = "he-gal2"
        self.pin()
        self.reject()
        self.step["peers"][0][2][0][1][-1] = "he-gal2-ta"
        self.r["qualifications"][0]["support"] = "well_supported"
        self.pin()
        self.reject()
