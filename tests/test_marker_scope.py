"""Preserve direct marker assessments when trimming unrelated dependencies."""
from copy import deepcopy
from unittest import TestCase

from maintenance import marker_scope
from maintenance.storage import digest


class MarkerScopeTests(TestCase):
    def setUp(self):
        self.text = b"&P110601 = Example\n1. kiszib3 ab-ba\n2. giri3 ur-mes\n"
        self.scope = dict(record_id="marker", field="/scope_refs")
        self.host = dict(record_id="e", field="/participants")
        self.link = dict(id="lp", role="document_party", ref="p", evidence=["body"])
        self.agent = dict(id="la", role="intermediary", ref="a", evidence=["agent"])
        self.note = dict(id="note", text="The giri3 clause closes this posting.")
        self.assessment = dict(id="q", support="well_supported", reasoning_ref="note",
                               targets=[self.host, self.scope])
        self.entry = dict(id="e", participants=[self.link, self.agent])
        self.plan = [dict(relation="marker", q="q", line=2, party="p", links=["lp"],
                          reason="The assessment is about the intermediary.")]
        self.marker = dict(id="marker", subject_id="p", scope_refs=["e"], type="unclassified",
                           evidence=["body"], native_label="kiszib3")
        evidence = [dict(id=k, spans=[dict(line=line, token_start=i, token_end=2)])
                    for k, line, i in [("body", 2, 0), ("name", 2, 1), ("agent", 3, 0)]]
        original = dict(bytes=len(self.text), sha256=digest(self.text))
        self.doc = dict(source_id="P110601", source_version=original, evidence=evidence)
        self.r = dict(document=self.doc, entries=[self.entry],
                      mentions=[dict(id="p", evidence=["name"]), dict(id="a", evidence=["agent"])],
                      relations=[self.marker], qualifications=[self.assessment], reasoning=[self.note])

    def apply(self):
        return marker_scope.repair(self.r, self.plan, self.text)

    def test_only_named_dependency_is_removed(self):
        direct = dict(id="qd", support="well_supported", reasoning_ref="docket",
                      targets=[dict(record_id="lp", field="/role"), self.scope])
        self.r["qualifications"].append(direct)
        self.r["reasoning"].append(dict(id="docket", text="The party is named by kiszib3."))
        expected = deepcopy(self.r)
        expected["qualifications"][0]["targets"].pop()
        self.assertEqual(self.apply()[0]["removed"], self.scope)
        self.assertEqual(self.r, expected)
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_direct_or_uncertain_dependency_can_be_dropped(self):
        self.assessment["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
        self.assessment["support"] = "well_supported"
        self.assessment["targets"].append(dict(record_id="lp", field="/role"))
        with self.assertRaises(ValueError):
            self.apply()

    def test_require_the_distinct_intermediary_and_marker(self):
        self.agent["role"] = "beneficiary"
        with self.assertRaises(ValueError):
            self.apply()
        self.agent["role"] = "intermediary"
        self.link["role"] = "referenced_document_party"
        with self.assertRaises(ValueError):
            self.apply()
        self.link["role"] = "document_party"
        self.marker["evidence"] = ["agent"]
        with self.assertRaises(ValueError):
            self.apply()

    def test_participant_array_about_the_marker_survives(self):
        self.note["text"] = "One postposed kiszib3 designation closes these postings."
        with self.assertRaises(ValueError):
            self.apply()

    def test_repeated_plan_is_rejected_before_removal(self):
        self.plan.extend(deepcopy(self.plan))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertIn(self.scope, self.assessment["targets"])
