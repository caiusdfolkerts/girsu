from copy import deepcopy
from unittest import TestCase

from maintenance import branch_nulls
from maintenance.author import RecordBuilder


class BranchNulls(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. a dumu b\n2. c\n"
        b = RecordBuilder("P999998", self.text)
        refs = [b.anchor(2, 1, 2)]
        parties = [b.mention("person", [b.anchor(*span)], "body", name) for span, name in
                   [((2, 0, 1), "a"), ((2, 2, 3), "b"), ((3, 0, 1), "c")]]
        self.rel = dict(id="r", type="child_of", evidence=refs, subject_id=parties[0], object_id=parties[1])
        self.values = parties[1:]
        self.target = dict(record_id="r", field="/object_id")
        options = [dict(id=str(i), assignments=[dict(target=self.target, value=value)])
                   for i, value in enumerate(self.values, 1)]
        self.q = dict(id="q", targets=[self.target], support="ambiguous",
                      alternatives=dict(exhaustive=False, options=options))
        self.record = b.record
        self.record["relations"] = [self.rel]
        self.record["qualifications"] = [self.q]
        self.step = dict(target="r", field="/object_id", evidence=refs, prior=parties[1],
                         qualification="q", options=["1", "2"], values=self.values, line="2")

    def apply(self):
        return branch_nulls.repair(self.record, [self.step], self.text)

    def test_preserve_the_candidates_and_secure_subject(self):
        before = deepcopy(self.record)
        self.apply()
        before["relations"][0]["object_id"] = None
        before["qualifications"][0]["null_reason"] = "unresolved"
        self.assertEqual(before, self.record)
        with self.assertRaisesRegex(ValueError, "endpoint"):
            self.apply()

    def test_changed_evidence_assignment_and_support_are_rejected(self):
        self.q["support"] = "well_supported"
        with self.assertRaisesRegex(ValueError, "assessment"):
            self.apply()
        self.q["support"] = "ambiguous"
        self.step["line"] = "3"
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.apply()
        self.step["line"] = "2"
        opt = self.q["alternatives"]["options"][1]
        opt["assignments"][0]["value"] = self.values[0]
        with self.assertRaisesRegex(ValueError, "alternatives"):
            self.apply()
        opt["assignments"] = []
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.apply()

    def test_frames_cannot_be_substituted_for_people(self):
        self.step["frames"] = ["r"]
        with self.assertRaisesRegex(ValueError, "frames"):
            self.apply()
