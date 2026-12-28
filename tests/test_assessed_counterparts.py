from copy import deepcopy
from unittest import TestCase

from maintenance import assessed_counterparts as pairs
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class AssessedCounterpartTests(TestCase):
    def setUp(self):
        self.raw = (b"&P316292 = test\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 2(u) 8(disz) kaskal muszen 6(disz) gin2-ta\n"
                    b"2. sze-bi 2(disz) 2/3(disz) sila3 8(disz) gin2\n")
        b = RecordBuilder("P316292", self.raw)
        self.r = r = b.record
        for key, n, j in [("ev12", 5, 6), ("ev19", 6, 6), ("ev9", 6, 1)]:
            b.add("evidence", dict(id=key, spans=[dict(line=n, token_start=0, token_end=j)]))
        m = dict(id="measure2", adopted=dict(numerator=dict(components={"atf:gin2-ta": "6"})))
        z = dict(id="measure3", adopted=dict(components={"sila3": "8/3", "atf:gin2": "8"}))
        r["entries"].extend([dict(id="entry1", part_id="tablet", measurements=[m]),
                             dict(id="entry2", part_id="tablet", measurements=[z])])
        r["relations"].append(dict(id="rel1", type="unclassified", native_label="sze-bi",
                                   subject_id="entry2", value=dict(code="unclassified", native_term="sze-bi"),
                                   evidence=["ev9"]))
        targets = [dict(record_id=k["id"], field="/adopted") for k in [m, z]]
        r["qualifications"].append(dict(id="q3", targets=targets, support="well_supported",
                                        reasoning_ref="reason3", impact=["meaning"]))
        r["reasoning"].append(dict(id="reason3", evidence_refs=["ev12", "ev19"],
                                   text="The barley counterpart is assessed on this bird rate."))
        self.plan = [pairs._plan(r, self.raw)]

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            pairs.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, old)

    def test_scoped_rate_only(self):
        old = deepcopy(self.r)
        edit, = pairs.repair(self.r, self.plan, self.raw)
        self.reject()
        ix = local_index(self.r)
        self.assertEqual(ix["rel1"]["scope_refs"], ["entry1"])
        self.assertEqual(ix[edit["assessment"]]["targets"], [dict(record_id="rel1", field="/scope_refs")])
        self.assertEqual(self.r["entries"], old["entries"])

    def test_prior_scope_or_disputed_target(self):
        ix = local_index(self.r)
        ix["rel1"]["scope_refs"] = ["entry2"]
        self.reject()
        del ix["rel1"]["scope_refs"]
        ix["q3"]["support"] = "ambiguous"
        self.reject()

    def test_changed_text_or_expression(self):
        self.reject(self.raw.replace(b"gin2-ta", b"gin2-da"))
        local_index(self.r)["measure2"]["adopted"] = None
        self.reject()

    def test_wrong_clause_or_plan(self):
        self.plan[0]["reason"] = "Changed."
        self.reject()
        local_index(self.r)["rel1"]["native_label"] = "ku3-bi"
        self.reject()
