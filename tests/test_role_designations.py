from unittest import TestCase
from hashlib import sha256
from maintenance import role_designations as roles
from maintenance.validator import local_index


class RoleDesignationTests(TestCase):
    def setUp(self):
        phrase = "geme2 kar-ke3{ke4}"
        self.text = {"ev1": phrase, "ev2": "dumu " + phrase}
        self.lines = ["1. " + self.text["ev2"]]
        self.parent = dict(id="m2", kind="person", literal=phrase, search_form=phrase,
                           evidence=["ev1"])
        self.rel = dict(id="rel1", type="child_of", object_id="m2", subject_id="m1",
                        evidence=["ev2"])
        self.record = dict(document=dict(source_id="P210018", evidence=[
            dict(id="ev1", spans=[dict(line=1, token_start=1, token_end=3)])]),
            mentions=[dict(id="m1"), self.parent], relations=[self.rel], qualifications=[])
        self.step = dict(mention="m2", line=1, words=self.text["ev2"].split(),
                         relation="rel1", reason="Parent by designation.")

    def check(self):
        return roles._context(self.record, local_index(self.record), self.text, self.lines, self.step)

    def test_exact_parent_phrase(self):
        self.assertEqual(self.check(), ["ev1", "ev2"])

    def test_separately_named_parent(self):
        self.lines[0] = "1. dumu nin-u3-ma geme2 kar-ke3{ke4}"
        with self.assertRaises(ValueError):
            self.check()

    def test_existing_kind_hold(self):
        self.record["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="m2", field="/kind")]))
        with self.assertRaises(ValueError):
            self.check()

    def test_changed_endpoint(self):
        self.rel["object_id"] = "m1"
        with self.assertRaises(ValueError):
            self.check()

    def test_held_spelling(self):
        self.parent["search_form"] = None
        with self.assertRaises(ValueError):
            self.check()

    def test_comparison_binding(self):
        raw = b"1. dumu nin-u3-ma geme2 kar-ke3{ke4}"
        words = raw.decode().split()[1:]
        version = dict(sha256=sha256(raw).hexdigest(), bytes=len(raw))
        plan = dict(version=version, parallel=[[1, words]])
        self.assertEqual(roles._parallel(plan, raw), [dict(line=1, token_start=0, token_end=4)])
        with self.assertRaises(ValueError):
            roles._parallel(plan, raw + b" ")
        words.pop(1)
        with self.assertRaises(ValueError):
            roles._parallel(plan, raw)

    def test_reject_unreviewed_plan(self):
        with self.assertRaises(ValueError):
            roles.repair(self.record, dict(steps=[self.step]), b"")
