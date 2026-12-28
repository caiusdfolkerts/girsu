import json
import unittest
from unittest.mock import patch

from maintenance import assessments


def finding(path="/document/coverage", span="L5,L7-9", family="source_access"):
    return dict(path=path, span=span, family=family)


def block(*findings):
    return dict(reviewer="reader", verdict="blocked", version_hash="a",
                checks=["original", "meaning", "qualifications"], findings=list(findings))


class CoverageAssessmentTests(unittest.TestCase):
    def setUp(self):
        self.source = dict(source_id="P123456", current_version_hash="a", ledger={})
        self.doc = dict(
            coverage=dict(status="partial", gaps=[dict(evidence=["e1"]),
                                                  dict(evidence=["e2", "e3"])]),
            evidence=[dict(id="e1", spans=[dict(line=5)]),
                      dict(id="e2", spans=[dict(line=7), dict(line=8)]),
                      dict(id="e3", spans=[dict(line=9)])])

    def status(self, *votes):
        gaps = {"a": assessments._gap_lines(self.doc)}
        return assessments.disposition(self.source, {"a": votes}, {}, "partial",
                                       gap_lines=gaps)["status"]

    def test_unrelated_source_pointer_is_unresolved_even_on_the_right_lines(self):
        for span in ("L1", "L5-9"):
            vote = block(finding("/document/source_id", span))
            self.assertEqual(self.status(vote), "unresolved_findings")
        result = assessments.disposition(self.source, {"a": [block(finding())]}, {}, "partial")
        self.assertEqual(result["status"], "unresolved_findings")

    def test_broad_coverage_requires_every_anchor_line(self):
        for family in ("source_access", "nonlinguistic"):
            vote = block(finding("/document/coverage, /entries/6", family=family))
            self.assertEqual(self.status(vote), "blocked_missing_evidence")
            for span in ("L5", "L7-9", "L5,L7,L9", "L5-8"):
                partial = block(finding(span=span, family=family))
                self.assertEqual(self.status(partial), "unresolved_findings")

    def test_explicit_scopes_are_checked_per_finding_and_per_reviewer(self):
        first = finding("/document/coverage/gaps/0", "L5")
        second = finding("/document/coverage/gaps/1", "L7-9")
        self.assertEqual(self.status(block(first, second)), "blocked_missing_evidence")
        self.assertEqual(self.status(block(first), block(second)), "unresolved_findings")
        self.assertEqual(self.status(block(first, second, finding("/entries/6"))),
                         "unresolved_findings")
        second["span"] = "L5"
        self.assertEqual(self.status(block(finding(), second)), "unresolved_findings")

    def test_unbound_evidence_does_not_establish_a_gap(self):
        for refs in ([], ["e1", "missing"]):
            self.doc["coverage"]["gaps"][0]["evidence"] = refs
            self.assertEqual(self.status(block(finding())), "unresolved_findings")
        self.doc["coverage"]["gaps"] = []
        self.assertEqual(self.status(block(finding())), "unresolved_findings")

    def test_intermediate_correction_survives_another_encoding(self):
        steps = [dict(kind="encoding", predecessor=a, version_hash=b)
                 for a, b in (("a", "b"), ("b", "c"))]
        prior = dict(canonical=dict(current_hash="a", state="accepted"), coverage_status="complete")
        self.source.update(current_version_hash="c", ledger=dict(
            maintenance=dict(steps=steps, prior_fields=prior)))
        correction = dict(version_hash="b", reviewer="reader", verdict="correction")
        sound = dict(version_hash="a", reviewer="first", verdict="sound")
        votes = {"a": [sound], "b": [correction]}
        case = assessments.disposition(self.source, votes, {}, "complete")
        self.assertEqual((case["status"], case["assessed_version"]), ("unresolved_findings", "b"))

        # Even with no prior decision or queue flag, the intermediate review counts.
        raw = json.dumps(dict(document=dict(coverage=dict(status="complete"))))
        current = dict(version_hash="c", source_id="P123456", current=True, record_json=raw)
        dataset = dict(sources=[self.source], records=[current], reviews=[correction],
                       admission=[], history=[])
        with patch.object(assessments, "rows", side_effect=lambda root, name: dataset[name]), \
                patch.object(assessments.review, "_recovery", return_value=([], {})), \
                patch.object(assessments.review, "baseline_flags", return_value=[]):
            case, = assessments.cases(None)
            self.assertEqual(case["status"], "unresolved_findings")
            dataset["reviews"].append(dict(sound, version_hash="c"))
            case, = assessments.cases(None)
            self.assertEqual((case["status"], case["assessed_version"]), ("reviewed", "c"))

    def test_encoding_inherits_only_corroborated_gap_scope(self):
        step = dict(kind="encoding", predecessor="a", version_hash="b")
        prior = dict(canonical=dict(current_hash="a", state="accepted"), coverage_status="partial")
        self.source.update(current_version_hash="b", ledger=dict(
            maintenance=dict(steps=[step], prior_fields=prior)))
        raw = json.dumps(dict(document=self.doc))
        current = dict(version_hash="b", source_id="P123456", current=True, record_json=raw)
        dataset = dict(sources=[self.source], records=[current], reviews=[block(finding())],
                       admission=[], history=[dict(record_no=1, version_hash="a", record_json=raw)])
        with patch.object(assessments, "rows", side_effect=lambda root, name: dataset[name]), \
                patch.object(assessments.review, "_recovery", return_value=([], {})), \
                patch.object(assessments.review, "baseline_flags", return_value=[]):
            case, = assessments.cases(None)
            self.assertEqual(case["status"], "blocked_missing_evidence")
            self.doc["evidence"][0]["spans"][0]["line"] = 6
            current["record_json"] = json.dumps(dict(document=self.doc))
            changed, = assessments.cases(None)
            self.assertEqual(changed["status"], "unresolved_findings")
            dataset["history"] = []
            current["record_json"] = raw
            missing, = assessments.cases(None)
            self.assertEqual(missing["status"], "unresolved_findings")

    def test_external_gap_only_cannot_cover_new_or_unverified_gaps(self):
        step = dict(kind="encoding", predecessor="a", version_hash="b")
        prior = dict(canonical=dict(current_hash="a", state="accepted"), coverage_status="partial")
        self.source.update(current_version_hash="b", ledger=dict(
            maintenance=dict(steps=[step], prior_fields=prior)))
        votes = {"a": [block(finding("/document/coverage/gaps/0", "L5", "external_gap_only"))]}
        original = {"/document/coverage/gaps/0": {5}}
        for successor, expected in (
                (original, "blocked_missing_evidence"),
                ({**original, "/document/coverage/gaps/1": {7}}, "unresolved_findings"),
                ({"/document/coverage/gaps/0": {6}}, "unresolved_findings"),
                ({}, "unresolved_findings"),
                (None, "unresolved_findings")):
            with self.subTest(successor=successor):
                result = assessments.disposition(
                    self.source, votes, {}, "partial", gap_lines={"a": original, "b": successor})
                self.assertEqual(result["status"], expected)
        missing = assessments.disposition(self.source, votes, {}, "partial")
        self.assertEqual(missing["status"], "unresolved_findings")
