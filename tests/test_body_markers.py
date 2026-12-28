from copy import deepcopy
from unittest import TestCase

from maintenance import body_markers
from maintenance.author import RecordBuilder


class BodyMarkersTests(TestCase):
    def make(self, clause="kiszib3 ur-{d}ba-ba6", sealed="ur-nigar{gar}", two=False):
        self.raw = ("&P999998 = Example\n@tablet\n1. 2(asz) sze gur\n2. 1(asz) sze gur\n"
                    "3. " + clause + "\n4. mu en eridu{ki} ba-hun\n@seal 1\n1. " + sealed + "\n").encode()
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.r["document"]["parts"] = [
            dict(id="tablet", kind="tablet", line_ranges=[dict(start=2, end=7)]),
            dict(id="seal", kind="seal", line_ranges=[dict(start=7, end=9)])]
        ev = b.anchor(5, 0, len(clause.split()))
        self.body = b.mention("person", [b.anchor(5, 1, 2)], "tablet", clause.split()[1])
        owner = b.mention("person", [b.anchor(8, 0, 1)], "seal", sealed)
        b.add("relations", dict(type="seal_owner", subject_id=owner, object_id="seal",
                                evidence=[b.anchor(8, 0, 1)]))
        year = b.anchor(6, 0, 4)
        date = b.add("dates", dict(kind="calendar", year_formula="mu en eridu{ki} ba-hun",
                                   evidence=[year]))
        for line in (3, 4) if two else (3,):
            amount = b.anchor(line, 0, 1)
            self.r["entries"].append(dict(id="entry" + str(line), part_id="tablet",
                participants=[b.link(self.body, "unclassified", [ev], native_label="kiszib3")],
                dates=[b.link(date, "document_date", [year])],
                measurements=[dict(function="amount", evidence=[amount],
                                   expression=dict(terms=[dict(evidence=[amount])]))]))

    def plan(self):
        return [body_markers.describe(self.r, self.raw, self.body)]

    def reject(self, plan):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            body_markers.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, before)

    def test_separate_legend_is_not_the_party(self):
        self.make()
        plan = self.plan()
        old = deepcopy(self.r)
        body_markers.repair(self.r, plan, self.raw)
        self.assertEqual(self.r["mentions"], old["mentions"])
        self.assertEqual(self.r["relations"][:-1], old["relations"])
        self.assertEqual(self.r["relations"][-1]["subject_id"], self.body)
        self.assertEqual(self.r["entries"][0]["participants"][0]["role"], "document_party")
        self.assertEqual(self.r["entries"][0]["measurements"], old["entries"][0]["measurements"])
        self.reject(plan)

    def test_common_marker_once(self):
        self.make(two=True)
        plan = self.plan()
        body_markers.repair(self.r, plan, self.raw)
        self.assertEqual(len(self.r["relations"]), 2)
        self.assertEqual(self.r["relations"][-1]["scope_refs"], ["entry3", "entry4"])
        self.assertEqual([e["participants"][0]["role"] for e in self.r["entries"]],
                         ["document_party", "document_party"])

    def test_unrelated_or_competing_claims(self):
        self.make()
        plan = self.plan()
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id=plan[0]["links"][0], field="/role")]))
        self.reject(plan)
        self.r["qualifications"].clear()
        self.r["entries"][0]["participants"].append(dict(id="link3", role="document_party",
                                                          ref=self.body, evidence=[]))
        self.reject(plan)

    def test_multiple_or_unbound_panels(self):
        self.make(two=True)
        plan = self.plan()
        self.r["entries"][1]["participants"].clear()
        self.reject(plan)
        self.make(two=True)
        self.r["entries"][1]["measurements"][0]["expression"]["terms"][0]["evidence"] = (
            self.r["entries"][1]["dates"][0]["evidence"])
        self.reject(plan)

    def test_genitive_marker_or_secondary_document(self):
        for clause in ("kiszib3 ur-{d}ba-ba6-ka", "kiszib3 ur-{d}ba-ba6 dumu a-tu-ta",
                       "kiszib3 ur-{d}ba-ba6 u3 a-tu", "kiszib3 ur-{d}ba-ba6#",
                       "kiszib3 ur-{d}ba-ba6 [dumu] a-tu"):
            self.make(clause)
            with self.assertRaises(ValueError):
                self.plan()
        self.make()
        plan = self.plan()
        self.r["entries"][0]["action"] = dict(type="document_requirement", state="intended")
        self.reject(plan)

    def test_changed_scope_and_source(self):
        self.make()
        plan = self.plan()
        self.reject([dict(plan[0], links=[])])
        self.reject([dict(plan[0], clause="kiszib3 ur-nigar{gar}")])
        self.r["relations"][0]["subject_id"] = self.body
        self.reject(plan)
        self.make()
        self.raw = self.raw.replace(b"ur-nigar", b"ur-gu-la")
        self.reject(plan)
