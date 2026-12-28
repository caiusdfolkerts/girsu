"""Replaying a spelling may neither endorse an option nor erase its evidence."""

from collections import Counter
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import amendments, calendar_keys
from maintenance.storage import canonical, digest, encode


class CalendarKeyTests(TestCase):
    def setUp(self):
        self.text = b"&P000001 = Example\n1. iti sze-sag11-[ku5]\n2. [mu] bad3 mar#-tu ba-du3\n"
        self.year = dict(id="date", field="year_formula", prior="[mu] bad3 mar#-tu ba-du3",
                         new="mu bad3 mar-tu ba-du3")
        self.month = dict(id="date", field="month_name", prior="sze-sag11-[ku5]",
                          new="sze-sag11-ku5", precedent="P000002", precedent_id="d",
                          precedent_hash="a" * 64)
        self.date = dict(id="date", kind="calendar", year_formula=self.year["prior"],
                         month_name=self.month["prior"], day=2, evidence=["m", "y"])
        self.claim = dict(id="q1", reasoning_ref="why", support="well_supported",
                          targets=[dict(record_id="date", field="/month_name")],
                          reading_marks=[dict(condition="restored", evidence_ref="m")])
        self.reason = dict(id="why", evidence_refs=["m"], text="Retain the supplied final ku5.")
        evidence = [dict(id=key, spans=[dict(line=line, token_start=0, token_end=end)])
                    for key, line, end in (("m", 2, 2), ("y", 3, 4))]
        self.record = dict(
            document=dict(source_id="P000001", revision=2, dates=[self.date], evidence=evidence,
                          important_uncertainty=[],
                          source_version=dict(sha256=digest(self.text), bytes=len(self.text))),
            qualifications=[self.claim], reasoning=[self.reason])

    def test_pins(self):
        pins = calendar_keys.decisions()
        counts = Counter()
        for sid, (version, plan) in pins.items():
            self.assertRegex(version, r"^[0-9a-f]{64}$")
            for step in plan:
                counts[step["field"], "option" in step] += 1
                self.assertEqual(step["new"], calendar_keys._spelling(step["prior"]))
                if step["field"] == "month_name":
                    self.assertRegex(step["precedent_hash"], r"^[0-9a-f]{64}$")
                    self.assertNotEqual(sid, step["precedent"])
        self.assertEqual(counts, {("year_formula", False): 1553, ("year_formula", True): 29,
                                  ("month_name", False): 20})

    def test_dispatch_and_preservation(self):
        prior = encode(self.record)
        plan = [self.year, self.month]
        pins = {("P000001", digest(prior)): {"calendar_keys": (calendar_keys.repair, plan)}}
        with patch.object(amendments, "plans", return_value=pins):
            raw, edits = amendments.successor(prior, self.text)
            self.assertIsNone(amendments.successor(raw, self.text))
            self.assertIsNone(amendments.successor(encode(dict(self.record, entries=[])), self.text))
        self.assertEqual(edits["calendar_keys"], plan)
        self.date.update(year_formula=self.year["new"], month_name=self.month["new"])
        self.record["document"].update(revision=3, supersedes=dict(
            source_id="P000001", revision=2, bytes=len(prior), sha256=digest(prior)))
        self.assertEqual(canonical(raw), self.record)

    def options(self):
        self.date["year_formula"] = None
        target = dict(record_id="date", field="/year_formula")
        assignments = [dict(target=target, value=value) for value in (self.year["prior"], "mu us2-sa")]
        options = [dict(id=key, assignments=[a]) for key, a in zip(("first", "second"), assignments)]
        self.record["qualifications"].append(dict(
            id="q2", support="ambiguous", targets=[target],
            alternatives=dict(exhaustive=False, options=options)))
        self.year.update(option="first")
        return assignments

    def test_option_stays_conditional(self):
        first, _ = self.options()
        before = deepcopy(self.record)
        calendar_keys.repair(self.record, [self.year], self.text)
        self.assertEqual(first["value"], self.year["new"])
        first["value"] = self.year["prior"]
        self.assertEqual(self.record, before)

    def test_collision(self):
        _, second = self.options()
        second["value"] = "mu bad3 mar-tu ba-du3#"
        with self.assertRaisesRegex(ValueError, "collapsed"):
            calendar_keys.repair(self.record, [self.year], self.text)

    def test_no_completion_or_expansion(self):
        for old in ("mu [x]", "[mu] ...", "[mu]", "mu <<kar>>", "mu [n]-kam"):
            with self.subTest(old=old), self.assertRaises(ValueError):
                calendar_keys._spelling(old)
        self.assertEqual(calendar_keys._spelling("[mu] {d}szara2# umma{ki}-ta"),
                         "mu {d}szara2 umma{ki}-ta")
        with self.assertRaisesRegex(ValueError, "lexical content"):
            calendar_keys.repair(self.record, [dict(self.year, new="mu us2-sa")], self.text)

    def test_exact_witness_and_unambiguous_date_anchors(self):
        with self.assertRaisesRegex(ValueError, "mismatch"):
            calendar_keys.repair(self.record, [self.year], self.text + b"\n")
        for refs in (["m"], ["y", "y"]):
            self.date["evidence"] = refs
            with self.assertRaisesRegex(ValueError, "no unique literal"):
                calendar_keys.repair(self.record, [self.year], self.text)

    def test_month_requires_its_own_supported_marks_and_precedent(self):
        for edit in (dict(precedent="P000001"), dict(precedent_hash=""), dict(precedent_id="")):
            with self.assertRaisesRegex(ValueError, "precedent"):
                calendar_keys.repair(self.record, [dict(self.month, **edit)], self.text)
        for edit in (dict(support="ambiguous"), dict(reading_marks=[]),
                     dict(reading_marks=[dict(condition="restored", evidence_ref="y")]),
                     dict(reading_marks=[dict(condition="damaged", evidence_ref="m")])):
            record = deepcopy(self.record)
            record["qualifications"][0].update(edit)
            prior = encode(record)
            with self.assertRaisesRegex(ValueError, "assessment"):
                calendar_keys.repair(record, [self.year, self.month], self.text)
            self.assertEqual(encode(record), prior)
        self.reason["evidence_refs"] = ["y"]
        with self.assertRaisesRegex(ValueError, "assessment"):
            calendar_keys.repair(self.record, [self.month], self.text)


