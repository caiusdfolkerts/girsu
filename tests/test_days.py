from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import annotations
from maintenance.storage import digest, encode
from maintenance.validator import days


def dated(phrase, day):
    original = f"&P123456 = Example\n1. {phrase}\n2. iti gu4\n".encode()
    anchors = [dict(id=key, spans=[dict(line=line, token_start=0, token_end=count)])
               for key, line, count in (("a", 2, len(phrase.split())), ("b", 3, 2))]
    date = dict(id="d", kind="calendar", month_name="gu4", day=day, evidence=["b", "a"])
    binding = dict(sha256=digest(original), bytes=len(original))
    return dict(document=dict(source_id="P123456", source_version=binding,
                              evidence=anchors, dates=[date])), original


class DayTests(unittest.TestCase):
    def test_explicit_arithmetic(self):
        for phrase, day in [("zi#-ga# u4 1(u) la2 1(disz)-kam", 9),
                            ("u4 3(u) la2 2(disz@t) kam", 28),
                            ("u4 2(u) 4(disz)-kam", 24),
                            ("u4 3(u)-kam", 30), ("u4 4(disz)-kam", 4)]:
            with self.subTest(phrase=phrase):
                self.assertEqual(list(days.errors(*dated(phrase, day))), [])
                self.assertTrue(list(days.errors(*dated(phrase, 19))))

    def test_no_inference_from_a_range_elapsed_or_disputed_reading(self):
        for phrase in ("u4 1(disz)-kam u4 3(u)-sze3", "u4 3(disz)-kam ba-zal",
                       "u4 1(u) la2 1(disz)?-kam", "[u4] 2(disz)-kam", "u4 1(u)"):
            self.assertFalse(list(days.errors(*dated(phrase, 1))), phrase)
        self.assertFalse(list(days.errors(*dated("u4 2(u)-kam", None))))

    def test_restore_only_the_screened_day_citation(self):
        record, original = dated("u4 1(u) 1(disz)-kam", 11)
        doc = record["document"]
        date = doc["dates"][0]
        date["evidence"] = ["b"]
        pin = digest(encode([doc["source_version"], date, doc["evidence"][0]]))
        mapping = {"P123456": ("d", "a", pin)}
        with patch.object(annotations, "_day_anchors", return_value=mapping):
            changed = deepcopy(record)
            changed["document"]["dates"][0]["day"] = 1
            self.assertFalse(annotations.day_evidence(changed))
            self.assertEqual(len(annotations.day_evidence(record)), 1)
            self.assertEqual(date["evidence"], ["b", "a"])
            self.assertFalse(annotations.day_evidence(record))
            self.assertFalse(list(days.errors(record, original)))
