from copy import deepcopy
from unittest import TestCase

from maintenance import held_standards
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class HeldStandardTests(TestCase):
    def setUp(self):
        self.raw = (b"&P143192 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 1(asz) zi3 gur lugal\n2. 4(disz) lu2 [n(barig)-ta]\n"
                    b"3. szunigin 2(asz) zi3 gur lugal\n")
        b = RecordBuilder("P143192", self.raw, document_type="account")
        self.r = r = b.record
        for key, n, start, end in [("head", 5, 2, 4), ("first", 5, 0, 4),
                                   ("rate", 6, 0, 3), ("end", 7, 0, 5)]:
            b.add("evidence", dict(id=key, spans=[dict(line=n, token_start=start, token_end=end)]))
        native = dict(evidence=["head"], native_term_id="atf:gur%20lugal")
        self.peer = dict(id="peer", subject_ref="f1", evidence=["first"], function="amount",
                         adopted=dict(dimension="capacity", components={"gur": "1"},
                                      standard_ref=None, native_standard=native))
        self.held = dict(id="m2", subject_ref="f2", evidence=["rate"], function="rate", adopted=None,
                         expression=dict(id="expr", rule="native_vector", terms=[
                             dict(id="term", unit="barig", number=None, op="add", evidence=["rate"])]))
        self.count = dict(id="count", subject_ref="p", evidence=["rate"], function="amount",
                          adopted=dict(dimension="count", components={"count": "4"}, standard_ref=None))
        r["entries"].extend([
            dict(id="firstentry", items=[dict(id="f1", type_id="flour")], measurements=[self.peer]),
            dict(id="rateentry", items=[dict(id="f2", type_id="flour"), dict(id="p", type_id="personnel")],
                 measurements=[self.count, self.held])])
        b.qualify([dict(record_id="peer", field="/adopted/native_standard")], "well_supported",
                  ["meaning"], "The two headings establish the flour standard.", ["first", "end"])
        b.qualify([dict(record_id="m2", field="/adopted")], "unresolved", ["permitted_use"],
                  "The numerator is incomplete.", ["rate"], null_reason="unreadable")
        self.step = dict(heading="head", code="unclassified", term="gur lugal", mark=None,
                         assessments=[["q1", "two headings establish the flour standard"]],
                         peers=["peer"], evidence=["head", "first", "end", "rate"],
                         rows=[["rateentry", "m2", "q2", 6, "rate"]],
                         reason="The flour standard belongs only to the per-person numerator.")
        self.step["pin"] = held_standards._pin(r, self.step)

    def reject(self, raw=None, repin=False):
        if repin:
            self.step["pin"] = held_standards._pin(self.r, self.step)
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            held_standards.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_native_rate_and_hold(self):
        before = deepcopy(self.r)
        edits = held_standards.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["qualifications"][:-1], before["qualifications"])
        self.assertEqual(self.r["relations"], [
            dict(id="rel_standard_m2", subject_id="rateentry", native_label="metrological_standard",
                 type="unclassified", evidence=["head"],
                 value=dict(code="unclassified", native_term="gur lugal"))])
        self.assertEqual(edits[0]["measurement"], "m2")
        self.assertEqual(self.r["reasoning"][-1]["premise_refs"], ["q1", "m2"])
        self.assertEqual(self.r["qualifications"][-1]["targets"], [
            dict(record_id="rel_standard_m2", field="/subject_id"),
            dict(record_id="rel_standard_m2", field="/value")])
        self.reject()

    def test_registered_reading(self):
        self.peer["adopted"].pop("native_standard")
        self.peer["adopted"]["standard_ref"] = "gur_lugal"
        self.peer["evidence"].append("head")
        self.r["qualifications"][0]["targets"][0]["field"] = "/adopted/standard_ref"
        self.step["code"] = "gur_lugal"
        self.step["pin"] = held_standards._pin(self.r, self.step)
        held_standards.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r["relations"][0]["value"]["code"], "gur_lugal")
        self.assertIsNone(self.held["adopted"])

    def test_source_and_plan(self):
        self.reject(self.raw.replace(b"gur lugal", b"gur zabar"))
        self.step["reason"] = "Another reading"
        self.reject()

    def test_missing_assessment_or_hold(self):
        ix = local_index(self.r)
        ix["q1"]["support"] = "ambiguous"
        self.reject(repin=True)
        ix["q1"]["support"] = "well_supported"
        ix["q2"]["targets"][0]["record_id"] = "count"
        self.reject(repin=True)

    def test_wrong_owner_and_duplicate(self):
        self.step["rows"][0][0] = "firstentry"
        self.reject(repin=True)
        self.step["rows"][0][0] = "rateentry"
        self.step["rows"].append(self.step["rows"][0].copy())
        self.reject(repin=True)

    def test_competing_scope(self):
        self.count["adopted"]["dimension"] = "capacity"
        self.reject(repin=True)
        self.count["adopted"]["dimension"] = "count"
        self.r["relations"].append(dict(id="other", subject_id="firstentry", scope_refs=["rateentry"],
                                        native_label="metrological_standard"))
        self.reject(repin=True)

    def test_changed_adoption_or_condition(self):
        self.held["adopted"] = deepcopy(self.peer["adopted"])
        self.reject(repin=True)
        self.held["adopted"] = None
        self.step["mark"] = "damaged"
        self.reject(repin=True)

    def test_no_alias_or_unranked_scalar(self):
        self.step["code"] = "gur_lugal"
        self.reject(repin=True)
        self.step["code"] = "unclassified"
        self.held["expression"]["terms"][0]["unit"] = None
        self.reject(repin=True)

    def test_conditional_entry_reading(self):
        self.r["qualifications"].append(dict(
            id="uncertain", support="ambiguous",
            targets=[dict(record_id="rateentry", field="/measurements")]))
        self.reject(repin=True)

    def test_spurious_restoration(self):
        self.step["supplied"] = ["rate"]
        self.reject(repin=True)
