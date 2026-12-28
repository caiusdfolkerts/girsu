from copy import deepcopy
from unittest import TestCase

from maintenance import labor_basis
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class LaborBasis(TestCase):
    def make(self, fn="relative_work", route="day", *, second="1(disz)-sze3"):
        self.raw = ("&P999999 = Test\n1. 3(disz) gurusz u4 " + second + "\n").encode()
        b = RecordBuilder("P999999", self.raw, document_type="account")
        ref = b.anchor(2, 0, 4)
        person = b.item("personnel", [b.anchor(2, 1, 2)])
        m = b.quantity(person, [b.term([b.anchor(2, 0, 1)], None)], [ref], function=fn,
                       rule="entity_count", dimension="count", adopt=True)
        d = b.quantity(person, [b.term([b.anchor(2, 3, 4)], "u4")], [ref], function="duration",
                       rule="native_vector", dimension="time", adopt=True)
        b.record["entries"].append(dict(id="e", kind="detail", evidence=[ref], part_id="tablet",
                                        items=[person], measurements=[m, d]))
        q = b.qualify([dict(record_id=m["id"], field="/function")], "well_supported",
                      ["evidence_dependence"], "The count uses the stated day basis.", [ref])
        self.r = b.record
        self.step = dict(claim=q, rows=[[m["id"], "count", route, 2, d["id"]]])
        self.pin()

    def single(self, slot):
        self.raw = b"&P999999 = Test\n1. 1(disz) ur-ku3\n2. gurusz a2 1/2(disz)\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        item = b.item("personnel", [b.anchor(2, 1, 2)])
        if slot:
            ref = b.anchor(2, 0, 2)
            m = b.quantity(item, [b.term([b.anchor(2, 0, 1)], None)], [ref], rule="entity_count",
                           dimension="count", adopt=True)
            tg = dict(record_id=item["id"], field="/type_id")
            row = [m["id"], "count", "slot", 2, None]
            why = "The one counts a roster occurrence and cannot establish a unique-person census."
        else:
            ref = b.anchor(3, 0, 3)
            m = b.quantity(item, [b.term([b.anchor(3, 2, 3)], "ratio")], [ref], rule="native_vector",
                           dimension="ratio", function="relative_work", adopt=True)
            tg = dict(record_id=m["id"], field="/function")
            row = [m["id"], "ratio", "share", 3, None]
            why = "The half is a coefficient of relative work."
        b.record["entries"].append(dict(id="e", kind="detail", evidence=[ref], part_id="tablet",
                                        items=[item], measurements=[m]))
        q = b.qualify([tg], "well_supported", ["meaning", "permitted_use"], why, [ref])
        self.r = b.record
        self.step = dict(claim=q, rows=[row])
        self.pin()

    def pin(self):
        self.step["pin"] = labor_basis.binding(self.r["document"], local_index(self.r), self.step)

    def rejected(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            labor_basis.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, before)

    def check_claim(self, impact):
        before = deepcopy(self.r)
        edits = labor_basis.repair(self.r, [self.step], self.raw)
        self.rejected()
        q = self.r["qualifications"].pop()
        self.assertEqual(q["id"], edits[0]["id"])
        self.assertEqual(q["impact"], [impact])
        mid, unit = self.step["rows"][0][:2]
        self.assertEqual(q["targets"], [dict(record_id=mid, field="/adopted/components/" + unit)])
        self.assertEqual(q["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])
        self.assertEqual(before, self.r)

    def test_day_and_extent(self):
        self.make()
        self.check_claim("evidence_dependence")
        self.make("amount", "extent", second="3(disz)-sze3")
        self.check_claim("evidence_dependence")
        self.make(second="3(disz)-sze3")
        self.rejected()

    def test_roster_slot(self):
        self.single(True)
        self.check_claim("permitted_use")
        self.single(True)
        self.r["entries"][0]["kind"] = "total"
        self.pin()
        self.rejected()

    def test_fraction(self):
        self.single(False)
        self.check_claim("meaning")
        self.single(False)
        self.r["entries"][0]["measurements"][0]["function"] = "amount"
        self.pin()
        self.rejected()

    def test_duration_and_rate(self):
        self.make()
        self.r["entries"][0]["measurements"][1]["function"] = "rate"
        self.pin()
        self.rejected()
        self.make()
        self.step["rows"][0][-1] = None
        self.pin()
        self.rejected()

    def test_stale_basis(self):
        self.make()
        self.raw += b"\n"
        self.rejected()
        self.make()
        self.r["reasoning"][0]["text"] = "A new reason."
        self.rejected()
        self.make()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.rejected()
