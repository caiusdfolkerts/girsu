import unittest

from maintenance import identity_options


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.target = dict(record_id="t", field="/subject_id")
        self.q = dict(id="q", support="unresolved", null_reason="unresolved",
                      targets=[self.target], reasoning_ref="why")
        self.title = dict(id="t", type="title", subject_id=None, evidence=["e"])
        self.kin = dict(id="k", type="child_of", subject_id="a", object_id="b")
        self.pair = [dict(id=k, kind="person", part_id="part") for k in ("a", "b")]
        self.reason = dict(id="why", evidence_refs=["e"])
        self.record = dict(
            evidence=[dict(id="e", spans=[dict(line=1, token_start=1, token_end=2)])],
            mentions=self.pair, relations=[self.title, self.kin], qualifications=[self.q],
            reasoning=[self.reason])
        self.step = ["q", "t", "/subject_id", "a", "b"]

    def apply(self):
        return identity_options.repair(self.record, [self.step])

    def test_title_bearers_remain_conditional(self):
        edits = self.apply()
        self.assertIsNone(self.title["subject_id"])
        self.assertEqual(self.q["support"], "ambiguous")
        self.assertEqual(edits[0]["prior"], "unresolved")
        self.assertFalse(self.q["alternatives"]["exhaustive"])
        for option, name in zip(self.q["alternatives"]["options"], ("a", "b"), strict=True):
            self.assertEqual(option["assignments"], [dict(target=self.target, value=name)])
        with self.assertRaisesRegex(ValueError, "single unresolved"):
            self.apply()

    def test_preserve_dependent_or_unrelated_claims(self):
        for obj, key, value in [(self.title, "scope_refs", ["k"]), (self.kin, "type", "title"),
                                (self.pair[1], "part_id", "other"), (self.pair[0], "kind", None),
                                (self.title, "subject_id", "a")]:
            with self.subTest(key=key):
                before = obj.copy()
                obj[key] = value
                with self.assertRaisesRegex(ValueError, "dependent"):
                    self.apply()
                obj.clear()
                obj.update(before)

    def test_no_reason_or_colliding_option(self):
        self.reason["evidence_refs"] = []
        with self.assertRaisesRegex(ValueError, "local evidence"):
            self.apply()
        self.reason["evidence_refs"] = ["e"]
        self.pair.append(dict(id="q_as_b"))
        with self.assertRaisesRegex(ValueError, "duplicate option"):
            self.apply()

    def test_no_joint_or_shared_assignments(self):
        self.q["targets"].append(dict(record_id="t", field="/value"))
        with self.assertRaisesRegex(ValueError, "single unresolved"):
            self.apply()
        self.q["targets"].pop()
        self.record["qualifications"].append(dict(id="q2", targets=[self.target]))
        with self.assertRaisesRegex(ValueError, "single unresolved"):
            self.apply()

    def test_kind_does_not_choose_a_person_or_break_a_relation(self):
        self.pair[0].update(kind=None, search_form="e2", evidence=["e"])
        self.target.update(record_id="a", field="/kind")
        self.step = ["q", "a", "/kind", "person", "institution"]
        with self.assertRaisesRegex(ValueError, "dependent"):
            self.apply()
        self.record["relations"] = []
        self.apply()
        self.assertIsNone(self.pair[0]["kind"])
        self.assertEqual(self.pair[0]["search_form"], "e2")
