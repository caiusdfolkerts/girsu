from copy import deepcopy
from unittest import TestCase

from maintenance import unit_readings
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class UnitReadingTests(TestCase):
    def fixture(self, mode="marked", sign="<sila3>"):
        wording, unit, reason, start = f"1(disz) {sign} kasz", "sila3", "The unit is supplied.", 0
        if mode == "field":
            wording, unit, start = f"1(iku) GAN2 1(asz) {sign}", "gur", 2
            reason = "The field series with a lower rank supplies the omitted gur axis."
        if mode == "ban":
            wording, unit, reason = f"1(disz) {sign} 5(disz) sila3", "ban2", "The syllabic ban unit."
        if mode == "meaning":
            wording, unit = f"1(disz) {sign} i3", "atf:gin2"
            reason = "Oil-provision gin2 establishes no weighing regime."
        self.raw = f"&P999999 = Test\n1. {wording}\n".encode()
        b = self.author = RecordBuilder("P999999", self.raw, document_type="account")
        ref = b.anchor(2, 0, len(wording.split()))
        item = b.item("barley", [ref])
        unit_refs = [b.anchor(2, 1, 2)] if mode == "meaning" else None
        term = b.term([b.anchor(2, start, start + 1)], unit, unit_evidence=unit_refs)
        terms = [term]
        if mode in ("field", "ban"):
            terms.append(b.term([b.anchor(2, start + 1, start + 2)], "barig") if mode == "field"
                         else b.term([b.anchor(2, 2, 3)], "sila3"))
        self.m = m = b.quantity(item, terms, [ref], rule="native_vector", dimension="capacity", adopt=True)
        if mode == "field":
            m["function"] = "rate"
            m["adopted"] = dict(numerator=m["adopted"], population_ref=item["id"],
                                denominator=dict(dimension="area", components={"iku": "1"}, standard_ref=None))
        if mode == "meaning":
            m["adopted"]["dimension"] = None
        self.r = r = b.record
        r["entries"].append(dict(id="e", kind="detail", evidence=[ref], part_id="tablet",
                                 items=[item], measurements=[m]))
        impact = ["meaning", "permitted_use"] if mode == "meaning" else ["evidence_dependence"]
        q = b.qualify([dict(record_id=term["id"], field="/unit")], "well_supported", impact, reason, [ref])
        row = dict(measurement=m["id"], term=term["id"], mode=mode, line=2, wording=wording)
        if mode == "marked":
            row["position"] = 1
        self.step = dict(claim=q, readings=[row])
        self.pin()

    def pin(self):
        self.step["pin"] = unit_readings.binding(self.r, local_index(self.r), self.step)

    def verify(self, path, impact="evidence_dependence"):
        old = deepcopy(self.r)
        unit_readings.repair(self.r, [self.step], self.raw)
        self.reject()
        q = self.r["qualifications"].pop()
        self.assertEqual(self.r, old)
        self.assertEqual(q["impact"], [impact])
        self.assertEqual(q["targets"], [dict(record_id=self.m["id"], field=path)])
        self.assertEqual(q["reasoning_ref"], self.r["qualifications"][0]["reasoning_ref"])

    def reject(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            unit_readings.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, old)

    def test_exact_unit_not_suffix(self):
        self.fixture()
        self.verify("/adopted/components/sila3")
        for sign in ("sila3", "sila3-[ta]", "sila3-ta#", "<<sila3>>"):
            self.fixture(sign=sign)
            self.reject()

    def test_area_rate_upper_rank_only(self):
        self.fixture("field", "2(barig)-ta")
        self.verify("/adopted/numerator/components/gur")
        self.fixture("field", "2(barig)")
        self.reject()
        self.fixture("field", "2(barig)-ta")
        self.m["adopted"]["denominator"]["dimension"] = "count"
        self.pin()
        self.reject()

    def test_distinct_lexical_claim_on_mixed_capacity(self):
        wording = "2(disz) sila3 1(disz) gin2"
        self.raw = f"&P999999 = Test\n1. {wording}\n".encode()
        b = RecordBuilder("P999999", self.raw, document_type="account")
        ref = b.anchor(2, 0, 4)
        item = b.item("barley", [ref])
        terms = [b.term([b.anchor(2, 0, 1)], "sila3"),
                 b.term([b.anchor(2, 2, 3)], "atf:gin2", unit_evidence=[b.anchor(2, 3, 4)])]
        self.m = m = b.quantity(item, terms, [ref], rule="native_vector", dimension="capacity", adopt=True)
        self.r = r = b.record
        r["entries"].append(dict(id="e", kind="detail", evidence=[ref], part_id="tablet",
                                 items=[item], measurements=[m]))
        q = b.qualify([dict(record_id=terms[1]["id"], field="/unit")], "well_supported",
                      ["evidence_dependence"], "The gin2 follows sila3 in the capacity vector.", [ref])
        self.step = dict(claim=q, readings=[dict(measurement=m["id"], term=terms[1]["id"],
                                                mode="lexical", line=2, wording=wording)])
        self.pin()
        self.verify("/adopted/components/atf:gin2")
        self.r["reasoning"][0]["evidence_refs"] = [terms[1]["evidence"][0]]
        self.pin()
        self.reject()

    def test_syllabic_unit(self):
        self.fixture("ban", "ba-an")
        self.verify("/adopted/components/ban2")
        self.fixture("ban", "x")
        self.reject()

    def test_native_lexical_meaning_only(self):
        self.fixture("meaning", "gin2")
        self.verify("/adopted/components/atf:gin2", "meaning")
        self.fixture("meaning", "gin2")
        self.m["adopted"]["dimension"] = "mass"
        self.pin()
        self.reject()

    def test_stale_reason_and_disputed_or_covered_operand(self):
        self.fixture()
        self.r["reasoning"][0]["text"] = "Other reading."
        self.reject()
        self.fixture()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.reject()
        self.fixture()
        self.author.qualify([dict(record_id=self.m["id"], field="/adopted")], "well_supported",
                            ["evidence_dependence"], "Existing assessment.", self.m["evidence"])
        self.reject()

    def test_no_partial_edits_on_duplicate_target_or_arithmetic_drift(self):
        self.fixture()
        self.step["readings"] *= 2
        self.pin()
        self.reject()
        self.fixture()
        self.m["adopted"]["components"]["sila3"] = "2"
        self.pin()
        self.reject()
