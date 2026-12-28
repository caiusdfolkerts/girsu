"""Reviewed house and boat names under the V1 binary relation convention."""
from copy import deepcopy
from unittest import TestCase

from maintenance import named_facilities
from maintenance.nominal_links import binding
from maintenance.storage import digest
from maintenance.validator import local_index


class NamedFacilitiesTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. sza3 e2 ur-dun\n"
        spans = [(0, 3), (1, 3), (2, 3)]
        anchors = [dict(id=f"ev{j}", spans=[dict(line=2, token_start=a, token_end=b)])
                   for j, (a, b) in enumerate(spans)]
        doc = dict(source_id="P123456", evidence=anchors,
                   source_version=dict(bytes=len(self.text), sha256=digest(self.text)))
        person = dict(id="m4", kind="person", literal="ur-dun", search_form="ur-dun",
                      evidence=["ev2"], part_id="p")
        house = dict(id="m3", kind="institution", literal="e2 ur-dun", search_form="e2 ur-dun",
                     evidence=["ev1"], part_id="p")
        link = dict(id="rel1", type="unclassified", subject_id="m3", object_id="m4",
                    evidence=["ev0"], native_label="sza3 e2 ur-dun", scope_refs=["posting"])
        self.record = dict(document=doc, mentions=[person, house], relations=[link],
                           entries=[dict(id="posting")], qualifications=[])
        self.step = dict(actor="m4", thing="m3", relation="rel1", line=2, start=1,
                         head="e2", text="sza3 e2 ur-dun", reverse=True, reason="Named house")
        self.bind()

    def bind(self):
        self.step["binding"] = binding(self.record, local_index(self.record), self.step)

    def test_house_and_scope(self):
        old = deepcopy(self.record)
        edits = named_facilities.repair(self.record, [self.step], self.text)
        self.assertEqual(edits[0]["prior"], old["relations"][0])
        old["relations"][0] = dict(id="rel1", type="nominal_association", subject_id="m4",
                                   object_id="m3", evidence=["ev0"], scope_refs=["posting"])
        self.assertEqual(old, self.record)
        with self.assertRaises(ValueError):
            named_facilities.repair(self.record, [self.step], self.text)

    def test_affiliation(self):
        link = self.record["relations"][0]
        link.update(type="affiliation", subject_id="m4", object_id="m3")
        del link["native_label"]
        self.step["reverse"] = False
        self.bind()
        expected = deepcopy(self.record)
        expected["relations"][0]["type"] = "nominal_association"
        named_facilities.repair(self.record, [self.step], self.text)
        self.assertEqual(expected, self.record)

    def test_office_or_assessment(self):
        self.record["relations"].append(dict(id="other", type="title",
                                             subject_id="m4", evidence=["ev2"]))
        with self.assertRaises(ValueError):
            named_facilities.repair(self.record, [self.step], self.text)
        self.record["relations"].pop()
        for field in ["/object_id", "/type"]:
            self.record["qualifications"] = [dict(id="q", support="well_supported",
                targets=[dict(record_id="rel1", field=field)], reasoning_ref="why")]
            self.record["reasoning"] = [dict(id="why", text="Earlier claim")]
            self.bind()
            with self.assertRaises(ValueError):
                named_facilities.repair(self.record, [self.step], self.text)

    def test_invalid_or_partial_plan(self):
        for plan in [[], [self.step, self.step], [dict(self.step, reason="changed")],
                     [self.step, dict(self.step, relation="posting")]]:
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                named_facilities.repair(self.record, plan, self.text)
            self.assertEqual(before, self.record)
        with self.assertRaises(ValueError):
            named_facilities.repair(self.record, [self.step], self.text.replace(b"ur-dun", b"ur-mes"))
        self.record["document"]["evidence"][0]["spans"][0]["token_end"] = 2
        self.bind()
        with self.assertRaises(ValueError):
            named_facilities.repair(self.record, [self.step], self.text)

    def test_reviews(self):
        rows = named_facilities.decisions()
        self.assertEqual([s["line"] for s in rows["P202956"][1]], [13, 18, 20])
        self.assertTrue(rows["P380148"][1][0]["reverse"])
        for sid in ("P116588", "P116651", "P206350", "P203744"):
            self.assertNotIn(sid, rows)
