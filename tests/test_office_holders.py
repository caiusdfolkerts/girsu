"""Regression cases for exact local office readings."""
from hashlib import sha256
from unittest import TestCase

from maintenance import office_holders


class OfficeHolders(TestCase):
    def witness(self, clause="giri3 szabra-e2", *, start=1, end=2, kind="person",
                code="administrator", complement=None):
        self.raw = ("&P100000 = test\n1. " + clause + "\n").encode()
        anchor = dict(id="ev", spans=[dict(line=2, token_start=start, token_end=end)])
        literal = " ".join(clause.split()[start:end])
        version = dict(sha256=sha256(self.raw).hexdigest(), bytes=len(self.raw))
        self.occurrence = dict(id="m", part_id="part", evidence=["ev"], literal=literal,
                               search_form=literal, kind=kind)
        self.r = dict(document=dict(source_id="P100000", source_version=version,
                                    evidence=[anchor]), mentions=[self.occurrence],
                      entries=[], relations=[], qualifications=[], reasoning=[])
        self.step = dict(mention="m", evidence="ev", literal=literal, key=literal, kind=kind,
                         clause=clause, line=2, code=code, reason="Reviewed office.", support={})
        if complement:
            self.step["complement"] = complement

    def apply(self):
        return office_holders.repair(self.r, [self.step], self.raw)

    def test_exact_intermediary_keeps_occurrence(self):
        self.witness()
        self.apply()
        self.assertEqual(self.occurrence["kind"], "unnamed_role_holder")
        self.assertEqual(self.occurrence["search_form"], "szabra-e2")
        self.assertEqual(len(self.r["mentions"]), 1)
        self.assertEqual(self.r["relations"][0]["subject_id"], "m")
        self.assertEqual(self.r["relations"][0]["value"]["code"], "administrator")

    def test_deity_and_place_qualify_the_office_only(self):
        for clause, code, kind, expected in (
                ("szabra {d}nanna i3-dab5", "administrator", "deity", "unclassified"),
                ("ensi2 szuszin{ki}", "governor", "place", "affiliation")):
            self.witness(clause, start=0, kind="unnamed_role_holder", code=code, complement=kind)
            self.apply()
            title, link = self.r["relations"]
            self.assertEqual(link["type"], expected)
            self.assertEqual(link["scope_refs"], [title["id"]])
            self.assertEqual(link["subject_id"], "m")
            self.assertEqual(self.r["mentions"][-1]["kind"], kind)
            self.assertEqual(self.r["mentions"][-1]["literal"], clause.split()[1])
            self.assertEqual(title["value"]["native_term"], self.occurrence["literal"])
            self.assertEqual(self.r["entries"], [])

    def test_kinship_or_conflicting_office_rejected(self):
        self.witness("dumu szabra-e2")
        with self.assertRaises(ValueError):
            self.apply()
        self.witness()
        self.r["relations"].append(dict(id="t", type="title", subject_id=None, evidence=["ev"]))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.occurrence["kind"], "person")

    def test_no_candidate_or_unassessed_change(self):
        self.witness()
        self.r["qualifications"].append(dict(
            id="q", support="ambiguous", targets=[dict(record_id="other", field="/subject_id")],
            alternatives=dict(options=[dict(assignments=[dict(
                target=dict(record_id="other", field="/subject_id"), value="m")])])))
        with self.assertRaises(ValueError):
            self.apply()
        self.witness()
        self.step["support"] = {"ev": "engraved claim"}
        with self.assertRaises(ValueError):
            self.apply()
        self.witness()
        self.step["code"] = "governor"
        with self.assertRaises(ValueError):
            self.apply()
