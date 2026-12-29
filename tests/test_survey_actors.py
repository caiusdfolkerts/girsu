from copy import deepcopy
from unittest import TestCase

from maintenance import survey_actors
from maintenance.author import RecordBuilder


class SurveyActorTests(TestCase):
    def setUp(self):
        self.raw = (b"&P102535 = fixture\n#atf: lang sux\n@tablet\n@reverse\n"
                    b"1. ki-ag2 u3 ur-{d}szul-pa-e3-ke4\n2. ib2-gid2\n3. giri3 ur-nigar\n")
        b = RecordBuilder("P102535", self.raw, document_type="account")
        self.r = r = b.record
        for line, k, start, stop in ((5, "a", 0, 3), (6, "v", 0, 1), (7, "g", 0, 2),
                                     (5, "n1", 0, 1), (5, "n2", 2, 3)):
            b.add("evidence", dict(id=k, spans=[dict(line=line, token_start=start, token_end=stop)]))
        for i, word in enumerate(("ki-ag2", "ur-{d}szul-pa-e3-ke4"), 1):
            b.add("mentions", dict(id=f"m{i}", kind="person", literal=word, search_form=word,
                                    evidence=[f"n{i}"], part_id="part1"))
        b.add("entries", dict(id="e1", kind="group", part_id="part1",
              action=dict(id="act", type="other", native_label="ib2-gid2",
                          state="source_asserts_completed", evidence=["v"]),
              participants=[dict(id="p1", ref="m1", role="document_party", evidence=["a"]),
                            dict(id="p2", ref="m2", role="document_party", evidence=["a", "v"]),
                            dict(id="p3", ref="m3", role="intermediary", evidence=["g"])]))
        self.step = dict(start=5, line=6, entry="e1", predicate="ib2-gid2", type="other",
                         state="source_asserts_completed", actors=["m1", "m2"], anchor="v",
                         words=[["ki-ag2", "u3", "ur-{d}szul-pa-e3-ke4"], ["ib2-gid2"]],
                         prior="document_party", links=["p1", "p2"], evidence=["a", "v", "g"],
                         premises=[], reuse=None, reason="Both named parties measure the fields.")
        self.step["pin"] = survey_actors._pin(r, self.step)
        self.e = r["entries"][0]

    def reject(self, repin=True):
        if repin:
            self.step["pin"] = survey_actors._pin(self.r, self.step)
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            survey_actors.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, before)

    def test_only_measurers_gain_native_role(self):
        expected = deepcopy(self.e)
        for p in expected["participants"][:2]:
            p.update(role="unclassified", native_label="ib2-gid2", evidence=["a", "v"])
        results = survey_actors.repair(self.r, [self.step], self.raw)
        self.assertEqual([z["id"] for z in results], ["p1", "p2"])
        self.assertEqual(self.e, expected)
        self.assertEqual(self.r["qualifications"][-1]["targets"],
                         [dict(record_id=k, field="/role") for k in ("p1", "p2")])
        self.reject()

    def test_already_assessed_pair(self):
        b = RecordBuilder._for_edit(self.r, self.raw)
        q = b.qualify([dict(record_id=k, field="/role") for k in ("p1", "p2")],
                      "well_supported", ["meaning"], "Two measurers.", ["a", "v", "g"])
        self.step.update(premises=[q], reuse=q, reason="")
        self.step["pin"] = survey_actors._pin(self.r, self.step)
        before = deepcopy(self.r["qualifications"])
        result = survey_actors.repair(self.r, [self.step], self.raw)
        self.assertEqual([ev["assessment"] for ev in result], [q, q])
        self.assertEqual(self.r["qualifications"], before)

    def test_intermediary_instead_of_measurer(self):
        self.step["links"][1] = "p3"
        self.reject()

    def test_different_name_evidence(self):
        self.e["participants"][0]["evidence"] = ["g"]
        self.reject()

    def test_partial_pair(self):
        self.step["actors"].pop()
        self.step["links"].pop()
        self.reject()

    def test_held_role(self):
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="p2", field="/role")]))
        self.reject()

    def test_held_actor_assignment(self):
        assignment = dict(target=dict(record_id="p1", field="/ref"), value="m3")
        self.r["qualifications"].append(dict(id="q1", support="ambiguous", targets=[],
            alternatives=dict(options=[dict(assignments=[assignment])])))
        self.reject()

    def test_no_prospective_survey(self):
        self.e["action"]["state"] = self.step["state"] = "intended"
        self.reject()

    def test_evidence_from_another_line(self):
        self.e["action"]["evidence"] = ["g"]
        self.step["anchor"] = "g"
        self.reject()

    def test_original_drift(self):
        self.raw = self.raw.replace(b"ib2-gid2", b"ib2-[gid2]")
        self.reject()

    def test_decision_drift(self):
        self.step["reason"] = "Another interpretation"
        self.reject(False)
