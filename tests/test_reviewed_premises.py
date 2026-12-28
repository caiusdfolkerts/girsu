from copy import deepcopy
from unittest import TestCase

from maintenance import reviewed_premises as premises
from maintenance.author import RecordBuilder
from maintenance.validator import _witness, local_index


class ReviewedPremisesTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(barig) ur-mes\n2. 1(barig) [...] \n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.claims = self.record["qualifications"]
        self.reasons = self.record["reasoning"]
        self.anchors = [b.anchor(2, 0, 2), b.anchor(3, 0, 2)]
        self.plan = []
        for j, anchor in enumerate(self.anchors):
            item = dict(id=f"item{j}", type_id=None, designation=None, native_term_id=None)
            self.record["entries"].append(dict(id=f"entry{j}", items=[item], evidence=[anchor]))
            target = dict(record_id=item["id"], field="/type_id")
            claim = dict(id=f"claim{j}", support="well_supported", targets=[target],
                         impact=["meaning"], reasoning_ref=f"note{j}")
            hold = dict(id=f"hold{j}", support="unresolved", targets=[target],
                        impact=["meaning"], null_reason="not_written", reasoning_ref=f"why{j}")
            self.claims.extend([claim, hold])
            self.reasons.extend([
                dict(id=f"note{j}", text="The opening establishes barley.",
                     evidence_refs=[anchor], premise_refs=[]),
                dict(id=f"why{j}", text="No material is specified.",
                     evidence_refs=[anchor], premise_refs=[]),
            ])
        for j in range(2):
            self.plan.append(self.step(f"claim{j}", f"hold{j}"))

    def step(self, key, hold):
        index = local_index(self.record)
        literals, _ = _witness(self.record["document"], self.raw)
        context = [self.anchors[1]]
        return dict(claim=key, hold=hold, context=context,
                    binding=premises._binding(self.record, index, index[key], literals, context),
                    text="The barig posting gives no material identification.")

    def apply(self):
        return premises.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_withdraw_exact_claim_and_preserve_hold_and_evidence(self):
        before = deepcopy(self.record)
        changes = self.apply()
        self.assertEqual([e["id"] for e in changes], ["claim0", "claim1"])
        self.assertEqual(self.claims, before["qualifications"][1::2])
        self.assertEqual(self.reasons[0]["evidence_refs"], self.anchors)
        self.assertEqual(self.reasons[1]["evidence_refs"], self.anchors[1:])
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["document"], before["document"])
        for edit in changes:
            self.assertEqual(edit["withdrawn"]["qualification"],
                             before["qualifications"][edit["withdrawn"]["qualification_index"]])
            self.assertEqual(edit["withdrawn"]["reason"],
                             before["reasoning"][edit["withdrawn"]["reason_index"]])

    def test_standalone_hold_is_reworded_in_place(self):
        self.claims.pop(0)
        self.reasons.pop(0)
        self.plan = [self.step("hold0", None)]
        before = deepcopy(self.record)
        edit, = self.apply()
        self.assertNotIn("withdrawn", edit)
        self.assertEqual(self.claims, before["qualifications"])
        self.assertEqual(self.reasons[0], edit["after"])
        self.assertEqual(self.reasons[1:], before["reasoning"][1:])

    def test_reject_target_reason_hold_and_evidence_drift(self):
        for label in ("target", "claim", "hold", "span", "context", "original"):
            with self.subTest(label=label):
                self.setUp()
                if label == "target":
                    self.record["entries"][1]["items"][0]["type_id"] = "barley"
                elif label == "claim":
                    self.reasons[2]["text"] += " Revised."
                elif label == "hold":
                    self.claims[3]["null_reason"] = "unreadable"
                elif label == "span":
                    local_index(self.record)[self.anchors[1]]["spans"][0]["token_end"] = 1
                elif label == "context":
                    self.plan[1]["context"] = []
                else:
                    self.raw = self.raw.replace(b"ur-mes", b"ur-dam")
                self.rejected()

    def test_reject_uncovered_or_shared_claim_even_with_new_binding(self):
        self.claims[3]["targets"] = [dict(record_id="item0", field="/type_id")]
        self.plan[1] = self.step("claim1", "hold1")
        self.rejected()
        self.setUp()
        self.claims[3]["reasoning_ref"] = "note1"
        self.plan[1] = self.step("claim1", "hold1")
        self.rejected()

    def test_preserve_protected_premises_and_alternatives(self):
        self.reasons[2]["premise_refs"] = ["premise"]
        self.plan[1] = self.step("claim1", "hold1")
        self.rejected()
        self.setUp()
        self.claims[3]["alternatives"] = dict(exhaustive=False, options=[])
        self.plan[1] = self.step("claim1", "hold1")
        self.rejected()

    def test_duplicate_or_empty_explanation_is_rejected(self):
        self.plan[1]["text"] = " "
        self.rejected()
        self.plan = [self.plan[0], self.plan[0]]
        self.rejected()
