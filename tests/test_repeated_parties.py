"""Small independent name-clause and supervision tests."""
from copy import deepcopy
import unittest

from maintenance import repeated_parties as mod
from maintenance.author import RecordBuilder


class RepeatedPartyTest(unittest.TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. ur-mes\n2. mu ur-mes-sze3\n3. kiszib3 a-a-mu\n"
                    b"4. 3(disz) gurusz ugula lu2-kal-la\n")
        b = self.b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.r["document"]["parts"] = [dict(id="p1", kind="tablet", parent_id=None,
                                              line_ranges=[dict(start=1, end=5)])]
        ev = b.anchor(2, 0, 1)
        p = b.mention("person", [ev], "p1", "ur-mes")
        self.cue = b.anchor(3, 0, 2)
        e = b.add("entries", dict(kind="detail", evidence=[ev], part_id="p1",
                                  participants=[b.link(p, "recipient", [ev])]), "e")
        phrase = "mu ur-mes-sze3"
        self.rel = b.add("relations", dict(subject_id=e, evidence=[self.cue], type="unclassified",
                         native_label=phrase, value=dict(code="unclassified", native_term=phrase)), "rel")
        self.step = dict(entry=e, person=p, relation=self.rel, line=3, mode="mu", name="ur-mes",
                         reason="Retain the second occurrence.", words=phrase.split(), cue=self.cue, basis={})

    def plan(self, step=None):
        step = step or self.step
        return [dict(step, pin=mod.binding(self.r, step))]

    def reject(self, plan=None, raw=None):
        saved = deepcopy(self.r)
        with self.assertRaises(ValueError):
            mod.repair(self.r, plan or self.plan(), raw or self.raw)
        self.assertEqual(self.r, saved)

    def test_receipt_not_repeated_or_merged(self):
        old = deepcopy(self.r["relations"])
        plan = self.plan()
        mod.repair(self.r, plan, self.raw)
        self.assertEqual(old, self.r["relations"])
        p, q = self.r["mentions"]
        self.assertEqual(q["literal"], "ur-mes-sze3")
        self.assertEqual(p["search_form"], q["search_form"])
        a, b = self.r["entries"][0]["participants"]
        self.assertEqual((a["ref"], a["role"]), (p["id"], "recipient"))
        self.assertEqual((b["ref"], b["role"]), (q["id"], "unclassified"))
        self.assertEqual(b["native_label"], "mu ur-mes-sze3")
        self.reject(plan)
        self.reject()

    def test_position_and_ambiguity(self):
        self.reject(raw=self.raw + b"\n")
        self.reject(self.plan() * 2)
        self.r["entries"][0]["participants"][0]["role"] = "source"
        self.reject()
        self.r["entries"][0]["participants"][0]["role"] = "recipient"
        self.b.qualify([dict(record_id=self.rel, field="/subject_id")], "ambiguous",
                       ["meaning"], "Local attachment unresolved.", [self.cue])
        self.reject()

    def test_existing_occurrence(self):
        self.b.mention("person", [self.b.anchor(3, 1, 2)], "p1", "ur-mes")
        self.reject()

    def test_already_assessed_supervisor(self):
        b = self.b
        p = b.mention("person", [b.anchor(5, 3, 4)], "p1", "lu2-kal-la")
        ev = b.anchor(5, 0, 4)
        participant = b.link(p, "unclassified", [b.anchor(5, 2, 4)], native_label="ugula lu2-kal-la")
        e = b.add("entries", dict(kind="detail", evidence=[ev], part_id="p1", participants=[participant]), "e")
        title = b.add("relations", dict(type="title", subject_id=p, evidence=[b.anchor(5, 2, 3)],
                                        value=dict(code="overseer", native_term="ugula")), "rel")
        q = b.qualify([dict(record_id=title, field="/value/code")], "well_supported", ["meaning"],
                      "The supervising person over the counted personnel is named.", [ev])
        s = dict(entry=e, person=p, title=title, claim=q, link=participant["id"], mode="supervision",
                 line=5, name="lu2-kal-la", cue=ev, words="3(disz) gurusz ugula lu2-kal-la".split(), basis={})
        self.r["qualifications"][0]["support"] = "unresolved"
        self.reject(self.plan(s))
        self.r["qualifications"][0]["support"] = "well_supported"
        mod.repair(self.r, self.plan(s), self.raw)
        self.assertEqual(self.r["entries"][-1]["participants"][0]["role"], "supervisor")
        self.assertNotIn("native_label", self.r["entries"][-1]["participants"][0])
        self.assertEqual(self.r["qualifications"][0]["targets"][-1], dict(record_id=participant["id"], field="/role"))
