from copy import deepcopy
from unittest import TestCase

from maintenance import year_introductions
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class YearIntroductionTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. mu us2-sa ki-masz{ki} ba-hul mu us2-sa-bi\n"
        self.old = "us2-sa ki-masz{ki} ba-hul mu us2-sa-bi"
        self.new = "mu " + self.old
        self.controls = {}
        pins = []
        for sid in ("P999998", "P999997", "P999996"):
            raw = self.raw.replace(b"P999998", sid.encode())
            b = RecordBuilder(sid, raw)
            ev = b.anchor(2, 0, 6)
            year = self.old if sid == "P999998" else self.new
            key = b.add("dates", dict(kind="calendar", year_formula=year, evidence=[ev]))
            step = dict(id=key, evidence=ev, line=2, token_start=0)
            if sid == "P999998":
                self.record = b.record
                self.plan = [dict(step, prior=self.old, new=self.new, controls=pins)]
            else:
                self.controls[sid] = (raw, b.record)
                pins.append(dict(step, source_id=sid, hash=digest(encode(b.record))))

    def check_controls(self):
        plans = {("P999998", ""): {"year_introductions": (None, self.plan)}}
        by_source = year_introductions.precedent_checks(plans)
        self.assertEqual(set(by_source), set(self.controls))
        for sid, (raw, record) in self.controls.items():
            data = encode(record)
            row = dict(source_id=sid, record_json=data.decode(), original_hash=digest(raw))
            year_introductions.check_precedents(sid, by_source[sid], {digest(data): row},
                                              {(sid, digest(raw)): raw})

    def test_preserve_the_internal_marker(self):
        self.check_controls()
        year_introductions.repair(self.record, self.plan, self.raw)
        date, = self.record["document"]["dates"]
        self.assertEqual(date["year_formula"], self.new)
        with self.assertRaises(ValueError):
            year_introductions.repair(self.record, self.plan, self.raw)

    def test_exact_precedent_span(self):
        self.plan[0]["controls"][1]["token_start"] = 1
        with self.assertRaisesRegex(ValueError, "exact written clause"):
            self.check_controls()

    def test_refuse_changed_controls_and_year(self):
        self.plan[0]["controls"][1]["hash"] = "0" * 64
        with self.assertRaises(ValueError):
            self.check_controls()
        with self.assertRaises(ValueError):
            year_introductions.repair(self.record, [dict(self.plan[0], new="mu us2-sa ki-masz{ki} ba-hul")],
                                      self.raw)
        record = deepcopy(self.record)
        record["qualifications"].append(dict(id="q", support="well_supported",
                                             targets=[dict(record_id="date1", field="/year_formula")]))
        with self.assertRaises(ValueError):
            year_introductions.repair(record, self.plan, self.raw)
