"""Success, stale evidence, and scope boundaries for contextual readings."""
from copy import deepcopy
from unittest import TestCase

from maintenance import carried_standards, oil_limits, rate_denominators
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ContextualBases(TestCase):
    def pin(self):
        self.step["pin"] = self.mod.binding(self.r["document"], local_index(self.r), self.step)

    def verify(self, field):
        old = deepcopy(self.r)
        edits = self.mod.repair(self.r, [self.step], self.raw)
        self.reject()
        new = self.r["qualifications"].pop()
        self.assertEqual(edits[0]["id"], new["id"])
        self.assertEqual(new["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])
        self.assertEqual(new["targets"], [dict(record_id=self.m["id"], field=field)])
        self.assertEqual(self.r, old)
        return new

    def reject(self):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.mod.repair(self.r, [self.step], self.raw)
        self.assertEqual(before, self.r)

    def oil(self, native=False):
        self.mod = oil_limits
        self.raw = b"&P999999 = Test\n1. 2(disz) gin2 i3\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        unit = "atf:gin2" if native else "gin2"
        evidence = b.anchor(2, 0, 3)
        item = b.item("oil", [b.anchor(2, 2, 3)])
        term = b.term([b.anchor(2, 0, 1)], unit, unit_evidence=[b.anchor(2, 1, 2)] if native else None)
        self.m = b.quantity(item, [term], [evidence], rule="native_vector", dimension=None, adopt=True)
        b.record["entries"].append(dict(id="e", kind="detail", items=[item], measurements=[self.m]))
        claim = b.qualify([dict(record_id=self.m["id"], field="/adopted/dimension")], "unresolved",
                          ["meaning", "permitted_use"], "The physical axis is unresolved. No conversion.",
                          [evidence], null_reason="unresolved")
        self.r = b.record
        self.step = dict(claim=claim, rows=[[self.m["id"], unit, 2, 1]])
        self.pin()

    def rate(self):
        self.mod = rate_denominators
        self.raw = b"&P999999 = Test\n1. 3(disz) gurusz 2(ban2)-ta\n2. 1(disz) gurusz 3(ban2)\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        cited = b.anchor(2, 0, 3)
        evidence = b.anchor(3, 0, 3)
        workers = b.item("personnel", [b.anchor(3, 1, 2)])
        item = b.item("barley", None)
        term = b.term([b.anchor(3, 2, 3)], "ban2")
        self.m = b.quantity(item, [term], [evidence], rule="native_vector", dimension="capacity",
                            adopt=True, function="rate")
        self.m["adopted"] = dict(population_ref=workers["id"], numerator=self.m["adopted"],
                                 denominator=dict(components={"count": "1"}, dimension="count", standard_ref=None))
        b.record["entries"].append(dict(id="e", kind="detail", items=[workers, item], measurements=[self.m]))
        claim = b.qualify([dict(record_id=self.m["id"], field="/function")], "well_supported", ["meaning"],
                          "The preceding distributive supports a per-worker rate.", [cited, evidence])
        self.r = b.record
        self.step = dict(claim=claim, rows=[[self.m["id"], "count", 3, 2, 2, "2(ban2)-ta"]])
        self.pin()

    def standard(self, native=False):
        self.mod = carried_standards
        self.raw = b"&P999999 = Test\n1. 2(asz) sze gur lugal\n2. 3(asz) gur\n"
        b = RecordBuilder("P999999", self.raw, document_type="account")
        heading = b.anchor(2, 0, 4)
        evidence = b.anchor(3, 0, 2)
        item = b.item("barley", None)
        term = b.term([b.anchor(3, 0, 1)], "gur")
        label = dict(native_standard=b.native_standard([b.anchor(2, 3, 4)])) if native else dict(standard_ref="gur_lugal")
        self.m = b.quantity(item, [term], [heading, evidence], rule="native_vector", dimension="capacity",
                            adopt=True, **label)
        b.record["entries"].append(dict(id="e", kind="detail", items=[item], measurements=[self.m]))
        claim = b.qualify([dict(record_id=item["id"], field="/type_id")], "well_supported",
                          ["evidence_dependence"], "The barley and royal standard govern the second row.",
                          [heading, evidence])
        self.r = b.record
        self.step = dict(claim=claim, control=None, rows=[[self.m["id"], "e", 3, 2, 3, "lugal"]])
        self.pin()

    def test_two_oil_keys_and_open_dimension(self):
        for native in (False, True):
            self.oil(native)
            path = "/adopted/components/" + ("atf:gin2" if native else "gin2")
            self.assertEqual(self.verify(path)["impact"], ["permitted_use"])
            self.assertIsNone(self.m["adopted"]["dimension"])
            self.assertEqual(self.r["qualifications"][0]["support"], "unresolved")
            self.m["adopted"]["dimension"] = "mass"
            self.pin()
            self.reject()
        self.oil(True)
        self.m["expression"]["terms"][0]["unit_evidence"] = []
        self.pin()
        self.reject()

    def test_cited_distributive_basis(self):
        self.rate()
        self.verify("/adopted/denominator/components/count")
        self.m["adopted"]["denominator"]["components"]["count"] = "3"
        self.pin()
        self.reject()
        self.rate()
        self.m["adopted"]["population_ref"] = None
        self.pin()
        self.reject()
        self.rate()
        self.r["reasoning"][0]["evidence_refs"].pop(0)
        self.pin()
        self.reject()

    def test_nonlocal_standard_only(self):
        for native in (False, True):
            self.standard(native)
            self.verify("/adopted/" + ("native_standard" if native else "standard_ref"))
            self.r["reasoning"][0]["evidence_refs"].pop(0)
            self.pin()
            self.reject()
        self.standard()
        self.r["qualifications"][0]["targets"].append(dict(record_id="e", field="/measurements"))
        self.pin()
        self.reject()

    def test_reject_stale_source_or_assessment(self):
        for setup in (self.oil, self.rate, self.standard):
            setup()
            self.raw += b"\n"
            self.reject()
            setup()
            self.r["reasoning"][0]["text"] = "Unrelated."
            self.reject()
            setup()
            self.r["qualifications"][0]["support"] = "ambiguous"
            self.pin()
            self.reject()
