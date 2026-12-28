"""Native attributions preserve prior roles and unresolved child endpoints."""
from copy import deepcopy
from unittest import TestCase

from maintenance import clauses
from maintenance.author import RecordBuilder


class ClauseTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. a-tu ama# ba-zi\n2. a-tu ba-zi-ra bi2-in#-[du11]\n"
        b = RecordBuilder("P999998", self.raw)
        family = b.anchor(2, 0, 3)
        speech = b.anchor(3, 0, 3)
        mother = b.mention("person", [b.anchor(2, 0, 1)], "tablet", "a-tu")
        child = b.mention("person", [b.anchor(2, 2, 3)], "tablet", "ba-zi")
        speaker = b.mention("person", [b.anchor(3, 0, 1)], "tablet", "a-tu")
        other = b.mention("person", [b.anchor(3, 1, 2)], "tablet", "ba-zi-ra")
        self.record = b.record
        self.edge = dict(id="r", type="child_of", subject_id=child, object_id=mother,
                         evidence=[family])
        self.record["relations"].append(self.edge)
        self.record["entries"].extend([
            dict(id="e1", part_id="tablet", evidence=[family],
                 participants=[dict(id="p1", ref=mother, role="associated_person", evidence=[family])]),
            dict(id="e2", part_id="tablet", evidence=[speech],
                 participants=[dict(id="p2", ref=speaker, role="document_party", evidence=[speech])])])
        self.mother = dict(parentage="r", mother=mother, child=child, name="a-tu", line=2,
                           label="ama#", anchor=family, evidence=[family], scope=["e1"],
                           reason="Explicit maternal designation.")
        self.speaker = dict(entry="e2", speaker=speaker, recipient=other, name="a-tu", link="p2",
                            line=3, label="bi2-in#-[du11]", anchor=speech,
                            evidence=[*b.record["mentions"][2]["evidence"], speech,
                                      *b.record["mentions"][3]["evidence"]],
                            marks=["restored", "damaged"], reason="Reported statement.")

    def test_scoped_attributions_preserve_prior_claims(self):
        before = deepcopy(self.record)
        maternal, = clauses.mothers(self.record, [self.mother], self.raw)
        speech, = clauses.speakers(self.record, [self.speaker], self.raw)
        edge, mother, speaker = self.record["relations"]
        self.assertEqual(edge, before["relations"][0])
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(mother["subject_id"], edge["object_id"])
        self.assertEqual(mother["object_id"], edge["subject_id"])
        self.assertEqual(speaker["subject_id"], self.speaker["speaker"])
        self.assertEqual(speaker["object_id"], self.speaker["recipient"])
        for rel, edit, step, q, marks in zip(
                [mother, speaker], [maternal, speech], [self.mother, self.speaker],
                self.record["qualifications"], [["damaged"], ["restored", "damaged"]], strict=True):
            self.assertEqual(rel["id"], edit["id"])
            self.assertEqual(q["id"], "q_" + rel["id"])
            self.assertEqual(rel["evidence"], step["evidence"])
            self.assertEqual(rel["native_label"], step["label"])
            self.assertEqual(q["reading_marks"], [
                dict(evidence_ref=step["anchor"], condition=mark) for mark in marks])
        self.assertEqual(mother["scope_refs"], ["e1"])
        self.assertEqual(speaker["scope_refs"], ["e2"])

    def test_held_child_keeps_only_mother_attribute(self):
        self.edge["subject_id"] = self.mother["child"] = None
        with self.assertRaises(ValueError):
            clauses.mothers(self.record, [self.mother], self.raw)
        hold = dict(id="hold", support="unresolved",
                    targets=[dict(record_id="r", field="/subject_id")])
        self.record["qualifications"].append(hold)
        clauses.mothers(self.record, [self.mother], self.raw)
        rel = self.record["relations"][-1]
        self.assertNotIn("object_id", rel)
        self.assertEqual(rel["value"], dict(code="unclassified", native_term="ama#"))
        self.assertIsNone(self.edge["subject_id"])
        self.assertEqual(self.record["qualifications"][0], hold)

    def test_reject_changed_scope_evidence_and_unmarked_speech(self):
        cases = [
            (clauses.mothers, self.mother, dict(scope=["e2"])),
            (clauses.mothers, self.mother, dict(child=None)),
            (clauses.mothers, self.mother, dict(label="ama")),
            (clauses.speakers, self.speaker, dict(link="p1")),
            (clauses.speakers, self.speaker, dict(marks=["restored"])),
            (clauses.speakers, self.speaker, dict(recipient=self.speaker["speaker"])),
            (clauses.speakers, self.speaker, dict(line=2)),
        ]
        for apply, step, change in cases:
            with self.subTest(change=change), self.assertRaises(ValueError):
                apply(self.record, [dict(step, **change)], self.raw)
        with self.assertRaises(ValueError):
            clauses.speakers(self.record, [self.speaker], self.raw.replace(b"du11", b"du12"))
        self.assertEqual(self.record["relations"], [self.edge])
        self.assertEqual(self.record["qualifications"], [])

    def test_reject_disputed_party_and_partial_replay(self):
        hold = dict(id="hold", support="ambiguous", targets=[dict(record_id="p2", field="/role")])
        self.record["qualifications"].append(hold)
        with self.assertRaises(ValueError):
            clauses.speakers(self.record, [self.speaker], self.raw)
        self.record["qualifications"].clear()
        invalid = dict(self.speaker, entry="e1")
        with self.assertRaises(ValueError):
            clauses.speakers(self.record, [self.speaker, invalid], self.raw)
        self.assertEqual(self.record["relations"], [self.edge])
        self.assertEqual(self.record["reasoning"], [])
