from copy import deepcopy
from unittest import TestCase

from maintenance import interval_occurrences
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class IntervalOccurrenceTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. iti amar-a-a-si\n2. iti amar-a-a-si-ta\n3. iti sze-sag11-ku5-sze3\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        old = b.anchor(2, 0, 2)
        clause = b.anchor(3, 0, 2)
        other = b.anchor(4, 0, 2)
        month = b.add("dates", dict(kind="calendar", month_name="amar-a-a-si", evidence=[old]))
        finish = b.add("dates", dict(kind="calendar", month_name="sze-sag11-ku5", evidence=[other]))
        span = b.add("dates", dict(kind="interval", start_ref=month, end_ref=finish,
                                    evidence=[clause, other]))
        self.step = dict(old=month, form="month_name", value="amar-a-a-si", prior=[old],
                         field="start_ref", sites=[span], source="iti amar-a-a-si",
                         evidence=clause, line=3, clause="iti amar-a-a-si-ta",
                         reason="The opening month is repeated in the range.")

    def test_select_the_local_occurrence(self):
        interval_occurrences.repair(self.record, [self.step], self.raw)
        i = local_index(self.record)
        interval = i[self.step["sites"][0]]
        self.assertNotEqual(interval["start_ref"], self.step["old"])
        self.assertEqual(i[interval["start_ref"]]["evidence"], [self.step["evidence"]])
        self.assertEqual(i[self.step["old"]]["evidence"], self.step["prior"])
        with self.assertRaises(ValueError):
            interval_occurrences.repair(self.record, [self.step], self.raw)

    def test_require_the_distinct_boundary(self):
        for change in (dict(line=2), dict(value="sze-sag11-ku5"), dict(field="end_ref"), dict(field="base_ref")):
            with self.assertRaises(ValueError):
                interval_occurrences.repair(deepcopy(self.record), [dict(self.step, **change)], self.raw)
        self.record["qualifications"].append(dict(id="q", support="ambiguous", targets=[
            dict(record_id=self.step["sites"][0], field="/start_ref")]))
        with self.assertRaises(ValueError):
            interval_occurrences.repair(self.record, [self.step], self.raw)

    def test_refuse_opposite_direction(self):
        wrong = self.raw.replace(b"amar-a-a-si-ta", b"amar-a-a-si-sze3")
        record = deepcopy(self.record)
        record["document"]["source_version"] = RecordBuilder("P999998", wrong).record["document"]["source_version"]
        with self.assertRaises(ValueError):
            interval_occurrences.repair(record, [dict(self.step, clause="iti amar-a-a-si-sze3")], wrong)
        record = deepcopy(self.record)
        interval = local_index(record)[self.step["sites"][0]]
        interval["start_ref"], interval["end_ref"] = interval["end_ref"], interval["start_ref"]
        with self.assertRaises(ValueError):
            interval_occurrences.repair(record, [dict(self.step, field="end_ref")], self.raw)
