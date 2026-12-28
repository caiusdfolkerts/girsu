from copy import deepcopy
from unittest import TestCase

from maintenance import local_durations
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class LocalDurationTests(TestCase):
    def setUp(self):
        lines = ["&P108623 = Example"] + ["$ blank space"] * 81
        self.plan = []
        for n, line in enumerate((28, 39, 43, 52), 1):
            lines[line - 2 - (2 if line == 52 else 0)] = "1. 1(asz) gur"
            lines[line - 1] = "2. iti 3(disz)-kam"
        lines[-1] = "3. iti 3(disz)-kam"
        self.raw = ("\n".join(lines) + "\n").encode()
        b = RecordBuilder("P108623", self.raw)
        self.record = b.record
        self.record["document"]["evidence"].append(
            dict(id="ev66", spans=[dict(line=82, token_start=0, token_end=2)]))
        measure = dict(id="measure9", subject_ref="e9", function="duration", evidence=["ev66"],
                       adopted=dict(components={"month": "3"}, dimension="time", standard_ref=None))
        b.add("dates", dict(id="date10", kind="duration", measurement_ref="measure9", evidence=["ev66"]))
        for key, link in (("e9", "link16"), ("e8", "link19")):
            b.add("entries", dict(id=key, measurements=[measure] if key == "e9" else [],
                                  dates=[dict(id=link, ref="date10", role="duration", evidence=["ev66"])]))
        for n, line in enumerate((28, 39, 43, 52), 1):
            host = "entry11" if n == 4 else f"entry{n}"
            ev = b.anchor(line, 0, 2)
            link = b.link("date10", "duration", [ev])
            amount = dict(id=f"measure{n}", subject_ref=f"item{n}", function="amount")
            b.add("entries", dict(id=host, evidence=[b.anchor(line - (3 if n == 4 else 1), 0, 2)],
                                  measurements=[amount], items=[dict(id=f"item{n}", type_id="barley")],
                                  dates=[link]))
            self.plan.append([host, link["id"], ev, line, "iti 3(disz)-kam",
                              "Separate duration caption.", f"item{n}", "barley", f"measure{n}"])

    def test_create_distinct_authorities(self):
        changes = local_durations.repair(self.record, self.plan, self.raw)
        index = local_index(self.record)
        self.assertEqual(len({x["result"] for x in changes}), 4)
        self.assertEqual(index["link16"]["ref"], "date10")
        for step, change in zip(self.plan, changes):
            date = index[change["result"]]
            self.assertEqual(date["evidence"], [step[2]])
            self.assertEqual(index[date["measurement_ref"]]["adopted"], index["measure9"]["adopted"])
        with self.assertRaises(ValueError):
            local_durations.repair(self.record, self.plan, self.raw)

    def test_reject_other_occurrence(self):
        plan = deepcopy(self.plan)
        plan[0][2] = "ev66"
        with self.assertRaises(ValueError):
            local_durations.repair(self.record, plan, self.raw)

    def test_require_the_subject_and_closing_links(self):
        for key, field, value in [("item1", "id", "other"), ("item1", "type_id", "bread"),
                                  ("measure1", "subject_ref", "item2"),
                                  ("link16", "role", "entry_date"), ("link19", "role", "entry_date")]:
            record = deepcopy(self.record)
            local_index(record)[key][field] = value
            with self.assertRaises(ValueError):
                local_durations.repair(record, self.plan, self.raw)
