"""Small witnesses for the extended royal calendar replay."""
from copy import deepcopy
import unittest

from maintenance import royal_years
from maintenance.author import RecordBuilder


class RoyalYearsTest(unittest.TestCase):
    def witness(self, year=None, prior="1(disz) udu", following=""):
        year = year or ["mu {d}amar-{d}suen lugal-e ur-bi2-lum{ki} mu-hul"]
        text = ["&P999999 = Test", "@tablet", "1. " + prior]
        text.extend(f"{i}. {label}" for i, label in enumerate(year, 2))
        if following:
            text.append("9. " + following)
        self.raw = ("\n".join(text) + "\n").encode()
        b = RecordBuilder("P999999", self.raw)
        b.coverage("complete")
        b.add("parts", dict(id="p1", kind="tablet", parent_id=None,
                            line_ranges=[dict(start=2, end=len(text) + 1)]))
        ns = list(range(4, 4 + len(year)))
        refs = [b.anchor(i, 0, len(w.split())) for i, w in zip(ns, year, strict=True)]
        b.add("dates", dict(id="date1", kind="calendar", evidence=refs, year_formula=" ".join(year)))
        b.add("entries", dict(id="e1", kind="detail", part_id="p1", evidence=[b.anchor(3, 0, 1)],
                              dates=[b.link("date1", "document_date", refs)]))
        self.r = b.record
        self.plan = [dict(date="date1", lines=ns, part="p1", formula=" ".join(year), premises=[])]

    def reject(self, plan=None, original=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            royal_years.repair(self.r, plan or self.plan, original or self.raw)
        self.assertEqual(self.r, old)

    def test_title_and_named_place_only(self):
        self.witness()
        old = deepcopy(self.r)
        royal_years.repair(self.r, self.plan, self.raw)
        name, place = self.r["mentions"]
        title, = self.r["relations"]
        self.assertEqual(title["subject_id"], name["id"])
        self.assertEqual(title["value"], dict(code="unclassified", native_term="lugal-e"))
        self.assertEqual(place["search_form"], "ur-bi2-lum{ki}")
        self.assertEqual(self.r["entries"], old["entries"])
        self.assertEqual(self.r["document"]["dates"], old["document"]["dates"])
        self.reject()

    def test_jurisdiction_and_later_place_are_separate(self):
        self.witness(["mu {d}szu-{d}suen", "lugal uri5{ki}-ma-ke4 e2 {d}szara2 umma{ki} mu-du3"])
        royal_years.repair(self.r, self.plan, self.raw)
        name, ur, umma = self.r["mentions"]
        title, link = self.r["relations"]
        self.assertEqual(ur["literal"], "uri5{ki}-ma-ke4")
        self.assertEqual(ur["search_form"], "uri5{ki}")
        self.assertEqual(umma["literal"], "umma{ki}")
        self.assertEqual(link["scope_refs"], [title["id"]])
        self.assertEqual((link["subject_id"], link["object_id"]), (name["id"], ur["id"]))

    def test_calendar_boundaries(self):
        self.witness(prior="[1(disz) udu")
        self.reject()
        self.witness(following="mu-hul")
        self.reject()
        self.witness(["mu {d}amar-{d}suen lugal"])
        self.reject()
        self.witness(["mu {d}amar-{d}suen# lugal-e ur-bi2-lum{ki} mu-hul"])
        self.reject()

    def test_version_scope_and_holds(self):
        self.witness()
        self.reject(original=self.raw + b"\n")
        self.reject(self.plan * 2)
        self.reject([dict(self.plan[0], lines=[3])])
        self.r["entries"][0]["dates"][0]["role"] = "reference_date"
        self.reject()
        self.witness()
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="date1", field="/year_formula")]))
        self.reject()
        self.witness()
        self.r["document"]["dates"].append(dict(self.r["document"]["dates"][0], id="date2"))
        self.reject()
