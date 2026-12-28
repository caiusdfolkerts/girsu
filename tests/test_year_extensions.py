from copy import deepcopy
from unittest import TestCase

from maintenance import year_extensions
from maintenance.author import RecordBuilder


class YearExtensionTests(TestCase):
    def builder(self, lines, sid="P999998"):
        raw = ("&" + sid + " = Example\n" + "\n".join(lines) + "\n").encode()
        self.raw = raw
        self.b = RecordBuilder(sid, raw)
        self.record = self.b.record
        self.doc = self.record["document"]

    def calendar(self, evidence, label="en eridu{ki} ba-hun", month=None):
        value = dict(kind="calendar", evidence=evidence)
        if label:
            value["year_formula"] = label
        if month:
            value["month_name"] = month
        return self.b.add("dates", value)

    def plan(self, key, mode, evidence, lines, label="en eridu{ki} ba-hun", **extra):
        return dict(id=key, mode=mode, prior=label, new="mu " + label, evidence=evidence,
                    lines=lines, **extra)

    def reject(self, plan):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            year_extensions.repair(self.record, plan, self.raw)
        self.assertEqual(self.record, old)

    def apply(self, steps):
        self.assertEqual(year_extensions.repair(self.record, steps, self.raw), steps)
        self.doc = self.record["document"]
        for step in steps:
            date, = [d for d in self.doc["dates"] if d["id"] == step["id"]]
            self.assertEqual(date["year_formula"], step["new"])
        self.reject(steps)

    def test_paired_parts(self):
        self.builder(["1. mu en eridu{ki} ba-hun", "@envelope", "1. mu en eridu{ki} ba-hun"])
        ev = [self.b.anchor(i, 0, 4) for i in (2, 4)]
        self.doc["parts"] = [dict(id="p1", kind="tablet", line_ranges=[dict(start=2, end=3)]),
                             dict(id="p2", kind="envelope", line_ranges=[dict(start=3, end=5)])]
        step = self.plan(self.calendar(ev), "paired", ev, [2, 4])
        self.reject([dict(step, evidence=ev[:1], lines=[2])])
        self.doc["parts"][1]["kind"] = "tablet"
        self.reject([step])
        self.doc["parts"][1]["kind"] = "envelope"
        self.apply([step])

    def test_complete_adjacent_lines(self):
        self.builder(["3. mu en eridu{ki}", "4. ba-hun"])
        ev = [self.b.anchor(2, 0, 3), self.b.anchor(3, 0, 1)]
        step = self.plan(self.calendar(ev), "split", ev, [2, 3])
        self.reject([dict(step, new="mu en eridu{ki} ba-a-hun")])
        self.reject([step, step])
        self.apply([step])

    def test_no_interrupted_or_damaged_continuation(self):
        for bridge, tail in [("@reverse", "ba-hun"), ("", "ba-hun#"), ("", "mu ba-hun")]:
            lines = ["3. mu en eridu{ki}"] + ([bridge] if bridge else []) + ["4. " + tail]
            self.builder(lines)
            last = len(lines) + 1
            ev = [self.b.anchor(2, 0, 3), self.b.anchor(last, 0, len(tail.split()))]
            label = "en eridu{ki} " + tail
            self.reject([self.plan(self.calendar(ev, label), "split", ev, [2, last], label)])

    def test_embedded_shared_caption_is_atomic(self):
        self.builder(["1. nig2-ka9 mu en eridu{ki} ba-hun", "2. iti GAN2-masz"])
        anchor = self.b.anchor(2, 0, 5)
        first = self.calendar([anchor])
        second = self.calendar([anchor, self.b.anchor(3, 0, 2)], month="GAN2-masz")
        steps = [self.plan(k, "embedded", [anchor], [2]) for k in (first, second)]
        self.reject(steps[:1])
        self.reject([steps[0], dict(steps[1], lines=[3])])
        self.apply(steps)

    def test_heading_and_qualified_alternatives(self):
        self.builder(["1. sze mu en eridu{ki} ba-hun"])
        ev = [self.b.anchor(2, 0, 5)]
        old = "sze mu en eridu{ki} ba-hun"
        key = self.calendar(ev, old)
        step = dict(self.plan(key, "heading", ev, [2]), prior=old)
        self.record["qualifications"].append(dict(id="q1", support="ambiguous",
            targets=[dict(record_id=key, field="/year_formula")]))
        self.reject([step])
        self.record["qualifications"].clear()
        self.reject([dict(step, new="mu eridu{ki} ba-hun")])
        self.apply([step])

    def test_month_range(self):
        self.builder(["1. iti GAN2-masz-ta", "2. iti sze-il2-la-sze3", "3. mu en eridu{ki} ba-hun"])
        a, b, y = [self.b.anchor(i, 0, n) for i, n in ((2, 2), (3, 2), (4, 4))]
        start = self.calendar([a, y], month="GAN2-masz")
        end = self.calendar([b, y], month="sze-il2-la")
        period = self.b.add("dates", dict(kind="interval", start_ref=start, end_ref=end,
                                         evidence=[a, b, y]))
        steps = [self.plan(k, "range", [y], [4], period=period) for k in (start, end)]
        self.reject(steps[:1])
        self.doc["dates"][-1]["evidence"].pop()
        self.reject(steps)
        self.doc["dates"][-1]["evidence"].append(y)
        self.apply(steps)

    def test_single_caption_for_month_range(self):
        self.builder(["@tablet"] * 9 + ["2. iti ezem-{d}ba-ba6-ta", "3. diri sze-sag11-ku5-sze3",
                     "4. mu si-ma-num2{ki} ba-hul"], "P207674")
        a, b, y = "ev3", "ev14", "ev4"
        for key, n, size in [(a, 11, 2), (b, 12, 2), (y, 13, 3)]:
            self.b.anchor(n, 0, size)
            self.doc["evidence"][-1]["id"] = key
        label = "si-ma-num2{ki} ba-hul"
        self.doc["dates"] = [
            dict(id="date1", kind="calendar", evidence=[a, y], month_name="ezem-{d}ba-ba6",
                 year_formula=label),
            dict(id="date2", kind="calendar", evidence=[b], month_name="diri sze-sag11-ku5"),
            dict(id="date3", kind="interval", evidence=[a, b], start_ref="date1", end_ref="date2")]
        self.record["entries"] = [dict(id="entry1", dates=[
            dict(id="link5", ref="date3", role="document_date", evidence=[a, b]),
            dict(id="link6", ref="date1", role="reference_date", evidence=[y])])]
        steps = [self.plan(k, "range", [y], [13], label, period="date3") for k in ("date1", "date2")]
        steps[1]["prior"] = None
        self.reject(steps[:1])
        self.record["entries"][0]["dates"][1]["role"] = "entry_date"
        self.reject(steps)
        self.record["entries"][0]["dates"][1]["role"] = "reference_date"
        self.apply(steps)
        self.assertEqual(self.record["entries"][0]["dates"], [
            dict(id="link5", ref="date3", role="document_date", evidence=[a, b, y])])
        self.assertEqual(self.doc["dates"][1]["evidence"], [b, y])
        self.assertEqual(self.record["qualifications"][0]["support"], "well_supported")
