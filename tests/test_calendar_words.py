from copy import deepcopy
from unittest import TestCase

from maintenance import calendar_words
from maintenance.author import RecordBuilder


class CalendarWords(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. [iti (ezem) {d}]li9-si4 KI/KAM?\n"
                    b"2. mu kar2-har{ki} a-ra2 3(disz)-kam-asz ba-hul\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.month = dict(id="date1", kind="calendar", month_name="(ezem) {d}]li9-si4",
                          evidence=[b.anchor(2, 0, 4)])
        self.year = dict(id="date2", kind="calendar", year_formula="kar2-har{ki} a-ra2 3-kam-asz ba-hul",
                         evidence=[b.anchor(3, 1, 5)])
        self.record["document"]["dates"] = [self.month, self.year]
        q = b.qualify([dict(record_id="date1", field="/month_name")], "well_supported",
                      ["evidence_dependence"], "The supplied festival prefix is retained.",
                      self.month["evidence"])
        self.steps = [dict(id="date1", start=0, line=2, field="month_name", claim=q,
                           evidence=self.month["evidence"][0], prior=self.month["month_name"],
                           clause="[iti (ezem) {d}]li9-si4 KI/KAM?", new="(ezem) {d}li9-si4"),
                      dict(id="date2", start=1, line=3, field="year_formula",
                           evidence=self.year["evidence"][0], prior=self.year["year_formula"],
                           clause="kar2-har{ki} a-ra2 3(disz)-kam-asz ba-hul",
                           new="mu kar2-har{ki} a-ra2 3(disz)-kam-asz ba-hul")]

    def test_native_lexical_content(self):
        prior = deepcopy(self.record["qualifications"])
        calendar_words.repair(self.record, self.steps, self.raw)
        self.assertEqual(self.month["month_name"], "(ezem) {d}li9-si4")
        self.assertNotIn("day", self.month)
        self.assertEqual(self.record["qualifications"], prior)
        self.assertEqual(self.year["year_formula"], self.steps[1]["new"])
        self.assertNotIn("year_number", self.year)

    def test_no_completion_or_disputed_key(self):
        for which, change in [(0, "ezem-{d}li9-si4"), (0, "(ezem) {d}li9-si4 KI/KAM"),
                              (1, "mu kar2-har{ki} a-ra2 2(disz)-kam-asz ba-hul")]:
            steps = deepcopy(self.steps)
            steps[which]["new"] = change
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                calendar_words.repair(self.record, steps, self.raw)
            self.assertEqual(self.record, before)
        self.record["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            calendar_words.repair(self.record, self.steps, self.raw)
