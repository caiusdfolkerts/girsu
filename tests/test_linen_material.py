from copy import deepcopy
from unittest import TestCase

from maintenance import linen_material
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class LinenMaterialTests(TestCase):
    def fixture(self, label="gada du"):
        self.raw = f"&P999998 = Test\n1. 2(disz) {label}\n".encode()
        b = RecordBuilder("P999998", self.raw, document_type="account")
        end = len(label.split()) + 1
        ref = b.anchor(2, 0, end)
        item = b.item("textile", [b.anchor(2, 1, end)])
        m = b.quantity(item, [b.term([b.anchor(2, 0, 1)], "count")], [ref],
                       rule="entity_count", dimension="count", adopt=True)
        self.r = r = b.record
        r["entries"].append(dict(id="e", kind="detail", items=[item],
                                 measurements=[m], evidence=[ref], part_id="tablet"))
        q = b.qualify([dict(record_id=item["id"], field="/type_id")],
                      "well_supported", ["meaning"], "The linen article is counted.", [ref])
        self.step = dict(item=item["id"], measure=m["id"], claim=q, entry="e",
                         line=2, position=1, words=["2(disz)", *label.split()])
        self.pin()

    def pin(self):
        self.step["pin"] = linen_material.binding(local_index(self.r), self.step)

    def reject(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            linen_material.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, old)

    def test_only_head_and_keep_quality(self):
        self.fixture("gada")
        item = self.r["entries"][0]["items"][0]
        old = deepcopy(self.r)
        linen_material.repair(self.r, [self.step], self.raw)
        self.reject()
        self.assertEqual(item.pop("attributes"),
                         dict(material=dict(value="atf:gada", evidence=item["designation"])))
        self.assertEqual(self.r, old)
        self.fixture()
        edit, = linen_material.repair(self.r, [self.step], self.raw)
        ref, = edit["added"]
        self.assertEqual(local_index(self.r)[ref]["spans"],
                         [dict(line=2, token_start=1, token_end=2)])

    def test_no_other_or_marked_material(self):
        for label in ("gada#", "tug2 gada", "siki"):
            self.fixture(label)
            self.reject()

    def test_no_missing_or_changed_assessment(self):
        self.fixture()
        self.r["reasoning"][0]["text"] = "Generic textile."
        self.reject()
        self.pin()
        self.reject()
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.reject()

    def test_no_mass_or_competing_assignment(self):
        self.fixture()
        self.r["entries"][0]["measurements"][0]["adopted"]["dimension"] = "mass"
        self.pin()
        self.reject()
        self.fixture()
        self.r["entries"][0]["items"][0]["attributes"] = {"material": {"value": None}}
        self.pin()
        self.reject()
