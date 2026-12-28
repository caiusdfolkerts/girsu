from copy import deepcopy
from unittest import TestCase

from maintenance import temporal_options
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class TemporalOptions(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. u4 2(disz)-kam\n"
        b = RecordBuilder("P999998", self.raw)
        anchors = [b.anchor(2, 0, 2)]
        self.record = b.record
        self.day = dict(id="c", kind="calendar", day=2, evidence=anchors)
        self.duration = dict(id="d", kind="duration", measurement_ref="m", evidence=anchors)
        self.record["document"]["dates"] = [self.day, self.duration]
        self.link = dict(id="l", role="reference_date", ref=None, evidence=anchors)
        self.quantity = dict(components=dict(u4="2"), dimension="time", standard_ref=None)
        self.m = dict(id="m", adopted=self.quantity, function="duration", evidence=anchors)
        self.record["entries"] = [dict(id="entry", dates=[self.link], measurements=[self.m])]
        ref = dict(record_id="l", field="/ref")
        opts = [dict(id=k, assignments=[dict(target=ref, value=v)]) for k, v in
                (("first", "c"), ("second", "d"))]
        self.q = dict(id="q", support="unresolved", null_reason="unresolved", targets=[ref],
                      alternatives=dict(exhaustive=True, options=opts))
        carrier = dict(id="s", support="well_supported", targets=[
            dict(record_id="c", field="/day"), dict(record_id="m", field="/function")])
        self.record["qualifications"] = [self.q, carrier]
        self.plan = [dict(claim="q", carrier="s", link="l", calendar="c", duration="d", amount="m",
                          clause="u4 2(disz)-kam", day=2, binding=digest(encode(
                              [self.q, carrier, self.link, self.day, self.duration, self.m])))]

    def test_one_day_or_one_duration(self):
        temporal_options.repair(self.record, self.plan, self.raw)
        self.assertIsNone(self.day["day"])
        self.assertIsNone(self.m["adopted"])
        self.assertIsNone(self.link["ref"])
        assignments = [[a["value"] for a in opt["assignments"]]
                       for opt in self.q["alternatives"]["options"]]
        self.assertEqual(assignments, [["c", 2, None], ["d", None, self.quantity]])

    def test_shared_duration_or_changed_day(self):
        for fault in ("shared", "changed"):
            r = deepcopy(self.record)
            if fault == "shared":
                r["entries"][0]["dates"].append(dict(self.link, id="l2", ref="d"))
            else:
                r["document"]["dates"][0]["day"] = 3
            old = deepcopy(r)
            with self.assertRaises(ValueError):
                temporal_options.repair(r, self.plan, self.raw)
            self.assertEqual(old, r)
