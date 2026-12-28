from copy import deepcopy
import unittest

from maintenance import seal_claims
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class SealClaimsTest(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. [kiszib3] a-tu\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = r = b.record
        ref = b.mention("person", [b.anchor(2, 1, 2)], "part1", "a-tu")
        cue = b.anchor(2, 0, 2)
        self.link = p = b.link(ref, "document_party", [cue])
        self.entry = dict(id="e1", part_id="part1", kind="detail", participants=[p], evidence=[cue])
        r["entries"].append(self.entry)
        self.rel = dict(id="rel1", type="unclassified", native_label="[kiszib3]",
                        subject_id=ref, object_id="e1", evidence=[cue])
        r["relations"].append(self.rel)
        qid = b.qualify([dict(record_id=p["id"], field="/ref")], "ambiguous", ["meaning"],
                        "Attribution depends on the restoration.", [cue])
        self.q = r["qualifications"][0]
        self.step = dict(actor=ref, claim=qid, line=2, links=[p["id"]], relation="rel1",
                         words=["[kiszib3]", "a-tu"])
        self.pin()

    def pin(self):
        self.step["pin"] = digest(encode([self.q, self.r["reasoning"][0]]))

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            seal_claims.repair(self.r, plan or [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_exact_role_only(self):
        expected = deepcopy(self.r)
        expected["qualifications"][0]["targets"].append(
            dict(record_id=self.link["id"], field="/role"))
        seal_claims.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, expected)
        self.reject()

    def test_wrong_occurrence_and_evidence(self):
        self.reject(raw=self.raw + b"\n")
        self.reject([dict(self.step, words=["kiszib3", "a-tu"])])
        self.rel["subject_id"] = "m2"
        self.reject()
        self.rel["subject_id"] = self.step["actor"]
        self.link["evidence"] = self.r["mentions"][0]["evidence"]
        self.reject()

    def test_existing_or_incompatible_claim(self):
        self.q["support"] = "well_supported"
        self.reject()
        self.pin()
        self.q["alternatives"] = dict(exhaustive=False, options=[])
        self.pin()
        self.reject()
        del self.q["alternatives"]
        self.q["targets"].append(dict(record_id="e1", field="/participants"))
        self.pin()
        self.reject()

    def test_participant_change_and_partial_failure(self):
        self.reject([self.step, self.step])
        self.reject([self.step, dict(self.step, claim="q2", links=[self.link["id"]])])
        self.entry["participants"].append(dict(self.link, id="link2", role="unclassified"))
        self.reject()
        self.entry["participants"].pop()
        self.link["role"] = "referenced_document_party"
        self.reject()
