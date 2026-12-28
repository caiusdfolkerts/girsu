from copy import deepcopy
import unittest

from maintenance import item_codes
from maintenance.storage import digest
from maintenance.validator import local_index


class ItemCodesTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. 1(disz) id-gur2 i3\n"
        self.item = dict(id="item", type_id="unclassified", native_term_id="atf:id-gur2%20i3",
                         designation=["word"])
        self.term = dict(id="term", number="1", op="add", unit="atf:id-gur2", evidence=["numeral"])
        self.measure = dict(id="measure", subject_ref="item", function="amount",
                            expression=dict(terms=[self.term]),
                            adopted=dict(components={"atf:id-gur2": "1"}, dimension=None, standard_ref=None))
        self.hold = dict(id="hold", support="ambiguous", reasoning_ref="note",
                         targets=[dict(record_id="measure", field="/adopted/dimension")])
        self.record = dict(
            document=dict(source_id="P000001", source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)),
                          evidence=[dict(id="word", spans=[dict(line=2, token_start=1, token_end=3)]),
                                    dict(id="numeral", spans=[dict(line=2, token_start=0, token_end=1)])]),
            entries=[dict(id="entry", items=[self.item], measurements=[self.measure])],
            qualifications=[self.hold],
            reasoning=[dict(id="note", evidence_refs=["word"], text="The oil designation identifies the material.")])
        self.step = dict(item="item", measure="measure", line=2, designation=["word"],
                         clause="1(disz) id-gur2 i3", literal="id-gur2 i3", code="oil", hold="hold",
                         reason="The oil word i3 follows the native unit.")

    def apply(self):
        return item_codes.repair(self.record, [self.step], self.raw)

    def test_oil_preserves_measure_and_hold(self):
        old = deepcopy(self.record)
        edit, = self.apply()
        self.assertEqual(self.item["type_id"], "oil")
        self.assertEqual(self.measure, old["entries"][0]["measurements"][0])
        self.assertEqual(self.hold, old["qualifications"][0])
        self.assertEqual(local_index(self.record)[edit["assessment"]]["targets"],
                         [dict(record_id="item", field="/type_id")])

    def test_vessel_count_is_excluded(self):
        self.measure["adopted"].update(components={"count": "1"}, dimension="count")
        with self.assertRaisesRegex(ValueError, "oil provision"):
            self.apply()

    def test_prior_hold_blocks_all_steps(self):
        self.record["qualifications"].append(dict(
            id="blocked", support="ambiguous", targets=[dict(record_id="item", field="/type_id")]))
        with self.assertRaisesRegex(ValueError, "prior classification"):
            self.apply()
        self.assertEqual(self.item["type_id"], "unclassified")

    def test_repeated_or_moved_decision_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "repeated"):
            item_codes.repair(self.record, [self.step, self.step], self.raw)
        self.step["clause"] = "1(disz) i3 id-gur2"
        with self.assertRaisesRegex(ValueError, "posting"):
            self.apply()

    def test_travel_compound_requires_held_unit(self):
        self.raw = b"&P000001 = Test\n1. 1(disz) kasz dida du\n2. 5(disz) sila3 zi3 kaskal-sze3\n"
        self.record["document"]["source_version"].update(bytes=len(self.raw), sha256=digest(self.raw))
        self.item.update(native_term_id="atf:kasz%20dida")
        self.term["unit"] = None
        self.measure["adopted"] = None
        self.hold.update(support="unresolved", targets=[dict(record_id="term", field="/unit"),
                                                         dict(record_id="measure", field="/adopted")])
        self.step.update(clause="1(disz) kasz dida du", literal="kasz dida", code="beer")
        self.apply()
        self.assertEqual(self.item["type_id"], "beer")
        self.assertIsNone(self.measure["adopted"])
        self.assertIsNone(self.term["unit"])

    def test_bare_dida_is_not_a_kasz_compound(self):
        self.raw = b"&P000001 = Test\n1. 1(disz) dug dida\n2. 5(disz) sila3 zi3 kaskal-sze3\n"
        self.record["document"]["source_version"].update(bytes=len(self.raw), sha256=digest(self.raw))
        self.item.update(native_term_id="atf:dug%20dida")
        self.step.update(clause="1(disz) dug dida", literal="dug dida", code="beer")
        with self.assertRaisesRegex(ValueError, "brewing product"):
            self.apply()
