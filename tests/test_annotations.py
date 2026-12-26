from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import annotations
from maintenance.storage import digest, encode


class AnnotationTests(unittest.TestCase):
    def test_require_the_whole_dating_line_to_be_unmarked(self):
        for month in ("gu4", "gu4#", "gu4?", "[gu4]", "gu4 x"):
            atf = f"&P123456 = Test\n1. iti {month}\n".encode()
            doc = dict(source_id="P123456", source_version=dict(bytes=len(atf), sha256=digest(atf)),
                       evidence=[dict(id="ev", spans=[dict(line=2, token_start=1, token_end=2)])],
                       dates=[dict(id="d", month_name=month.split()[0], evidence=["ev"])])
            note = dict(id="r", text=annotations._DATE_NOTE, evidence_refs=["ev"])
            q = dict(id="q", support="well_supported", reasoning_ref="r",
                     targets=[dict(record_id="d", field="/month_name")])
            r = dict(document=doc, reasoning=[note], qualifications=[q])
            original = deepcopy(r)
            changes = annotations.date_notes(r, atf)
            if month == "gu4":
                self.assertEqual(len(changes), 1)
                self.assertNotIn("damaged", note["text"])
                self.assertFalse(annotations.date_notes(r, atf))
                self.assertEqual(doc, original["document"])
            else:
                self.assertEqual(r, original)
                self.assertFalse(changes)

    def test_reading_does_not_adopt_the_amount(self):
        m = dict(id="m", adopted=None, expression=dict(terms=[dict(id="t", number="1")]))
        q = dict(id="q", reasoning_ref="r", support="well_supported",
                 targets=[dict(record_id="m", field="/adopted")])
        note = dict(id="r", text="The written component survives.")
        hold = dict(id="h", support="unresolved", null_reason="unreadable",
                    targets=deepcopy(q["targets"]))
        doc = dict(source_id="P123456", source_version={"sha256": "x"})
        r = dict(document=doc, measurements=[m], qualifications=[q, hold], reasoning=[note])
        pin = digest(encode([doc["source_version"], m, q, note]))
        with patch.object(annotations, "_screened", return_value={"P123456": {"q": ("m", pin)}}):
            absent = deepcopy(r)
            absent["qualifications"].pop()
            self.assertFalse(annotations.expression_targets(absent))
            changed = deepcopy(r)
            changed["reasoning"][0]["text"] = "A different reading."
            self.assertFalse(annotations.expression_targets(changed))
            self.assertEqual(len(annotations.expression_targets(r)), 1)
            self.assertEqual(q["targets"][0]["field"], "/expression")
            self.assertEqual(hold["targets"][0]["field"], "/adopted")
            self.assertIsNone(m["adopted"])
            self.assertFalse(annotations.expression_targets(r))
