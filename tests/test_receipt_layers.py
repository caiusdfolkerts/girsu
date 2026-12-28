from copy import deepcopy
from unittest import TestCase

from maintenance import receipt_layers as layers
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ReceiptLayerTests(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Test\n1. 1(disz) gin2 ku3\n2. sze-bi 2(asz) gur\n3. ba-zi szu ba-ti\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        silver, grain = b.anchor(2, 0, 3), b.anchor(3, 0, 3)
        taking, name, verb = b.anchor(4, 0, 3), b.anchor(4, 0, 1), b.anchor(4, 1, 3)
        self.r = r = b.record
        r["mentions"].append(dict(id="party", kind="person", part_id="tablet",
                                  literal="ba-zi", search_form="ba-zi", evidence=[name]))
        targets = []
        for i, (material, ev) in enumerate([("barley", grain), ("silver", silver)], 1):
            item = b.item(material, [ev])
            m = dict(id=f"m{i}", subject_ref=item["id"], function="amount")
            action = dict(id=f"a{i}", type="receipt", state="source_asserts_completed", evidence=[verb])
            person = dict(id=f"p{i}", role="recipient", ref="party", evidence=[taking])
            r["entries"].append(dict(id=f"e{i}", kind="group", evidence=[ev], part_id="tablet",
                                     items=[item], measurements=[m], participants=[person], action=action))
            targets.append(dict(record_id=m["id"], field="/function"))
        r["relations"].append(dict(id="rel", type="unclassified", subject_id="e2",
                                   native_label="sze-bi", scope_refs=["e1"], evidence=[grain]))
        q = b.qualify(targets, "well_supported", ["permitted_use"],
                      "Distinguish received silver, its grain counterpart and balance.", [silver, grain])
        self.step = dict(claim=q, actor="party", links=["p1", "p2"], mode="silver", relation="rel",
                         reason="The silver alone is received. The grain states its equivalent.")
        self.pin()

    def pin(self):
        self.step["pin"] = layers.binding(self.r, local_index(self.r), self.step)

    def reject(self, plan=None, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            layers.repair(self.r, plan or [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_receipt_applies_to_silver(self):
        old = deepcopy(self.r)
        layers.repair(self.r, [self.step], self.raw)
        self.reject()
        ix = local_index(self.r)
        self.assertEqual(ix["a1"], dict(id="a1", type="reference", state="stated",
                                        evidence=ix["e1"]["evidence"]))
        self.assertEqual(ix["p1"]["role"], "associated_person")
        self.assertEqual(ix["p1"]["ref"], "party")
        self.assertEqual(ix["e2"], old["entries"][1])
        self.assertEqual(self.r["relations"], old["relations"])
        self.assertEqual(self.r["mentions"], old["mentions"])

    def test_stale_plan_or_witness(self):
        self.reject([self.step, self.step])
        self.reject(raw=self.raw.replace(b"sze-bi", b"sze   "))
        self.step["reason"] = "Changed."
        self.reject()

    def test_unrelated_or_disputed_equivalence(self):
        self.r["relations"][0]["scope_refs"] = ["e2"]
        self.pin()
        self.reject()
        self.r["relations"][0]["scope_refs"] = ["e1"]
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.reject()

    def test_mismatched_party_and_material(self):
        ix = local_index(self.r)
        ix["p1"]["ref"] = None
        self.pin()
        self.reject()
        ix["p1"]["ref"] = "party"
        ix["e1"]["items"][0]["type_id"] = "beer"
        self.pin()
        self.reject()

    def test_incomplete_or_reversed_links(self):
        self.step["links"].reverse()
        self.pin()
        self.reject()
        self.step["links"].pop()
        self.pin()
        self.reject()

    def test_workforce_scope_does_not_remove_local_roles(self):
        ix = local_index(self.r)
        self.r["entries"].reverse()
        index_row = ix["e2"]
        index_row["items"][0]["type_id"] = "personnel"
        index_row["measurements"].append(dict(id="rate", subject_ref=ix["m1"]["subject_ref"],
                                               function="rate"))
        ix["a2"].update(type="reference", state="stated")
        self.step.update(mode="workforce", links=["p2", "p1"], reason="One grain receipt.")
        self.pin()
        entries = deepcopy(self.r["entries"])
        layers.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["entries"], entries)
        self.assertEqual(self.r["qualifications"][-1]["targets"],
                         [dict(record_id=p, field="/role") for p in self.step["links"]])
        self.reject()
