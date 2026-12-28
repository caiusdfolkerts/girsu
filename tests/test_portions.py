from copy import deepcopy
from unittest import TestCase

from maintenance import portions
from maintenance.author import RecordBuilder


class PortionTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 4(disz) udu\n2. sza3-ba 2(disz) udu\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        for n in (1, 2):
            ref = b.anchor(n + 1, n - 1, n)
            m = dict(id=f"amt{n}", function="amount", evidence=[ref],
                     expression=dict(terms=[dict(id=f"t{n}", evidence=[ref])]),
                     adopted=dict(dimension="count", components=[{"value": 4 // n}]))
            self.record["entries"].append(dict(id=f"e{n}", part_id="part", measurements=[m]))
        self.step = dict(cue=3, whole=["amt1"], dependent=["amt2"], refs=[ref],
                         text="The two are included in the opening four.")

    def test_limit_reaches_both_amounts(self):
        before = deepcopy(self.record["entries"])
        edit, = portions.repair(self.record, [self.step], self.raw)
        q, = self.record["qualifications"]
        self.assertEqual(self.record["entries"], before)
        self.assertEqual(q["id"], edit["assessment"])
        self.assertEqual(q["impact"], ["permitted_use"])
        self.assertEqual(q["targets"], [dict(record_id=k, field="/adopted")
                                        for k in ("amt1", "amt2")])
        self.assertIn(edit["id"], self.record["reasoning"][0]["evidence_refs"])

    def test_reject_incompatible_claims(self):
        for change in (dict(function="rate"), dict(adopted=None),
                       dict(adopted=dict(dimension="mass", components=[{"value": 2}]))):
            record = deepcopy(self.record)
            record["entries"][1]["measurements"][0].update(change)
            with self.assertRaises(ValueError):
                portions.repair(record, [self.step], self.raw)
            self.assertFalse(record["qualifications"])

    def test_reject_misbound_plan(self):
        for change in (dict(cue=2), dict(whole=["amt2"]), dict(refs=["unknown"]),
                       dict(dependent=["amt1"], whole=["amt2"]), dict(premises=["amt1"])):
            with self.assertRaises(ValueError):
                portions.repair(self.record, [dict(self.step, **change)], self.raw)
        with self.assertRaises(ValueError):
            portions.repair(self.record, [self.step, self.step], self.raw)
        self.assertFalse(self.record["reasoning"])

    def test_bare_reference_follows_the_smaller_posting(self):
        raw = b"&P999998 = Example\n1. 2(disz) udu\n2. sza3 4(disz) udu\n"
        for entry, value in zip(self.record["entries"], (2, 4), strict=True):
            entry["measurements"][0]["adopted"]["components"][0]["value"] = value
        self.record["document"]["source_version"] = RecordBuilder("P999998", raw).record[
            "document"]["source_version"]
        step = dict(self.step, token=0, dependent=["amt1"], whole=["amt2"],
                    text="The opening two are part of the four cited next.")
        for bad in (dict(step, token=1), dict(self.step, token=0)):
            with self.assertRaises(ValueError):
                portions.repair(self.record, [bad], raw)
        edit, = portions.repair(self.record, [step], raw)
        self.assertEqual(edit["measurements"], ["amt2", "amt1"])
