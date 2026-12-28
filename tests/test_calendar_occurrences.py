from copy import deepcopy
from unittest import TestCase

from maintenance import calendar_occurrences
from maintenance.author import RecordBuilder


class CalendarNameTests(TestCase):
    def make(self, phrase="mu {d}amar-{d}suen lugal", previous="szu ba-ti", more=""):
        self.raw = f"&P999998 = test\n@tablet\n1. {previous}\n2. {phrase}\n{more}".encode()
        editor = self.editor = RecordBuilder("P999998", self.raw, document_type="receipt")
        self.r = r = editor.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=len(editor.lines) + 1)])]
        ev = editor.anchor(4, 0, len(phrase.split()))
        self.date = dict(id="date", kind="calendar", year_formula=phrase, evidence=[ev])
        r["document"]["dates"].append(self.date)
        link = editor.link("date", "document_date", [ev])
        self.entry = dict(id="entry", part_id="tablet", kind="detail",
                          evidence=[editor.anchor(3, 0, len(previous.split()))], dates=[link])
        r["entries"].append(self.entry)
        self.step = dict(date="date", part="tablet", formula=phrase, line=4)

    def apply(self):
        return calendar_occurrences.repair(self.r, [self.step], self.raw)

    def test_title_on_the_year_occurrence_alone(self):
        self.make()
        before = deepcopy(self.r)
        self.apply()
        name, = self.r["mentions"]
        title, = self.r["relations"]
        self.assertEqual(name["literal"], "{d}amar-{d}suen")
        self.assertEqual(name["kind"], "person")
        self.assertEqual(title["subject_id"], name["id"])
        self.assertEqual(title["value"], dict(code="unclassified", native_term="lugal"))
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["document"]["dates"], before["document"]["dates"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_following_year_does_not_add_a_place_role(self):
        self.make("mu us2-sa ki-masz{ki} ba-hul")
        self.apply()
        self.assertEqual(self.r["mentions"][0]["kind"], "place")
        self.assertFalse(self.r["relations"])
        self.assertNotIn("places", self.entry)
        self.assertEqual(self.r["reasoning"][0]["premise_refs"], ["date"])

    def test_reject_contextual_damage_or_unexamined_formulas(self):
        for phrase in ("mu [ki-masz{ki}] ba-hul", "mu x{ki} ba-hul", "mu ki-masz{ki} lugal",
                       "mu {d}szu-{d}suen lugal uri5{ki}-ma", "mu {d}nanna lugal"):
            self.make(phrase)
            with self.assertRaises(ValueError):
                self.apply()
        self.make(previous="[szu ba-ti")
        with self.assertRaises(ValueError):
            self.apply()
        self.make(more="3. uri5{ki}-ma\n")
        with self.assertRaises(ValueError):
            self.apply()

    def test_existing_occurrence_or_disputed_calendar(self):
        self.make()
        self.editor.mention("person", [self.editor.anchor(4, 1, 2)], "tablet", "{d}amar-{d}suen")
        with self.assertRaises(ValueError):
            self.apply()
        self.make()
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id="date", field="/year_formula")]))
        with self.assertRaises(ValueError):
            self.apply()

    def test_changed_part_calendar_or_plan(self):
        self.make()
        self.entry["dates"][0]["role"] = "reference_date"
        with self.assertRaises(ValueError):
            self.apply()
        self.make()
        self.date["year_formula"] = "{d}amar-{d}suen lugal"
        with self.assertRaises(ValueError):
            self.apply()
        self.make()
        self.step["part"] = "seal"
        with self.assertRaises(ValueError):
            self.apply()
