from copy import deepcopy
from unittest import TestCase

from maintenance import registered_balances as rb
from maintenance.author import RecordBuilder


class RegisteredBalances(TestCase):
    def make(self, cue="la2-ia3", closing=False):
        self.raw = f"&P999998 = Example\n1. {cue} 1(disz) ansze\n2. la2-ia3-am3\n".encode()
        b = RecordBuilder("P999998", self.raw)
        ev, head, number = b.anchor(2, 0, 3), b.anchor(2, 0, 1), b.anchor(2, 1, 2)
        if closing:
            head = b.anchor(3, 0, 1)
        self.r = b.record
        self.m = dict(id="m1", function="amount", subject_ref="item1", evidence=[ev],
                      adopted=dict(components={"count": "1"}, dimension="count", standard_ref=None),
                      expression=dict(id="expr1", rule="entity_count", terms=[
                          dict(id="term1", op="add", number="1", unit=None, evidence=[number])]))
        self.e = dict(id="e1", part_id="part1", kind="detail", evidence=[ev], measurements=[self.m])
        self.r["entries"].append(self.e)
        word = "la2-ia3-am3" if closing else cue
        self.z = dict(id="rel1", type="unclassified", native_label=word, subject_id="e1",
                      evidence=[head], value=dict(code="unclassified", native_term=word))
        self.r["relations"].append(self.z)
        b.qualify([dict(record_id="rel1", field="/value")], "well_supported",
                  ["meaning"], "Local livestock balance.", [head, ev])
        self.step = dict(source="P999998", rows=[["e1", "m1", "rel1", 2, cue]], basis=["q1"],
                         text="The opening marker separates this account position from stock.")

    def pin(self):
        return [dict(self.step, pin=rb.binding(self.r, self.step))]

    def reject(self, plan):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            rb.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, prior)

    def test_marker_direction_never_changes_sign_or_adds_an_equation(self):
        for cue, closing in [("la2-ia3", False), ("diri", False), ("la2-ia3", True)]:
            self.make(cue, closing)
            plan = self.pin()
            prior = deepcopy(self.r)
            rb.repair(self.r, plan, self.raw)
            self.assertEqual(self.e["kind"], "balance")
            self.assertEqual(self.r["entries"], [dict(prior["entries"][0], kind="balance")])
            self.assertEqual(self.r["relations"], prior["relations"])
            self.assertEqual(self.r["qualifications"][-1]["targets"],
                             [dict(record_id="e1", field="/kind")])
            self.reject(plan)

    def test_independent_action_and_recap_guards(self):
        self.make()
        self.e["action"] = dict(type="receipt", state="source_asserts_completed", id="a1")
        self.reject(self.pin())
        self.make()
        self.e["kind"] = "total"
        self.reject(self.pin())
        self.make()
        self.m["function"] = "rate"
        self.reject(self.pin())

    def test_other_heading_or_detached_marker(self):
        self.make("gub-ba")
        self.reject(self.pin())
        self.make("diri", True)
        self.reject(self.pin())
        self.make()
        self.z["subject_id"] = "e2"
        self.reject(self.pin())

    def test_held_basis_or_changed_quantity(self):
        self.make()
        self.r["qualifications"][0]["support"] = "unresolved"
        self.reject(self.pin())
        self.make()
        plan = self.pin()
        self.m["adopted"]["components"]["count"] = "2"
        self.reject(plan)

    def test_existing_balance_subject_and_distinct_account(self):
        self.make()
        self.e["kind"] = self.step["prior"] = "group"
        self.e["action"] = dict(id="a1", type="reference", state="stated",
                                evidence=self.e["evidence"])
        self.z.clear()
        self.z.update(id="rel1", type="balance_of", subject_id="e1", object_id="e2",
                      evidence=self.e["evidence"])
        self.r["entries"].append(dict(id="e2", kind="group", part_id="part1"))
        self.r["qualifications"][0]["targets"][0]["field"] = "/type"
        self.z["object_id"] = "e1"
        self.reject(self.pin())
        self.z["object_id"] = "e2"
        self.e["membership"] = dict(id="members1")
        self.reject(self.pin())
        del self.e["membership"]
        prior = deepcopy(self.z)
        rb.repair(self.r, self.pin(), self.raw)
        self.assertEqual(self.e["kind"], "balance")
        self.assertEqual(prior, self.z)
