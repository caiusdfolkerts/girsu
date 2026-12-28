from copy import deepcopy
from unittest import TestCase

from maintenance import sex_attributes
from maintenance.author import RecordBuilder


class SexAttributeTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 3(disz) u8 diri\n"
        builder = RecordBuilder("P999998", self.raw)
        self.record = builder.record
        head = builder.anchor(2, 1, 2)
        condition = builder.anchor(2, 2, 3)
        attrs = dict(quality=dict(evidence=[head], value="atf:u8"),
                     status=dict(evidence=[condition], value="atf:diri"))
        self.item = dict(id="item", type_id="sheep", designation=[head],
                         native_term_id="atf:u8", attributes=attrs)
        self.amount = dict(id="amount", subject_ref="item", function="amount")
        self.record["entries"].append(dict(id="entry", items=[self.item], measurements=[self.amount]))
        self.claim = dict(id="q", support="well_supported",
                          targets=[dict(record_id="item", field="/attributes/quality/value"),
                                   dict(record_id="item", field="/attributes/status/value")])
        self.record["qualifications"].append(self.claim)
        self.step = dict(item="item", entry="entry", measures=["amount"], head="u8", prior="quality",
                         at=[2, 1], words=["3(disz)", "u8", "diri"], refs=[head],
                         attributes=deepcopy(attrs), assessments=["q"], reason=sex_attributes._HEADS["u8"][1])

    def test_exact_facet_and_target_only(self):
        prior = deepcopy(self.record)
        sex_attributes.repair(self.record, [self.step], self.raw)
        attrs = prior["entries"][0]["items"][0]["attributes"]
        attrs["sex"] = attrs.pop("quality")
        prior["qualifications"][0]["targets"][0]["field"] = "/attributes/sex/value"
        self.assertEqual(self.record, prior)

    def test_exclude_young_stock_and_competing_readings(self):
        for step in (dict(self.step, head="dur3"), dict(self.step, at=[2, 2]),
                     dict(self.step, assessments=[]), dict(self.step, words=["3(disz)", "u8#"])):
            prior = deepcopy(self.record)
            with self.assertRaises(ValueError):
                sex_attributes.repair(self.record, [step], self.raw)
            self.assertEqual(self.record, prior)
        self.claim["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            sex_attributes.repair(self.record, [self.step], self.raw)

    def test_reject_stale_goat_wording(self):
        note = dict(id="reason4", text=sex_attributes._GOAT_NOTE)
        claim = dict(id="q4", reasoning_ref="reason4", support="well_supported",
                     targets=[dict(record_id=f"item{i}", field="/type_id") for i in range(1, 13)])
        index = {"reason4": note, "q4": claim}
        plan = [dict(item=f"item{i}") for i in (1, 3, 4, 7, 9)]
        for i, head in ((2, "%7Bmunus%7Dasz2-gar3"), (5, "%7Bmunus%7Dasz2-gar3"),
                        (6, "masz2-gal"), (8, "masz2%20sza3-du10"), (10, "masz2%20sza3-du10")):
            value = "atf:" + head
            index[f"item{i}"] = dict(type_id="goat", native_term_id=value, designation=["ev"],
                                     attributes={"quality": dict(value=value, evidence=["ev"])})
        self.assertIs(sex_attributes._goat_note(index, plan), note)
        note["text"] += " Changed."
        with self.assertRaises(ValueError):
            sex_attributes._goat_note(index, plan)
