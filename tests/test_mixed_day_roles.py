from copy import deepcopy
from unittest import TestCase

from maintenance import mixed_day_roles
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class MixedDayRoleTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. u4 1(disz)-kam\n2. u4 2(disz)-kam\n"
                    b"3. iti amar-a-a-si\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        part = b.add("parts", dict(kind="tablet", line_ranges=[dict(start=1, end=5)]))
        close = b.anchor(4, 0, 2)
        form = dict(kind="calendar", month_name="amar-a-a-si")
        self.plan = dict(closing=[close], closing_text=["iti amar-a-a-si"], form=form,
                         days=[], ref=None, reason="Two local postings share the closing month.")
        for day in (1, 2):
            ev = b.anchor(day + 1, 0, 2)
            key = b.add("dates", dict(form, day=day, evidence=[ev, close]))
            link = b.link(key, "document_date", [close])
            host = b.add("entries", dict(part_id=part, dates=[link]))
            self.plan["days"].append([key, day, ev, f"u4 {day}(disz)-kam", day + 1,
                                      [[host, link["id"]]]])

    def test_preserve_local_days_and_share_the_close(self):
        before = deepcopy(self.record["document"]["dates"])
        edits = mixed_day_roles.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record["document"]["dates"][:2], before)
        i = local_index(self.record)
        self.assertEqual(len({e["closure"] for e in edits}), 1)
        for e in edits:
            self.assertEqual(i[e["id"]]["role"], "entry_date")
            self.assertEqual(i[e["id"]]["evidence"], i[e["ref"]]["evidence"])
            self.assertEqual(i[e["documentary"]]["role"], "document_date")
            self.assertEqual(i[e["closure"]]["evidence"], self.plan["closing"])
        with self.assertRaises(ValueError):
            mixed_day_roles.repair(self.record, self.plan, self.raw)

    def test_refuse_wrong_occurrence_or_disputed_link(self):
        for field in (1, 2, 4):
            changed = deepcopy(self.plan)
            changed["days"][1][field] = changed["days"][0][field]
            with self.assertRaises(ValueError):
                mixed_day_roles.repair(deepcopy(self.record), changed, self.raw)
        lid = self.plan["days"][1][-1][0][1]
        self.record["qualifications"].append(dict(id="q", support="ambiguous",
                                                  targets=[dict(record_id=lid, field="/role")]))
        with self.assertRaises(ValueError):
            mixed_day_roles.repair(self.record, self.plan, self.raw)
