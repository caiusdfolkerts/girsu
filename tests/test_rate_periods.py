from copy import deepcopy
from unittest import TestCase

from maintenance import rate_periods
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RatePeriodTests(TestCase):
    def setUp(self):
        self.raw = (b"&P378374 = fixture\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. geme2 4(disz)-e u4 1(disz)-a 2(disz) szu-si i3-tuku5-tuku5\n")
        b = RecordBuilder("P378374", self.raw)
        self.r = r = b.record
        for key, start, end in [("whole", 0, 7), ("day", 3, 4), ("output", 4, 6)]:
            b.add("evidence", dict(id=key, spans=[dict(line=5, token_start=start, token_end=end)]))

        def expression(key, unit, value):
            term = dict(id="term_" + key, number=value, op="add", unit=unit, evidence=[key])
            return dict(id="expr_" + key, rule="native_vector", terms=[term])

        b.add("dates", dict(id="date", kind="duration", measurement_ref="period", evidence=["day"]))
        day = dict(dimension="time", components={"u4": "1"}, standard_ref=None)
        duration = dict(id="period", function="duration", expression=expression("day", "u4", "1"),
                        adopted=day, evidence=["day"])
        denominator = dict(dimension="count", components={"count": "4"}, standard_ref=None)
        numerator = dict(dimension="length", components={"atf:szu-si": "2"}, standard_ref=None)
        rate = dict(id="rate", function="rate", expression=expression("output", "atf:szu-si", "2"),
                    adopted=dict(denominator=denominator, numerator=numerator, population_ref="crew",
                                 time_basis_ref="date"), evidence=["whole"])
        r["entries"].append(dict(id="entry", measurements=[duration, rate], items=[dict(id="crew")]))
        r["qualifications"].append(dict(id="claim", support="well_supported", reasoning_ref="note",
            impact=["meaning"], targets=[dict(record_id="rate", field="/adopted/denominator")]))
        r["reasoning"].append(dict(id="note", evidence_refs=["whole"],
                                   text="The female crew and one-day basis govern the output."))
        self.ix = local_index(r)
        self.plan = [rate_periods._step(r, self.ix, self.raw.decode().splitlines(), "rate", "claim")]

    def reject(self, raw=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            rate_periods.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, before)

    def test_one_day_applies_to_the_whole_crew(self):
        expected = deepcopy(self.r)
        expected["qualifications"][0]["targets"].append(dict(record_id="rate", field="/adopted/time_basis_ref"))
        rate_periods.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, expected)
        self.reject()

    def test_basis_must_cover_day_and_output(self):
        self.ix["note"]["evidence_refs"] = ["output"]
        self.reject()

    def test_reject_changed_duration_or_denominator(self):
        self.ix["period"]["adopted"]["components"]["u4"] = "2"
        self.reject()
        self.ix["period"]["adopted"]["components"]["u4"] = "1"
        self.ix["rate"]["adopted"]["denominator"]["components"]["count"] = "1"
        self.reject()

    def test_no_extension_of_disputed_claim(self):
        self.ix["claim"]["support"] = "unresolved"
        self.reject()

    def test_reject_changed_source_and_plan(self):
        self.reject(self.raw + b" ")
        self.plan[0]["lines"][1] = 4
        self.reject()
