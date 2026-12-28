from copy import deepcopy
from unittest import TestCase

from maintenance import repayment_clauses
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RepaymentTests(TestCase):
    def fixture(self, label="su-su-dam", state="owed"):
        self.raw = f"&P999999 = Sample\n1. szu ba-ti\n2. {label}\n".encode()
        b = self.author = RecordBuilder("P999999", self.raw)
        head, cue = b.anchor(2, 0, 2), b.anchor(3, 0, 1)
        self.r = r = b.record
        self.first = dict(id="first", kind="detail", part_id="tablet", evidence=[head],
                          action=dict(id="receive", type="receipt", state="source_asserts_completed",
                                      evidence=[head]))
        self.e = dict(id="row", kind="detail", part_id="tablet", evidence=[cue])
        if state:
            self.e["action"] = dict(id="settle", type="other", state=state,
                                    evidence=[cue], native_label=label)
        r["entries"].extend([self.first, self.e])
        self.rel = dict(id="word", subject_id="row", type="unclassified", native_label=label,
                        value=dict(code="unclassified", native_term=label), evidence=[cue])
        r["relations"].append(self.rel)
        q = b.qualify([dict(record_id="word", field="/value")], "well_supported", ["meaning"],
                      "The return is due.", [cue])
        self.step = dict(entry="row", basis=q, marker=cue, line=3, wording=label, reason="Repayment due.")
        if state is None:
            self.step["relation"] = "word"

    def apply(self):
        self.step["pin"] = repayment_clauses.binding(local_index(self.r), self.step)
        return repayment_clauses.repair(self.r, [self.step], self.raw)

    def test_return_preserves_receipt(self):
        self.fixture()
        self.step["receipt"] = "first"
        old = deepcopy(self.first)
        self.apply()
        self.assertEqual(self.first, old)
        self.assertEqual(self.e["action"]["type"], "return")
        self.assertEqual(self.e["action"]["state"], "owed")
        self.assertNotIn("native_label", self.e["action"])
        self.assertNotIn("measurements", self.e)
        with self.assertRaises(ValueError):
            repayment_clauses.repair(self.r, [self.step], self.raw)

    def test_named_posting_requires_amount_and_local_party(self):
        self.fixture(state="stated")
        self.step["named_return"] = True
        with self.assertRaises(ValueError):
            self.apply()
        self.r["mentions"].append(dict(id="party", kind="person"))
        self.e["participants"] = [dict(id="link", role="unclassified", ref="party")]
        self.e["measurements"] = [dict(id="amount", function="amount")]
        self.apply()
        self.assertEqual(self.e["action"]["type"], "return")
        self.assertEqual(self.e["action"]["state"], "owed")

    def test_existing_isolated_clause_only(self):
        self.fixture(state=None)
        prior = deepcopy(self.rel)
        edit, = self.apply()
        self.assertIsNone(edit["prior"])
        self.assertEqual(self.e["action"]["type"], "obligation")
        self.assertEqual(self.e["action"]["state"], "owed")
        self.assertEqual(self.rel, prior)
        self.assertNotIn("participants", self.e)

    def test_intention_and_prior_claim(self):
        self.fixture(state="intended")
        self.apply()
        self.assertEqual(self.e["action"]["state"], "intended")
        self.fixture()
        self.author.qualify([dict(record_id="settle", field="/type")], "well_supported",
                            ["meaning"], "Earlier decision.", self.e["evidence"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_damaged_or_duplicate_clause(self):
        self.fixture("[su]-su-dam")
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.first["action"].update(type="return", state="owed", evidence=self.e["evidence"])
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)
