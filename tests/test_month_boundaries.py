from copy import deepcopy
from unittest import TestCase

from maintenance import month_boundaries
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class MonthBoundaryTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. iti szu-numun-ta\n2. iti amar-a-a-si-sze3\n"
                    b"3. iti szu-numun u4 3(disz) ba-zal\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.plan = []
        for n, (key, old, name, ref) in enumerate([
                ("date6", "szu-numun-ta", "szu-numun", "date4:start_ref"),
                ("date5", "iti amar-a-a-si-sze3", "amar-a-a-si", "date4:end_ref"),
                ("date1", "szu-numun u4 3(disz) ba-zal", "szu-numun", "date2:base_ref")], 2):
            ev = b.anchor(n, 0, 5 if n == 4 else 2)
            b.add("dates", dict(id=key, kind="calendar", month_name=old, evidence=[ev]))
            self.plan.append(dict(id=key, prior=old, new=name, evidence=ev, line=n,
                                  clause=b.literal([ev]), control=["P999997", "date1", "c" * 64],
                                  refs=[ref]))
        b.add("dates", dict(id="date4", kind="interval", start_ref="date6", end_ref="date5",
                            evidence=[s["evidence"] for s in self.plan[:2]]))
        b.add("dates", dict(id="date2", kind="relative", base_ref="date1", relation="at_start", evidence=[ev]))
        b.add("dates", dict(id="date3", kind="relative", base_ref="date2", relation="after",
                            offset=dict(unit="day", value="3"), evidence=[ev]))

    def test_keep_month_occurrences_and_offsets(self):
        offset = deepcopy(local_index(self.record)["date3"])
        month_boundaries.repair(self.record, self.plan, self.raw)
        index = local_index(self.record)
        self.assertEqual(index["date3"], offset)
        self.assertEqual(index["date1"]["month_name"], "szu-numun")
        self.assertEqual(index["date6"]["month_name"], "szu-numun")
        self.assertNotEqual(index["date1"]["evidence"], index["date6"]["evidence"])
        self.assertEqual(index["date5"]["month_name"], "amar-a-a-si")
        with self.assertRaises(ValueError):
            month_boundaries.repair(self.record, self.plan, self.raw)

    def test_reject_wrong_direction_or_month(self):
        for changed in (dict(refs=[]), dict(new="szu-numun-ta"), dict(line=3)):
            with self.assertRaises(ValueError):
                month_boundaries.repair(deepcopy(self.record), [dict(self.plan[0], **changed)], self.raw)