class CancellationTests(TestCase):
    def setUp(self):
        self.text = b"&P000001 = Example\n1. mu {<<d>>}en a-<<a>>-ba <<zu>>\n"
        self.key = "mu {<<d>>}en a-<<a>>-ba <<zu>>"
        self.date = dict(id="d", kind="calendar", year_formula=self.key, evidence=["e"])
        ev = dict(id="e", spans=[dict(line=2, token_start=0, token_end=4)])
        self.record = dict(document=dict(source_id="P000001", dates=[self.date], evidence=[ev],
                           source_version=dict(bytes=len(self.text), sha256=digest(self.text))),
                           qualifications=[], reasoning=[])
        self.step = ["d", "year_formula", self.key, "mu en a-ba", "e", None, "Three cancellations."]

    def test_literal_and_hold_evidence_survive(self):
        from maintenance import calendar_deletions
        from maintenance.validator import temporal
        before = deepcopy(self.record["document"]["evidence"])
        self.assertIn("deletion", next(temporal.errors(self.record, self.text)))
        calendar_deletions.repair(self.record, [self.step], self.text)
        self.assertEqual(self.date["year_formula"], "mu en a-ba")
        self.assertEqual(self.record["document"]["evidence"], before)
        q, = self.record["qualifications"]
        self.assertEqual(q["reading_marks"], [dict(condition="editorial_deletion", evidence_ref="e")])
        self.assertFalse(list(temporal.errors(self.record, self.text)))

    def test_no_deletion_outside_marks_or_competing_assignment(self):
        from maintenance import calendar_deletions
        bad = self.step.copy()
        bad[3] = "mu en ba"
        with self.assertRaises(ValueError):
            calendar_deletions.repair(self.record, [bad], self.text)
        self.record["qualifications"].append(dict(id="held", support="ambiguous",
            targets=[dict(record_id="d", field="/year_formula")]))
        with self.assertRaises(ValueError):
            calendar_deletions.repair(self.record, [self.step], self.text)


class MonthControlTests(TestCase):
    def setUp(self):
        from maintenance.author import RecordBuilder
        self.text = b"&P999998 = Example\n1. iti sze-sag11-ku5\n2. iti GAN2-masz\n"
        b = RecordBuilder("P999998", self.text)
        self.date = dict(kind="calendar", month_name="sze-sag11-ku5", evidence=[b.anchor(2, 0, 2)])
        self.key = b.add("dates", self.date)
        self.other = b.anchor(3, 0, 2)
        self.r = b.record

    def check(self, key=None, source="P999998", version=None, value="sze-sag11-ku5"):
        raw = encode(self.r)
        h = digest(raw)
        row = dict(source_id=source, record_json=raw.decode(), original_hash=digest(self.text))
        controls = [(version or h, key or self.key, value)]
        calendar_keys.check_precedents("P999998", controls, {h: row},
                                      {("P999998", digest(self.text)): self.text})

    def test_exact_record_and_evidence(self):
        self.check()
        for change in (dict(version="a"*64), dict(source="P999997"), dict(key="d2"),
                       dict(value="sze-sag11")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(**change)
        self.r["document"]["dates"][0]["evidence"] = [self.other]
        with self.assertRaisesRegex(ValueError, "unattested"):
            self.check()
