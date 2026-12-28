from copy import deepcopy
import unittest
from unittest.mock import patch

from maintenance import annotations
from maintenance.storage import digest, encode
from maintenance.validator import temporal


def dated(phrase, day):
    original = f"&P123456 = Example\n1. {phrase}\n2. iti gu4\n".encode()
    anchors = [dict(id=key, spans=[dict(line=line, token_start=0, token_end=count)])
               for key, line, count in (("a", 2, len(phrase.split())), ("b", 3, 2))]
    date = dict(id="d", kind="calendar", month_name="gu4", day=day, evidence=["b", "a"])
    binding = dict(sha256=digest(original), bytes=len(original))
    return dict(document=dict(source_id="P123456", source_version=binding,
                              evidence=anchors, dates=[date])), original


class TemporalTests(unittest.TestCase):
    def test_calendar_signs_do_not_make_a_second_count(self):
        record, original = dated("u4 2(u) 6(disz)-kam", 26)
        span = dict(line=2, token_start=1, token_end=3)
        record["document"]["evidence"].append(dict(id="n", spans=[span]))
        value = dict(dimension=None, components=dict(count="26"))
        measure = dict(adopted=value, expression=dict(terms=[dict(id="t", evidence=["n"])]))
        record["entries"] = [dict(measurements=[measure])]
        self.assertIn("calendar day", next(temporal.errors(record, original)))
        measure["adopted"] = None
        self.assertFalse(list(temporal.errors(record, original)))
        measure["adopted"] = value
        record["document"]["dates"][0]["day"] = None
        self.assertFalse(list(temporal.errors(record, original)))

    def test_loss_signs_are_not_calendar_designations(self):
        record, original = dated("mu# [...]", None)
        date = record["document"]["dates"][0]
        for field, value in [("year_formula", "mu# [...]"), ("year_formula", "[mu ...] x [(x)]"),
                             ("year_formula", "[mu] x x [...]"), ("month_name", "[iti? ...]"),
                             ("year_formula", "[...]{ki#} [...]"), ("year_formula", "mu {d}x"),
                             ("month_name", "x x x")]:
            date[field] = value
            self.assertIn(field, next(temporal.errors(record, original)))
            date[field] = None
            self.assertFalse(list(temporal.errors(record, original)))
        date.update(year_formula="mu en [...] x{ki}", month_name="iti gu4# [...]")
        self.assertFalse(list(temporal.errors(record, original)))
        change = dict(target=dict(record_id="d", field="/year_formula"), value="mu x")
        option = dict(id="o", assignments=[change])
        record["qualifications"] = [dict(id="q", alternatives=dict(options=[option]))]
        self.assertIn("q/o/d/year_formula", next(temporal.errors(record, original)))

    def test_ordinal_count_collision_uses_source_position(self):
        for marker in ("a-ra2", "[a]-ra2#"):
            record, original = dated(f"2(disz)-kam {marker} 2(disz)-kam", None)
            doc = record["document"]
            doc["evidence"][0]["spans"][0]["token_start"] = 1
            span = dict(line=2, token_start=2, token_end=3)
            doc["evidence"].append(dict(id="c", spans=[span]))
            term = dict(id="t", evidence=["c"])
            measure = dict(adopted=dict(dimension="count"), expression=dict(terms=[term]))
            record["entries"] = [dict(occurrence=dict(value="2", evidence=["a"])),
                                 dict(measurements=[measure])]
            self.assertIn("occurrence ordinal", next(temporal.errors(record, original)))
            span.update(token_start=0, token_end=1)
            self.assertFalse(list(temporal.errors(record, original)))
            span.update(token_start=2, token_end=3)
            del record["entries"][0]["occurrence"]
            self.assertFalse(list(temporal.errors(record, original)))

    def test_explicit_arithmetic(self):
        for phrase, day in [("zi#-ga# u4 1(u) la2 1(disz)-kam", 9),
                            ("u4 3(u) la2 2(disz@t) kam", 28),
                            ("u4 2(u) 4(disz)-kam", 24),
                            ("u4 3(u)-kam", 30), ("u4 4(disz)-kam", 4)]:
            with self.subTest(phrase=phrase):
                self.assertEqual(list(temporal.errors(*dated(phrase, day))), [])
                self.assertTrue(list(temporal.errors(*dated(phrase, 19))))

    def test_no_inference_from_a_range_elapsed_or_disputed_reading(self):
        for phrase in ("u4 1(disz)-kam u4 3(u)-sze3", "u4 3(disz)-kam ba-zal",
                       "u4 1(u) la2 1(disz)?-kam", "[u4] 2(disz)-kam", "u4 1(u)"):
            self.assertFalse(list(temporal.errors(*dated(phrase, 1))), phrase)
        self.assertFalse(list(temporal.errors(*dated("u4 2(u)-kam", None))))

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
            self.assertFalse(list(temporal.errors(record, original)))
