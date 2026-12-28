from copy import deepcopy
from unittest import TestCase

from maintenance import future_actions
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FutureActionsTest(TestCase):
    def fixture(self, document=False):
        words = "kiszib3-bi tum3-dam" if document else "szu ba-ti <su>-su-dam"
        self.raw = f"&P999999 = Example\n1. 1(asz) sze gur\n2. {words}\n".encode()
        b = RecordBuilder("P999999", self.raw)
        head = b.anchor(3, 0, len(words.split()))
        mark = head if document else b.anchor(3, 2, 3)
        self.r = r = b.record
        self.entry = dict(id="posting", part_id="tablet", kind="detail", evidence=[head])
        if document:
            self.entry["action"] = dict(id="act", type="other", native_label=words, state="stated",
                                         evidence=[head])
        else:
            amount = b.anchor(2, 0, 3)
            self.entry.update(action=dict(id="act", type="receipt", state="source_asserts_completed",
                                          evidence=[b.anchor(3, 0, 2)]),
                              measurements=[dict(id="amount", function="amount", evidence=[amount])])
        r["entries"].append(self.entry)
        self.rel = dict(id="rel", subject_id="posting", type="unclassified", evidence=[mark],
                        native_label=words if document else "<su>-su-dam")
        self.rel["value"] = dict(code="unclassified", native_term=self.rel["native_label"])
        r["relations"].append(self.rel)
        q = b.qualify([dict(record_id="rel", field="/value")], "well_supported", ["meaning"],
                      "Future stage on this posting.", [head])
        self.step = dict(entry="posting", family="document" if document else "repayment",
                         claim=q, line=3, words=words, evidence=[mark], relation="rel",
                         separate=not document, reason="Keep the prospective clause separate.")

    def apply(self):
        self.step["pin"] = future_actions.binding(self.r["document"], local_index(self.r), self.step)
        return future_actions.repair(self.r, [self.step], self.raw)

    def test_receipt_and_supplied_return(self):
        self.fixture()
        old = deepcopy(self.entry)
        edit, = self.apply()
        self.assertEqual(self.entry, old)
        new = self.r["entries"][-1]
        self.assertEqual(new["action"]["type"], "return")
        self.assertEqual(new["action"]["state"], "owed")
        self.assertEqual(new["action"]["evidence"], self.rel["evidence"])
        self.assertEqual(self.rel["scope_refs"], ["posting", edit["added"]])
        self.assertNotIn("measurements", new)
        self.assertNotIn("dates", new)
        with self.assertRaises(ValueError):
            self.apply()

    def test_document_uses_existing_action(self):
        self.fixture(document=True)
        old = deepcopy(self.rel)
        self.apply()
        self.assertEqual(len(self.r["entries"]), 1)
        self.assertEqual(self.entry["action"], dict(id="act", type="document_requirement",
                         state="intended", evidence=old["evidence"]))
        self.assertEqual(self.rel, old)

    def test_rebound_competing_or_unassessed_readings(self):
        self.fixture()
        self.r["entries"].append(dict(id="other", action=dict(id="act2", state="owed",
                type="return", evidence=self.rel["evidence"])))
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()

    def test_not_a_grain_or_document_trigger_from_the_ending(self):
        self.fixture(document=True)
        self.step["family"] = "bringing"
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.step["separate"] = False
        with self.assertRaises(ValueError):
            self.apply()
