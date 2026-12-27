"""Item selections use actual spans, including a local repetition or no noun."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import designations
from maintenance.storage import digest, encode


class DesignationTests(TestCase):
    def setUp(self):
        self.text = b"&P123456 = Test\n1. sze\n2. 1(disz) sila3 sze\n3. 2(disz) sila3\n"
        source = dict(bytes=len(self.text), sha256=digest(self.text))
        self.anchors = [
            dict(id="head", spans=[dict(line=2, token_start=0, token_end=1)]),
            dict(id="amt", spans=[dict(line=4, token_start=0, token_end=2)]),
        ]
        self.items = [
            dict(id="i", designation=["head"], native_term_id="atf:sze", type_id="barley"),
            dict(id="j", designation=["amt"], native_term_id="atf:2%28disz%29%20sila3", type_id=None),
        ]
        self.record = dict(
            document=dict(source_id="P123456", source_version=source, evidence=self.anchors),
            entries=[dict(items=self.items, measurements=[dict(id="m", evidence=["amt"])])],
            qualifications=[dict(reasoning_ref="r", targets=[dict(record_id="i", field="/type_id")])],
            reasoning=[dict(id="r", text="The opening supplies the omitted noun.")])
        self.raw = encode(self.record)
        self.edits = dict(
            i=dict(id="i", spans=[dict(line=3, token_start=2, token_end=3)], literal="sze",
                   reason="Local repetition.", reason_id="r", text="The posting repeats the opening sze."),
            j=dict(id="j", spans=[], literal=None, reason="Only an amount survives."))
        plan = {"P123456": (digest(self.raw), self.edits)}
        self.enterContext(patch.object(designations, "decisions", return_value=plan))

    def test_move_or_omit_literal_without_losing_evidence(self):
        before = deepcopy(self.record)
        changes = designations.repair(self.record, self.raw, self.text)
        self.assertEqual([x["result"] for x in changes], [["word_i"], None])
        self.assertIsNone(self.items[1]["native_term_id"])
        self.assertEqual(self.items[0]["native_term_id"], "atf:sze")
        self.assertEqual(self.record["reasoning"][0]["text"], self.edits["i"]["text"])
        self.assertEqual(self.anchors[:2], before["document"]["evidence"])
        self.assertEqual(self.record["entries"][0]["measurements"], before["entries"][0]["measurements"])
        self.assertEqual(self.record["qualifications"], before["qualifications"])
        self.assertFalse(designations.repair(self.record, encode(self.record), self.text))

    def test_mismatch_and_changed_support(self):
        self.assertFalse(designations.repair(self.record, b"other", self.text))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            designations.repair(self.record, self.raw, self.text.replace(b"sze", b"udu"))
        self.edits["i"]["literal"] = "udu"
        with self.assertRaisesRegex(ValueError, "different source wording"):
            designations.repair(self.record, self.raw, self.text)
        self.edits["i"]["literal"] = "sze"
        self.record["qualifications"].append(deepcopy(self.record["qualifications"][0]))
        with self.assertRaisesRegex(ValueError, "dedicated classification"):
            designations.repair(self.record, self.raw, self.text)

    def test_later_selections_are_exhaustive_and_change_a_literal_once(self):
        unknown = dict(self.edits["i"], id="absent")
        with self.assertRaisesRegex(ValueError, "missing item decision"):
            designations.apply(deepcopy(self.record), {"absent": unknown}, self.text)
        expected = deepcopy(self.record)
        designations.repair(expected, self.raw, self.text)
        designations.apply(self.record, self.edits, self.text)
        self.assertEqual(self.record, expected)
        with self.assertRaisesRegex(ValueError, "unchanged designation"):
            designations.apply(self.record, self.edits, self.text)

    def test_existing_anchor_and_id_collision(self):
        self.anchors.append(dict(id="word_i", spans=self.anchors[0]["spans"]))
        with self.assertRaisesRegex(ValueError, "collision"):
            designations.repair(self.record, self.raw, self.text)
        self.anchors[-1] = dict(id="local", spans=self.edits["i"]["spans"])
        designations.repair(self.record, self.raw, self.text)
        self.assertEqual(self.items[0]["designation"], ["local"])
        self.assertEqual(len(self.anchors), 3)
