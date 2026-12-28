from copy import deepcopy
from unittest import TestCase

from maintenance import period_introductions as periods
from maintenance.author import RecordBuilder


class PeriodIntroductionsTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. mu alpha-ta\n2. mu beta-sze3\n"
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        a, z = [b.anchor(i, 0, 2) for i in (2, 3)]
        self.dates = self.r["document"]["dates"]
        self.dates.extend([
            dict(id="start", kind="calendar", year_formula="alpha", evidence=[a]),
            dict(id="end", kind="calendar", year_formula="beta", evidence=[z]),
            dict(id="period", kind="interval", start_ref="start", end_ref="end", evidence=[a, z])])
        self.plan = [dict(id=d["id"], period="period", line=n, anchor=d["evidence"][0],
                          prior=d["year_formula"], new="mu " + d["year_formula"], retained=False)
                     for n, d in enumerate(self.dates[:2], 2)]
        self.bind()

    def bind(self):
        for p in self.plan:
            p["binding"] = periods.binding(self.r, p)

    def test_distinct_years_and_preserved_native_endings(self):
        for retained in (False, True):
            with self.subTest(retained=retained):
                if retained:
                    for date, p, suffix in zip(self.dates[:2], self.plan, ("-ta", "-sze3")):
                        date["year_formula"] += suffix
                        p.update(prior=date["year_formula"], new="mu " + date["year_formula"],
                                 retained=True)
                    self.bind()
                changed = deepcopy(self.r)
                periods.repair(changed, self.plan, self.raw)
                self.assertEqual(changed["document"]["dates"][-1], self.dates[-1])
                for d, p in zip(changed["document"]["dates"][:2], self.plan):
                    self.assertEqual(d["year_formula"], p["new"])
                    d["year_formula"] = p["prior"]
                self.assertEqual(self.r, changed)

    def test_no_partial_interval(self):
        with self.assertRaises(ValueError):
            periods.repair(self.r, self.plan[:1], self.raw)

    def test_occurrence_and_evidence_guards(self):
        for change in (dict(occurrence={}), dict(evidence=self.dates[0]["evidence"])):
            with self.subTest(change=change):
                self.dates[1].update(change)
                self.bind()
                before = deepcopy(self.r)
                with self.assertRaises(ValueError):
                    periods.repair(self.r, self.plan, self.raw)
                self.assertEqual(self.r, before)
                self.dates[1].pop("occurrence", None)
