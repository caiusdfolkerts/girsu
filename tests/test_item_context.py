from copy import deepcopy
import unittest

from maintenance import item_context
from maintenance.storage import digest, encode


class ItemContextTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. 2(disz) siki#-bi\n2. 1(disz)\n3. 1(disz) siki-bi\n"
        self.item = dict(id="wool", designation=["word"], native_term_id="atf:siki%23-bi", type_id="unclassified")
        self.amount = dict(id="number", subject_ref="wool", function="amount", adopted=None)
        self.doc = dict(source_id="P000001", evidence=[dict(id="word", spans=[dict(
            line=2, token_start=1, token_end=2)])], source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)))
        self.record = dict(document=self.doc, qualifications=[], reasoning=[],
                           entries=[dict(id="entry", items=[self.item], measurements=[self.amount])])
        self.step = ["wool", ["number"], "unclassified", ["word"], "atf:siki%23-bi",
                     None, None, "Wool is inferred from the parallel row."]
        self.targets = [["wool", "/type_id"], ["wool", "/attributes/material/value"]]
        self.group = dict(items=[self.step], anchors=[],
                          grounds=[["q", "r", None, self.targets, ["word"], "Retain the marked material as a comparison."]])

    def apply(self):
        return item_context.repair(self.record, self.group, self.raw)

    def test_inferred_wool_preserves_exact_spelling_and_quantity_hold(self):
        number = deepcopy(self.amount)
        self.apply()
        self.assertIsNone(self.item["designation"])
        self.assertIsNone(self.item["native_term_id"])
        self.assertEqual(self.item["attributes"]["material"], dict(value="atf:siki%23-bi", evidence=["word"]))
        self.assertEqual(self.amount, number)

    def test_material_needs_its_own_support(self):
        self.targets.pop()
        with self.assertRaisesRegex(ValueError, "material"):
            self.apply()

    def test_do_not_override_a_class_hold(self):
        self.record["qualifications"].append(dict(id="hold", support="ambiguous",
            targets=[dict(record_id="wool", field="/type_id")]))
        with self.assertRaisesRegex(ValueError, "changed item"):
            self.apply()

    def test_local_word_distinct_from_earlier_marked_one(self):
        self.step[5:] = [["local"], "atf:siki-bi", "Independent local occurrence."]
        self.group.update(grounds=[], anchors=[["local", dict(line=4, token_start=1, token_end=2), "siki-bi"]])
        self.apply()
        self.assertEqual(self.item["designation"], ["local"])
        self.assertEqual(self.item["native_term_id"], "atf:siki-bi")
        self.assertEqual(len(self.doc["evidence"]), 2)

    def test_changed_word_or_measure_cannot_replay(self):
        self.step[1] = ["someone_else"]
        with self.assertRaisesRegex(ValueError, "subject"):
            self.apply()
        self.group["anchors"] = [["wrong", dict(line=2, token_start=1, token_end=2), "siki-bi"]]
        with self.assertRaisesRegex(ValueError, "source span"):
            self.apply()

    def test_shared_or_changed_reasons_cannot_be_replaced(self):
        q = dict(id="q", support="well_supported", reasoning_ref="r", targets=[])
        note = dict(id="r", text="Prior reading.", evidence_refs=["word"])
        self.group["grounds"][0][2] = digest(encode([q, note]))
        self.record.update(qualifications=[q, dict(q, id="other")], reasoning=[note])
        with self.assertRaisesRegex(ValueError, "shared"):
            self.apply()
        self.record["qualifications"].pop()
        note["text"] = "Already revised."
        with self.assertRaisesRegex(ValueError, "changed"):
            self.apply()
