from fractions import Fraction
import unittest

from chronology.arithmetic import endpoint_gap
from chronology.relations import constraints, signed_offset
from chronology.normalize import year_candidates


def relative(base, relation, value=None, unit="day"):
    date = dict(kind="relative", base_ref=base, relation=relation)
    if value is not None:
        date["offset"] = {"unit": unit, "value": str(value)}
    return date


def interval(start, end):
    return dict(kind="interval", start_ref=start, end_ref=end)


class Relationships(unittest.TestCase):
    def test_distinct_ordinal_contexts(self):
        def date(key, **raw):
            return dict(date_id=key, issues=[], kind="calendar", raw=dict(evidence=["e"], **raw),
                        readings=[dict(position=None, certainty="definite")])

        a = date("a", day=1, year_number=1, month_name="szu-numun")
        for year in (2, None):
            b = date("b", day=7, year_number=year, month_name="szu-numun")
            self.assertIsNone(endpoint_gap(a, b, ()))
        b = date("b", day=7, year_number=1, month_name="szu-numun", month_number=4)
        self.assertIsNone(endpoint_gap(a, b, ()))
        a = date("a", month_number=1, year_number=1)
        b = date("b", month_number=4, year_number=2)
        self.assertIsNone(endpoint_gap(a, b, ()))

    def test_strict_and_weak(self):
        dates = {"a": {}, "b": relative("a", "after"), "c": {}, "d": interval("b", "c")}
        derived, = [f for f in constraints(dates) if f.rule == "transitive_order"]
        self.assertEqual((derived.left, derived.right, derived.relation), ("a", "c", "<"))
        self.assertEqual(derived.proof, ("b", "d"))
        self.assertIsNone(derived.gap)
        dates["e"] = interval("c", "a")
        with self.assertRaises(ValueError):
            list(constraints(dates))

    def test_exact_common_origin_only(self):
        dates = {"base": {}, "a": relative("base", "after", "1/3"),
                 "b": relative("base", "before", "1/2"),
                 "c": relative("base", "after", "1/4", "month"),
                 "d": relative(None, "after", 2), "e": relative(None, "after", 5),
                 "f": relative("entry1", "after", 3)}
        extra, = [f for f in constraints(dates) if f.rule == "same_unit_offset_closure"]
        self.assertEqual((extra.left, extra.right, extra.gap), ("b", "a", Fraction(5, 6)))
        dates["g"] = interval("a", "b")
        with self.assertRaises(ValueError):
            list(constraints(dates))

    def test_boundaries_and_zero(self):
        for relation in ("during", "at_start", "at_end"):
            self.assertIsNone(signed_offset(relative("b", relation, 0)))
        self.assertEqual(list(constraints({"a": relative("b", "after", 0), "b": {}})), [])
        with self.assertRaises(ValueError):
            signed_offset(relative("x", "after", -1))

    def test_year_offset(self):
        base = dict(id="d1", kind="calendar", year_formula="mu {d}amar-{d}suen lugal")
        dates = {"d1": base}
        previous = relative("d1", "before", 1, "year")
        hit, = year_candidates(previous, dates)
        self.assertEqual((hit.ruler, hit.year, hit.quality), ("SH", 48, "possible"))
        for value in ("1/2", "0", "120"):
            self.assertFalse(year_candidates(relative("d1", "after", value, "year"), dates))
        base["year_formula"] = "mu ur-bi2-lum{ki} ba-hul"
        hits = year_candidates(relative("d1", "after", 1, "year"), dates)
        self.assertEqual({h[:2] for h in hits}, {("SH", 46), ("AS", 3)})
        self.assertFalse(year_candidates(relative("d1", "after", 44, "year"), dates))
