"""One documentary action per reviewed finite verb, with no transfer inference."""

from copy import deepcopy
from unittest import TestCase

from maintenance import sealing
from maintenance.storage import digest
from maintenance.validator import local_index


class SealingTests(TestCase):
    def setUp(self):
        evidence = [dict(id=k, spans=[dict(line=n, token_start=i, token_end=j)])
                    for k, n, i, j in [("pn", 3, 1, 2), ("all", 3, 0, 3),
                                       ("year", 4, 0, 2), ("receipt", 2, 0, 2)]]
        self.link = dict(id="p", role="unclassified", native_label="kiszib3",
                         ref="m", evidence=["all"])
        self.e = dict(id="entry1", kind="detail", part_id="tablet", participants=[self.link],
                      action=dict(id="action1", type="receipt", state="source_asserts_completed",
                                  evidence=["receipt"]),
                      dates=[dict(id="link1", ref="d", role="document_date", evidence=["year"])])
        self.doc = dict(source_id="P123456", evidence=evidence,
                        dates=[dict(id="d", kind="calendar", evidence=["year"])],
                        parts=[dict(id="tablet", kind="tablet", parent_id=None,
                                    line_ranges=[dict(start=2, end=5)])])
        self.r = dict(document=self.doc, entries=[self.e], relations=[], qualifications=[],
                      reasoning=[], mentions=[dict(id="m", kind="person", part_id="tablet",
                                                   literal="ba-zi", evidence=["pn"])])
        self.step = dict(start=3, line=3, words=["kiszib3 ba-zi ib2-ra"], mention="m",
                         host=None, prior=None, date="d", notes=[],
                         links=[["entry1", "p", "unclassified", "kiszib3"]],
                         text="Ba-zi is named on the seal in the explicit sealing clause.")

    def apply(self, clause="kiszib3 ba-zi ib2-ra"):
        original = f"&P123456 = Test\n1. szu ba-ti\n2. {clause}\n3. mu x\n".encode()
        self.doc["source_version"] = dict(sha256=digest(original), bytes=len(original))
        return sealing.repair(self.r, [self.step], original)

    def test_receipt_and_impression_are_distinct(self):
        receipt = deepcopy(self.e["action"])
        change, = self.apply()
        self.assertEqual(self.e["action"], receipt)
        self.assertEqual(self.link["role"], "document_party")
        self.assertNotIn("native_label", self.link)
        entry = self.r["entries"][1]
        self.assertEqual(entry["id"], change["id"])
        self.assertNotIn("measurements", entry)
        self.assertEqual(entry["participants"][0]["ref"], "m")
        self.assertEqual(entry["participants"][0]["role"], "document_party")
        self.assertEqual(entry["dates"][0]["role"], "document_date")
        self.assertEqual(entry["action"]["native_label"], "kiszib3\nib2-ra")
        self.assertEqual(entry["action"]["state"], "source_asserts_completed")
        marker, = self.r["relations"]
        self.assertEqual(marker["scope_refs"], ["entry1", entry["id"]])
        self.assertEqual(marker["subject_id"], "m")
        with self.assertRaises(ValueError):
            self.apply()

    def test_existing_statement_keeps_identity_and_other_party(self):
        action = dict(id="a", type="other", native_label="ib2-ra", state="stated",
                      evidence=["all"])
        self.e["action"] = action
        self.step.update(host="entry1", prior=deepcopy(action))
        self.e["participants"].append(dict(id="p2", role="beneficiary", ref="m2"))
        self.apply()
        self.assertEqual(action["state"], "source_asserts_completed")
        self.assertEqual(len(self.r["entries"]), 1)
        self.assertEqual(self.e["participants"][1]["role"], "beneficiary")

    def test_missing_held_required_or_restored_verb(self):
        for clause in ("kiszib3 ba-zi", "kiszib3 ba-zi tum3-dam", "kiszib3 ba-zi [ib2-ra]",
                       "kiszib3 ba-zi nu-ra", "kiszib3 ur-mes ib2-ra"):
            with self.subTest(clause=clause), self.assertRaises(ValueError):
                self.step["words"] = [clause]
                self.apply(clause)
        self.step["words"] = ["kiszib3 ba-zi ib2-ra"]
        self.r["qualifications"].append(dict(id="q", support="ambiguous",
                                             targets=[dict(record_id="p", field="/role")]))
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.link["role"], "unclassified")

    def test_marked_verb_retains_dependency(self):
        clause = "kiszib3 ba-zi ib2#-ra"
        self.step["words"] = [clause]
        change, = self.apply(clause)
        index = local_index(self.r)
        q = index[change["assessment"]]
        mark, = q["reading_marks"]
        self.assertEqual(mark["condition"], "damaged")
        self.assertEqual(index[mark["evidence_ref"]]["spans"],
                         [dict(line=3, token_start=2, token_end=3)])

    def test_no_seal_legend_as_body_or_change_to_receipt(self):
        self.doc["parts"][0]["kind"] = "seal"
        with self.assertRaises(ValueError):
            self.apply()
        self.doc["parts"][0]["kind"] = "tablet"
        self.step.update(host="entry1", prior=deepcopy(self.e["action"]))
        with self.assertRaises(ValueError):
            self.apply()
