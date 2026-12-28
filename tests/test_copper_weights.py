from copy import deepcopy
from unittest import TestCase

from maintenance import copper_weights
from maintenance.storage import digest, encode


def anchor(key, line, left, end):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=end)])


class CopperWeightTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 2(disz) {uruda}ha-bu3-da\n2. ki-la2-bi 1(asz) gu2 uruda\n"
        self.item = dict(id="i", designation=["head"], native_term_id="atf:%7Buruda%7Dha-bu3-da",
                         type_id="unclassified")
        self.amount = dict(id="m", function="amount", subject_ref="i", evidence=["row"],
                           adopted=dict(dimension="mass", components=dict(gu2="1")))
        self.count = dict(id="c", function="amount", subject_ref="i", evidence=["count"],
                          adopted=dict(dimension="count", components=dict(count="2")))
        self.entry = dict(id="e", kind="detail", part_id="p", evidence=["count"],
                          measurements=[self.count, self.amount], items=[self.item])
        self.anchors = [anchor("row", 3, 0, 4), anchor("count", 2, 0, 2), anchor("head", 2, 1, 2)]
        self.q = dict(id="q", support="well_supported", targets=[dict(record_id="m", field="/subject_ref")])
        self.record = dict(document=dict(source_id="P999998", evidence=self.anchors,
                                         source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
                           entries=[self.entry], qualifications=[self.q], reasoning=[], relations=[])
        self.step = dict(item="i", measure="m", entry="e", line=3, clause="2. ki-la2-bi 1(asz) gu2 uruda",
                         caption="row", counts=["c"], designation=["head"], names=["{uruda}ha-bu3-da"],
                         binding=digest(encode(self.amount)), reason="The explicit material follows the weight.")

    def apply(self):
        return copper_weights.repair(self.record, [self.step], self.raw)

    def test_select_local_material_and_preserve_count(self):
        prior = deepcopy(self.entry["measurements"])
        self.apply()
        self.assertEqual(self.entry["measurements"], prior)
        self.assertEqual(self.item["attributes"]["material"], dict(value="atf:uruda", evidence=["material_i"]))
        self.assertEqual(self.anchors[-1], anchor("material_i", 3, 3, 4))
        with self.assertRaises(ValueError):
            self.apply()

    def test_reject_changed_scope_and_disputed_subject(self):
        for changed in (dict(counts=[]), dict(binding="stale"), dict(names=["{uruda}gur10"])):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                copper_weights.repair(self.record, [dict(self.step, **changed)], self.raw)
        self.q["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
        self.assertNotIn("attributes", self.item)
