from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import fragments
from maintenance.storage import digest, encode


def fixture(phrase="[...] x"):
    raw = f"&P123456 = Document\n1. {phrase}\n2. dub-sar\n".encode()
    doc = dict(source_id="P123456", source_version=dict(bytes=len(raw), sha256=digest(raw)),
               evidence=[dict(id=k, spans=[dict(line=line, token_start=0, token_end=1)])
                         for k, line in [("loss", 2), ("title", 3)]])
    entry = dict(id="e", kind="detail", evidence=["loss"], dates=[dict(ref="date1")],
                 action=dict(id="a", type="reference", state="stated", evidence=["loss"]))
    q = dict(id="q", support="unresolved", null_reason="unreadable",
             targets=[dict(record_id="a", field="/type")])
    return dict(document=doc, entries=[entry], qualifications=[q]), raw


class FragmentTests(unittest.TestCase):
    def repair(self, record, original, extend="-"):
        raw = encode(record)
        plan = {"P123456": (digest(raw), 1, extend)}
        with patch.object(fragments, "decisions", return_value=plan):
            altered = deepcopy(record)
            altered["document"]["revision"] = 2
            self.assertFalse(fragments.repair(altered, encode(altered), original))
            self.assertEqual(len(fragments.repair(record, raw, original)), 1)
            self.assertFalse(fragments.repair(record, encode(record), original))
            self.assertFalse(list(fragments.errors(record, original)))

    def test_loss_only_anchor_despite_qualification(self):
        for phrase in ("[...]", "x x", "[x-x?]-x-x", "x-[...]", "[...] x [x]"):
            self.assertTrue(list(fragments.errors(*fixture(phrase))))
        for phrase in ("[...] dub-sar", "x 1(disz)", "[...] ba-ti", "x-ni", "[du]"):
            self.assertFalse(list(fragments.errors(*fixture(phrase))))

    def test_keep_unknown_fragment_and_attachments_without_asserting_a_reference(self):
        record, original = fixture()
        other = dict(record_id="other", field="/action")
        shared = dict(id="shared", support="well_supported",
                      targets=[dict(record_id="e", field="/action"), other])
        record["qualifications"].append(shared)
        self.repair(record, original)
        entry, = record["entries"]
        self.assertNotIn("action", entry)
        self.assertEqual(entry["dates"], [dict(ref="date1")])
        self.assertEqual(entry["evidence"], ["loss"])
        q = record["qualifications"][0]
        self.assertEqual(q["targets"], [dict(record_id="e", field="/kind")])
        self.assertNotIn("null_reason", q)
        self.assertEqual(q["reading_marks"], [dict(condition="unreadable", evidence_ref="loss")])
        self.assertEqual(shared["targets"], [other])

    def test_shared_hold_preserves_remaining_null_reason(self):
        record, original = fixture()
        q, = record["qualifications"]
        record["relations"] = [dict(id="r", value=dict(code=None))]
        q["targets"].append(dict(record_id="r", field="/value/code"))
        self.repair(record, original)
        self.assertEqual(q["null_reason"], "unreadable")
        self.assertEqual(q["targets"][1]["record_id"], "r")

    def test_preserve_separate_legend_evidence(self):
        record, original = fixture()
        record["qualifications"].clear()
        entry, = record["entries"]
        entry["evidence"].append("title")
        self.repair(record, original, extend="e")
        self.assertEqual(entry["action"]["evidence"], ["loss", "title"])
