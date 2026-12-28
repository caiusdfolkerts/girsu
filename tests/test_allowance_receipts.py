from copy import deepcopy
from unittest import TestCase

from maintenance import allowance_receipts as receipts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class AllowanceReceiptTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Test\n1. 2(disz) gurusz 1(ban2) sze lugal-ta\n"
                    b"2. 4(disz) gurusz 1(ban2) sze lugal-ta\n3. ba-zi szu ba-ti\n")
        b = RecordBuilder("P999999", self.raw, document_type="account")
        self.r = r = b.record
        name, verb = b.anchor(4, 0, 1), b.anchor(4, 1, 3)
        r["mentions"].append(dict(id="party", kind="person", part_id="tablet",
                                  literal="ba-zi", search_form="ba-zi", evidence=[name]))
        refs = [name, verb]
        for i in [1, 2]:
            ev = b.anchor(i + 1, 0, 5)
            refs.append(ev)
            pop = b.item("personnel", [b.anchor(i + 1, 1, 2)])
            grain = b.item("barley", [b.anchor(i + 1, 3, 4)])
            amt = dict(id=f"m{i}", subject_ref=pop["id"], function="amount", evidence=[ev],
                       expression=dict(rule="entity_count"),
                       adopted=dict(dimension="count", components={"count": str(i * 2)}))
            rate = dict(id=f"rate{i}", subject_ref=grain["id"], function="rate",
                        adopted=dict(population_ref=pop["id"], denominator=dict(components={"count": "1"})))
            act = dict(id=f"a{i}", type="receipt", state="source_asserts_completed", evidence=[verb])
            link = dict(id=f"p{i}", role="recipient", ref="party", evidence=[name])
            r["entries"].append(dict(id=f"e{i}", kind="detail", evidence=[ev], part_id="tablet",
                                     items=[pop, grain], measurements=[amt, rate],
                                     participants=[link], action=act))
        q = b.qualify([dict(record_id="a1", field="/type")], "well_supported", ["meaning"],
                      "One grain receipt. No delivery of workers follows.", refs)
        self.step = dict(claim=q, actor="party", links=["p1", "p2"], mode="grain", line=4,
                         reason="The populations set the basis for the grain.", counts=["m1", "m2"])
        self.pin()

    def pin(self):
        self.step["pin"] = receipts.binding(self.r, local_index(self.r), self.step)

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            receipts.repair(self.r, plan if plan is not None else [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_receipt_limits_preserve_values(self):
        old = deepcopy(self.r)
        receipts.repair(self.r, [self.step], self.raw)
        self.reject()
        for key in ("entries", "relations", "mentions", "document"):
            self.assertEqual(self.r[key], old[key])
        self.assertEqual(self.r["qualifications"][:-1], old["qualifications"])
        q = self.r["qualifications"][-1]
        self.assertEqual(q["impact"], ["permitted_use"])
        self.assertEqual({(t["record_id"], t["field"]) for t in q["targets"]},
                         {("m1", "/adopted"), ("m2", "/adopted"), ("p1", "/role"),
                          ("p2", "/role"), ("a1", "/state"), ("a2", "/state"), ("a2", "/type")})

    def test_changed_receipt_or_plan(self):
        self.reject([])
        self.reject([self.step, self.step])
        self.reject(raw=self.raw.replace(b"ba-ti", b"ba-zi"))
        self.step["reason"] = "Changed."
        self.reject()

    def test_incomplete_scope(self):
        self.step["counts"].pop()
        self.pin()
        self.reject()
        self.step["counts"].append("m2")
        self.step["links"].reverse()
        self.pin()
        self.reject()

    def test_changed_party_or_population(self):
        ix = local_index(self.r)
        ix["p2"]["role"] = "associated_person"
        self.pin()
        self.reject()
        ix["p2"]["role"] = "recipient"
        ix["rate1"]["adopted"]["population_ref"] = ix["m2"]["subject_ref"]
        self.pin()
        self.reject()

    def test_competing_interpretation(self):
        ix = local_index(self.r)
        ix["a2"]["state"] = "stated"
        self.pin()
        self.reject()
        ix["a2"]["state"] = "source_asserts_completed"
        ix[self.step["claim"]]["support"] = "ambiguous"
        self.pin()
        self.reject()
