from copy import deepcopy
from unittest import TestCase

from maintenance import amount_restrictions, contextual_units, feeding_exposures
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class NumericScopes(TestCase):
    def pin(self):
        self.step["pin"] = self.mod.binding(self.r["document"], local_index(self.r), self.step)

    def verify(self, paths):
        old = deepcopy(self.r)
        self.mod.repair(self.r, [self.step], self.raw)
        applied = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, applied)
        claim = self.r["qualifications"].pop()
        self.assertEqual(claim["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])
        self.assertEqual([t["field"] for t in claim["targets"]], paths)
        self.assertEqual(old, self.r)
        return claim

    def reject(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(old, self.r)

    def panel(self, unit=False):
        self.raw = b"&P999999 = Test\n1. 3(asz) sze gur\n2. szunigin 3(asz) sze\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        mm = []
        refs = []
        for n, pos in ((2, 0), (3, 1)):
            ref = b.anchor(n, 0, 3)
            refs.append(ref)
            item = b.item("barley", [b.anchor(n, pos + 1, pos + 2)])
            term = b.term([b.anchor(n, pos, pos + 1)], "gur")
            amount = b.quantity(item, [term], [ref], rule="native_vector", dimension="capacity", adopt=True)
            mm.append(amount)
            b.record["entries"].append(dict(id="e" + str(n), kind="total" if pos else "detail",
                                            evidence=[ref], part_id="tablet", items=[item],
                                            measurements=[amount]))
        if unit:
            self.mod = contextual_units
            k = term["id"]
            q = b.qualify([dict(record_id=k, field="/unit")], "well_supported", ["evidence_dependence"],
                          "The preceding grain posting supplies the omitted gur.", refs)
            operand = dict(term=k, number=[3, 1, "3(asz)"], unit_sign=[2, 2, "gur"])
            self.step = dict(claim=q, parts=[dict(measurement=amount["id"], unit="gur", operands=[operand])])
        else:
            self.mod = amount_restrictions
            ids = [m["id"] for m in mm]
            text = "The recap overlaps the listed grain amount and cannot be added to it."
            q = b.qualify([dict(record_id=k, field="/function") for k in ids], "well_supported",
                          ["permitted_use"], text, refs)
            self.step = dict(claim=q, marker=[refs[1], 3, 0, "szunigin"], amounts=ids, assessment=text)
        self.r = b.record
        self.pin()

    def feeds(self):
        self.mod = feeding_exposures
        self.raw = b"&P999999 = Test\n1. 4(disz) udu 2(disz) sila3\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        lot, allowance = b.anchor(2, 0, 2), b.anchor(2, 2, 4)
        item = b.item("sheep", [b.anchor(2, 1, 2)])
        count = b.quantity(item, [b.term([b.anchor(2, 0, 1)], None)], [lot],
                           rule="entity_count", dimension="count", adopt=True)
        e = dict(id="e", kind="detail", evidence=[lot, allowance], part_id="tablet", items=[item],
                 measurements=[count])
        b.record["entries"].append(e)
        rate = b.quantity(item, [b.term([b.anchor(2, 2, 3)], "sila3")], [allowance],
                          rule="native_vector", dimension="capacity", adopt=True)
        rate["function"] = "rate"
        rate["adopted"] = dict(population_ref=item["id"], numerator=rate["adopted"],
                               denominator=dict(dimension="count", standard_ref=None,
                                                components={"count": "1"}))
        e["measurements"].append(rate)
        text = "The count marks fodder exposure and cannot establish four different sheep."
        q = b.qualify([dict(record_id=count["id"], field="/subject_ref")], "well_supported",
                      ["permitted_use"], text, [lot])
        self.r = b.record
        self.step = dict(reason=self.r["qualifications"][0]["reasoning_ref"], assessment=text,
                         rows=[[q, count["id"], rate["id"], 2]])
        self.pin()

    def test_explicit_account_restriction(self):
        self.panel()
        self.verify(["/adopted/components"] * 2)
        self.panel()
        self.step["amounts"].pop()
        self.pin()
        self.reject()
        self.panel()
        self.step["marker"][2] = 1
        self.pin()
        self.reject()

    def test_dedicated_unit_evidence(self):
        self.panel(True)
        self.verify(["/adopted/components/gur"])
        self.panel(True)
        self.step["parts"][0]["operands"][0]["unit_sign"] = [3, 2, "sze"]
        self.pin()
        self.reject()
        self.panel(True)
        self.r["reasoning"][0]["evidence_refs"].pop(0)
        self.pin()
        self.reject()

    def test_declared_impact_is_preserved(self):
        self.panel(True)
        self.r["qualifications"][0]["impact"] = ["meaning", "permitted_use"]
        self.pin()
        self.assertEqual(self.verify(["/adopted/components/gur"])["impact"], ["meaning"])
        self.panel(True)
        self.r["qualifications"][0]["impact"] = ["permitted_use"]
        self.pin()
        self.reject()

    def test_register_exception_cannot_spread(self):
        self.panel(True)
        refs = self.r["reasoning"][0]["evidence_refs"]
        heading = refs[0]
        self.r["entries"][1]["measurements"][0]["evidence"].append(heading)
        self.step["parts"][0]["operands"][0]["common_anchor"] = heading
        refs.pop()
        self.pin()
        self.reject()

    def test_population_and_amount_stay_distinct(self):
        self.feeds()
        self.verify(["/adopted/components/count", "/adopted/population_ref"])
        self.feeds()
        rate = self.r["entries"][0]["measurements"][1]
        rate["adopted"]["denominator"]["components"]["count"] = "4"
        self.pin()
        self.reject()
        self.feeds()
        self.r["entries"][0]["measurements"][1]["adopted"]["population_ref"] = None
        self.pin()
        self.reject()

    def test_stale_data(self):
        for setup in (self.feeds, self.panel, lambda: self.panel(True)):
            setup()
            self.raw += b"\n"
            self.reject()
            setup()
            self.r["reasoning"][0]["text"] = "Another interpretation"
            self.reject()
            setup()
            self.r["qualifications"][0]["support"] = "ambiguous"
            self.pin()
            self.reject()
