from copy import deepcopy
from unittest import TestCase

from maintenance import nominal_links
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class NominalLinkTests(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Example\n1. e2 ur-mes\n2. ma2 a-ab-ba\n"
        b = RecordBuilder("P999999", self.raw)
        self.r = b.record
        self.steps = []
        for n, head, name in [(2, "e2", "ur-mes"), (3, "ma2", "a-ab-ba")]:
            phrase = b.anchor(n, 0, 2)
            who = b.mention("person", [b.anchor(n, 1, 2)], "tablet", name)
            thing = b.mention("place", [phrase], "tablet", f"{head} {name}")
            key = f"edge{n}"
            self.r["relations"].append(dict(id=key, type="unclassified", native_label=head,
                subject_id=thing, object_id=who, scope_refs=["posting"], evidence=[phrase]))
            self.steps.append(dict(relation=key, actor=who, thing=thing, line=n, start=0,
                head=head, text=f"{head} {name}", name=name, label=head, reverse=True,
                designation=f"{head} {name}", reason="Reviewed nominal designation."))
        self.r["entries"].append(dict(id="posting", kind="detail", part_id="tablet",
                                      evidence=[b.anchor(2, 0, 2)]))
        self.target = dict(record_id="edge2", field="/subject_id")
        self.r["qualifications"].append(dict(id="q", targets=[self.target],
            support="well_supported", reasoning_ref="note"))
        self.r["reasoning"].append(dict(id="note", text="House designation."))
        self.pin()

    def pin(self):
        for step in self.steps:
            step["binding"] = nominal_links.binding(self.r, local_index(self.r), step)

    def test_keep_subject_assessment_on_its_original_endpoint(self):
        edge = self.r["relations"][0]
        prior = deepcopy(edge)
        edit, = nominal_links.repair(self.r, self.steps[:1], self.raw)
        self.assertEqual(edit["prior"], prior)
        self.assertEqual(edit["retargeted"], [["q", "/subject_id"]])
        self.assertEqual(self.target["field"], "/object_id")
        self.assertEqual(edge["subject_id"], prior["object_id"])
        self.assertEqual(edge["object_id"], prior["subject_id"])
        self.assertEqual(edge["type"], "nominal_association")
        self.assertNotIn("native_label", edge)
        self.assertEqual(edge["scope_refs"], prior["scope_refs"])
        self.assertEqual(edge["evidence"], prior["evidence"])

    def test_sea_boat_contrast_rejects_whole_plan(self):
        before = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, "equivocal"):
            nominal_links.repair(self.r, self.steps, self.raw)
        self.assertEqual(self.r, before)

    def test_changed_evidence_and_unsettled_attachment(self):
        self.steps[0]["line"] = 3
        with self.assertRaises(ValueError):
            nominal_links.repair(self.r, self.steps[:1], self.raw)
        self.steps[0]["line"] = 2
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        with self.assertRaisesRegex(ValueError, "contested attachment"):
            nominal_links.repair(self.r, self.steps[:1], self.raw)
