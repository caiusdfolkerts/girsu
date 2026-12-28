"""Only the matching attachment can activate a time proposal."""
from unittest import TestCase

from maintenance import defaults, return_days, selection
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class ReturnDays(TestCase):
    def setUp(self):
        self.raw = (b"&P128491 = Example\n1. 4(disz) sila3 zi3-gu\n2. u4 2(disz)-kam\n"
                    b"3. a-ab-ba-ta [du]-ni\n4. iti sze-sag11-ku5\n")
        b = RecordBuilder("P128491", self.raw)
        self.r = b.record
        for line, n, key in [(2, 3, "ev30"), (3, 2, "ev37"), (4, 2, "ev41"), (5, 2, "ev3")]:
            b.anchor(line, 0, n)
            self.r["document"]["evidence"][-1]["id"] = key
        closing = dict(id="date1", kind="calendar", month_name="sze-sag11-ku5")
        day = dict(id="date2", kind="calendar", day=None, evidence=["ev37"])
        self.r["document"]["dates"] = [closing, day]
        self.link = dict(id="link9", role="entry_date", ref="date2", evidence=["ev37"])
        host = dict(id="e3", measurements=[], items=[dict(id="item3")],
                    dates=[dict(id="link8", role="document_date", ref="date1"), self.link])
        self.r["entries"].append(host)
        rel = dict(id="sea_back", type="unclassified", scope_refs=["e3"])
        self.r["relations"].append(rel)
        day_field = dict(record_id="date2", field="/day")
        opts = [dict(id="option1", assignments=[dict(target=day_field, value=2)])]
        key = b.qualify([day_field, dict(day_field, field="/kind")], "ambiguous", ["meaning"],
                        "Day two or two days.", ["ev37"], null_reason="unresolved",
                        alternatives=dict(exhaustive=False, options=opts))
        q, reason = self.r["qualifications"][0], self.r["reasoning"][0]
        self.plan = [dict(id=key, text="The two proposals are mutually exclusive.",
                          binding=digest(encode([q, reason, host, day, closing, rel])))]

    def test_held_day_and_duration(self):
        return_days.repair(self.r, self.plan, self.raw)
        view = defaults.materialize(selection.envelope(encode(self.r), number=1), self.raw)["record"]
        host = view["entries"][0]
        _, day, duration = view["document"]["dates"]
        self.assertEqual([day["kind"], duration["kind"]], ["calendar", "duration"])
        self.assertIsNone(day["day"])
        self.assertIsNone(host["measurements"][0]["adopted"])
        self.assertEqual(host["dates"][0]["role"], "document_date")
        self.assertIsNone(host["dates"][1]["role"])
        self.assertIsNone(host["dates"][1]["ref"])
        options = self.r["qualifications"][0]["alternatives"]["options"]
        self.assertEqual([[a["value"] for a in opt["assignments"]] for opt in options],
                         [[2, None, "entry_date", "date2"],
                          [None, dict(components=dict(u4="2"), dimension="time", standard_ref=None),
                           "duration", duration["id"]]])

    def test_changed_attachment(self):
        self.link["role"] = "document_date"
        with self.assertRaises(ValueError):
            return_days.repair(self.r, self.plan, self.raw)
