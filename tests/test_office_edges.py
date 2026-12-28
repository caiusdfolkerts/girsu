"""Specific office dependencies, including a named guard's superior."""
from copy import deepcopy
from unittest import TestCase

from maintenance import office_edges
from maintenance.storage import digest, encode


class OfficeEdgesTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. lu2-gu-la aga3-us2 ur-mes\n"
        spans = [(0, 1), (1, 2), (2, 3), (0, 3)]
        anchors = [dict(id=f"ev{n}", spans=[dict(line=2, token_start=a, token_end=b)])
                   for n, (a, b) in enumerate(spans)]
        doc = dict(source_id="P123456", evidence=anchors,
                   source_version=dict(bytes=len(self.text), sha256=digest(self.text)))
        bearer = dict(id="m5", kind="person", literal="lu2-gu-la", evidence=["ev0"], part_id="p")
        target = dict(id="m7", kind="person", literal="ur-mes", evidence=["ev2"], part_id="p")
        title = dict(id="rel3", type="title", subject_id="m5", evidence=["ev1"],
                     value=dict(code="unclassified", native_term="aga3-us2"))
        link = dict(id="rel4", type="affiliation", subject_id="m5", object_id="m7",
                    evidence=["ev3"], scope_refs=["posting"])
        self.record = dict(document=doc, mentions=[bearer, target], relations=[title, link],
                           entries=[dict(id="posting")], qualifications=[])
        self.step = dict(affiliation="rel4", title="rel3", bearer="m5", place="m7",
                         name="lu2-gu-la", complement="ur-mes", office="aga3-us2",
                         phrase="aga3-us2 ur-mes", lines=[2, 2], start=1,
                         scope=["posting"], family="guard",
                         pin=digest(encode([link, title, bearer, target])))

    def test_existing_entry_scope_survives(self):
        expected = deepcopy(self.record)
        expected["relations"][1]["scope_refs"].append("rel3")
        edits = office_edges.repair(self.record, [self.step], self.text)
        self.assertEqual(self.record, expected)
        self.assertEqual(edits[0]["prior"], ["posting"])
        with self.assertRaises(ValueError):
            office_edges.repair(self.record, [self.step], self.text)

    def test_held_or_competing_bearer(self):
        for target in ("rel3", "rel4", "m5", "m7"):
            self.record["qualifications"] = [dict(
                support="ambiguous", targets=[dict(record_id=target, field="/kind")])]
            with self.assertRaises(ValueError):
                office_edges.repair(self.record, [self.step], self.text)
        self.record["qualifications"] = [dict(
            support="ambiguous", targets=[], alternatives=dict(options=[dict(assignments=[
                dict(target=dict(record_id="other", field="/subject_id"), value="m7")])]))]
        with self.assertRaises(ValueError):
            office_edges.repair(self.record, [self.step], self.text)
        self.record["qualifications"] = []
        self.record["relations"].append(dict(self.record["relations"][0], id="other"))
        with self.assertRaises(ValueError):
            office_edges.repair(self.record, [self.step], self.text)

    def test_bad_evidence_or_source(self):
        with self.assertRaises(ValueError):
            office_edges.repair(self.record, [self.step], self.text.replace(b"ur-mes", b"ur-mu"))
        for n in (1, 2, 3):
            record = deepcopy(self.record)
            record["document"]["evidence"][n]["spans"][0].update(token_start=0, token_end=1)
            with self.assertRaises(ValueError):
                office_edges.repair(record, [self.step], self.text)

    def test_failed_plan_is_atomic(self):
        for changes in (dict(start=0), dict(scope=[]), dict(phrase="aga3-us2"), dict(title="rel4")):
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                office_edges.repair(self.record, [dict(self.step, **changes)], self.text)
            self.assertEqual(self.record, before)
        with self.assertRaises(ValueError):
            office_edges.repair(self.record, [self.step, self.step], self.text)

    def test_reviewed_pairs_and_exclusions(self):
        decisions = office_edges.decisions()
        _, plan = decisions["P131173"]
        self.assertEqual([(s["affiliation"], s["title"]) for s in plan], [("rel4", "rel3")])
        self.assertEqual(len(decisions["P135223"][1]), 5)
        self.assertEqual(len(decisions["P200987"][1]), 3)
        for sid in ("P131325", "P100193", "P110838"):
            self.assertNotIn(sid, decisions)
