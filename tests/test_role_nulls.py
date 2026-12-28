"""Role withholding preserves the parties, the other receiver and all options."""
from copy import deepcopy
from unittest import TestCase

from maintenance import role_nulls
from maintenance.storage import digest


class RoleNullTests(TestCase):
    def setUp(self):
        self.text = b"&P133376 = Example\n1. ur-{d}ig-alim\n2. ur-{d}dumu-zi\n3. szu ba-ti\n"
        evidence = [dict(id=k, spans=[dict(line=n, token_start=0, token_end=end)])
                    for k, n, end in [("first", 2, 1), ("last", 3, 1), ("verb", 4, 2)]]
        original = dict(bytes=len(self.text), sha256=digest(self.text))
        doc = dict(source_id="P133376", source_version=original, evidence=evidence)
        self.parties = [dict(id=k, ref=m, role="recipient", evidence=[e, "verb"])
                        for k, m, e in [("a", "m1", "first"), ("b", "m2", "last")]]
        targets = [dict(record_id=k, field="/role") for k in ("a", "b")]
        options = [dict(id=k, assignments=[dict(target=targets[0], value=v),
                                           dict(target=targets[1], value="recipient")])
                   for k, v in [("joint", "recipient"), ("linked", "document_party")]]
        self.q = dict(id="q", targets=targets, support="ambiguous",
                      alternatives=dict(exhaustive=False, options=options))
        self.record = dict(document=doc, entries=[dict(id="e", participants=self.parties)],
                           qualifications=[self.q])
        self.step = dict(target="a", entry="e", prior="recipient", ref="m1",
                         evidence=["first", "verb"], readings=["ur-{d}ig-alim", "szu ba-ti"],
                         options=["joint", "linked"], qualification="q",
                         values=["recipient", "document_party"], basis="The first party varies.")

    def apply(self, *steps):
        return role_nulls.repair(self.record, list(steps), self.text)

    def test_only_disputed_receiver_changes(self):
        expected = deepcopy(self.record)
        expected["entries"][0]["participants"][0]["role"] = None
        expected["qualifications"][0]["null_reason"] = "unresolved"
        self.assertEqual(self.apply(self.step)[0]["id"], "a")
        self.assertEqual(self.record, expected)
        with self.assertRaises(ValueError):
            self.apply(self.step)

    def test_invariant_receiver_rejected_before_any_mutation(self):
        second = dict(self.step, target="b", ref="m2", evidence=["last", "verb"],
                      readings=["ur-{d}dumu-zi", "szu ba-ti"], values=["recipient", "recipient"])
        expected = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply(self.step, second)
        self.assertEqual(self.record, expected)

    def test_candidate_or_evidence_drift(self):
        with self.assertRaises(ValueError):
            self.apply(dict(self.step, readings=["ur-{d}dumu-zi", "szu ba-ti"]))
        self.q["alternatives"]["options"][1]["assignments"].pop(0)
        with self.assertRaises(ValueError):
            self.apply(self.step)
        self.assertEqual(self.parties[0]["role"], "recipient")
