"""Scoped local words should never manufacture a commodity or alter a quantity."""

from copy import deepcopy
import unittest

from maintenance import local_designations
from maintenance.storage import decode, digest, encode


def anchor(key, line, left, right):
    return dict(id=key, spans=[dict(line=line, token_start=left, token_end=right)])


class LocalDesignationTests(unittest.TestCase):
    def setUp(self):
        self.raw = b"&P000001 = Test\n1. sze\n2. sze-bi 2(barig)\n"
        self.item = dict(id="i", type_id="barley", designation=["head"], native_term_id="atf:sze")
        self.amount = dict(id="m", function="amount", subject_ref="i",
                           adopted=dict(dimension="capacity", components=dict(barig="2")),
                           expression=dict(id="ex", terms=[dict(id="t", evidence=["amount"])]))
        self.anchors = [anchor("head", 2, 0, 1), anchor("row", 3, 0, 2), anchor("amount", 3, 1, 2)]
        self.record = {
            "document": dict(source_id="P000001", evidence=self.anchors,
                             source_version=dict(bytes=len(self.raw), sha256=digest(self.raw))),
            "entries": [dict(id="e", evidence=["row"], items=[self.item], measurements=[self.amount])],
            "relations": [], "qualifications": [], "reasoning": [],
        }
        self.plan = [["i", "m", ["head"], "sze-bi", 3, 0, None]]

    def apply(self):
        return local_designations.repair(self.record, self.plan, self.raw)

    def test_exact_lexeme_only_and_idempotence(self):
        old = deepcopy(self.record)
        edits = self.apply()
        self.assertEqual(edits, decode(encode(edits)))
        self.assertEqual(edits[0]["prior"], ["head"])
        old["document"]["evidence"].append(anchor("local_word_i", 3, 0, 1))
        old["entries"][0]["items"][0].update(
            designation=["local_word_i"], native_term_id="atf:sze-bi")
        self.assertEqual(self.record, old)
        self.assertEqual(self.apply(), [])
        self.assertEqual(self.record, old)

    def test_reuse_exact_anchor_and_retain_type_assessment(self):
        self.anchors.append(anchor("noun", 3, 0, 1))
        self.item.update(designation=None, native_term_id=None)
        q = dict(id="q", targets=[dict(record_id="i", field="/type_id")],
                 support="well_supported", reasoning_ref="why")
        reason = dict(id="why", text="The barley heading and local sze-bi support barley.")
        self.record["qualifications"].append(q)
        self.record["reasoning"].append(reason)
        self.plan[0][2] = None
        self.plan[0][-1] = digest(encode([[q, reason]]))
        old = deepcopy(self.record)
        self.apply()
        old["entries"][0]["items"][0].update(designation=["noun"], native_term_id="atf:sze-bi")
        self.assertEqual(self.record, old)
        reason["text"] = "No local counterpart noun appears."
        with self.assertRaisesRegex(ValueError, "support"):
            self.apply()

    def test_protect_held_disputed_and_linked_amounts(self):
        for key in ["e", "i", "m", "ex", "t"]:
            with self.subTest(key=key):
                self.record["qualifications"] = [
                    dict(id="q", targets=[dict(record_id=key, field="/type_id")],
                         support="ambiguous", alternatives={}, reasoning_ref="why")]
                self.record["reasoning"] = [dict(id="why")]
                with self.assertRaisesRegex(ValueError, "scope"):
                    self.apply()
        self.record["qualifications"].clear()
        self.record["relations"].append(dict(id="rel", type="repeated_representation", members=["e", "e2"]))
        with self.assertRaisesRegex(ValueError, "scope"):
            self.apply()
        self.record["relations"].clear()
        self.amount["adopted"] = None
        with self.assertRaisesRegex(ValueError, "scope"):
            self.apply()
        self.assertEqual(len(self.anchors), 3)
        self.assertEqual(self.item["designation"], ["head"])

    def test_cannot_repurpose_header_or_change_material(self):
        self.plan[0][4] = 2
        with self.assertRaisesRegex(ValueError, "immediately before"):
            self.apply()
        self.plan[0][4] = 3
        self.item["type_id"] = "silver"
        self.plan[0][3] = "ku3-bi"
        with self.assertRaisesRegex(ValueError, "material"):
            self.apply()
        self.raw += b"3. ku3-bi 1(disz) gin2\n"
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.apply()

    def test_never_take_another_subjects_word(self):
        self.anchors.append(anchor("used", 3, 0, 1))
        self.record["entries"][0]["items"].append(dict(id="other", designation=["used"]))
        before = deepcopy(self.record)
        with self.assertRaisesRegex(ValueError, "immediately before"):
            self.apply()
        self.assertEqual(self.record, before)

    def test_symmetric_occurrences_preserve_discrepancy_and_scope(self):
        self.raw += b"3. sze-bi 3(barig)\n"
        self.record["document"]["source_version"] = dict(bytes=len(self.raw), sha256=digest(self.raw))
        self.anchors.extend([anchor("row2", 4, 0, 2), anchor("amount2", 4, 1, 2)])
        second = deepcopy(self.amount)
        second.update(id="m2", subject_ref="i2",
                      expression=dict(id="ex2", terms=[dict(id="t2", evidence=["amount2"])]))
        second["adopted"]["components"]["barig"] = "3"
        self.record["entries"].append(dict(id="e2", evidence=["row2"],
                                           measurements=[second], items=[dict(self.item, id="i2")]))
        self.record["qualifications"].append(dict(id="q", support="ambiguous",
                                                  targets=[dict(record_id="pair", field="/members")]))
        plan = self.plan + [["i2", "m2", ["head"], "sze-bi", 4, 0, None]]
        for pair in [["m", "m2"], ["e", "e2"]]:
            with self.subTest(pair=pair):
                self.record["relations"] = [dict(id="pair", type="repeated_representation", members=pair)]
                with self.assertRaisesRegex(ValueError, "asymmetric"):
                    self.apply()
                record = deepcopy(self.record)
                edits = local_designations.repair(record, plan, self.raw)
                self.assertEqual(len(edits), 2)
                self.assertNotEqual(edits[0]["result"], edits[1]["result"])
                self.assertEqual(record["qualifications"], self.record["qualifications"])
                self.assertEqual(record["relations"], self.record["relations"])
                for prior, after in zip(self.record["entries"], record["entries"]):
                    self.assertEqual(prior["measurements"], after["measurements"])
                    self.assertEqual(after["items"][0]["native_term_id"], "atf:sze-bi")
