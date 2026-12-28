from copy import deepcopy
from unittest import TestCase

from maintenance import period_words
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class PeriodWordTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. [u4 3(u)-sze3]\n2. iti 1(u) 2(disz)-sze3\n"
                    b"3. iti 1(u) 2(disz)-kam\n4. 1(u) 2(disz)\n")
        editor = RecordBuilder("P999998", self.raw)
        self.plan = []
        for n, length, head, unit in ((2, 2, "[u4", "u4"), (3, 3, "iti", "month"), (4, 3, "iti", "month")):
            full = editor.anchor(n, 0, length)
            operand = editor.anchor(n, 1, length)
            item = editor.item("service", [full])
            term = editor.term([operand], unit)
            expression = editor.expression("native_vector", [term])
            m = dict(id=f"m{n}", subject_ref=item["id"], function="duration",
                     expression=expression, adopted=editor.native_value(expression, "time"))
            date = editor.add("dates", dict(kind="duration", measurement_ref=m["id"]))
            editor.add("entries", dict(evidence=[full], items=[item], measurements=[m]))
            self.plan.append(dict(item=item["id"], measure=m["id"], line=n, anchor=full, type="service",
                                  date=date, operand=operand, number=term["number"],
                                  literal=editor.literal([full]), head=head))
        self.other = editor.anchor(5, 0, 2)
        self.record = editor.record

    def reject(self, plan):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            period_words.repair(self.record, plan, self.raw)
        self.assertEqual(self.record, old)

    def test_select_day_and_month_preserve_operands(self):
        old = deepcopy(self.record)
        period_words.repair(self.record, self.plan[:2], self.raw)
        x = local_index(self.record)
        self.assertEqual(x["item1"]["native_term_id"], "atf:%5Bu4")
        self.assertEqual(x["item2"]["native_term_id"], "atf:iti")
        self.assertEqual(old["document"]["dates"], self.record["document"]["dates"])
        for entry, prior in zip(self.record["entries"], old["entries"]):
            self.assertEqual(entry["measurements"], prior["measurements"])
        self.assertEqual(self.record["entries"][2], old["entries"][2])
        self.reject(self.plan[:2])

    def test_ordinal_and_wrong_occurrence_fail_before_edits(self):
        self.reject(self.plan)
        self.plan[1]["operand"] = self.other
        local_index(self.record)["m3"]["expression"]["terms"][0]["evidence"] = [self.other]
        self.reject(self.plan[:2])

    def test_changed_role_or_held_measure(self):
        x = local_index(self.record)
        x["m3"]["function"] = "amount"
        self.reject(self.plan[:2])
        x["m3"]["function"] = "duration"
        self.record["qualifications"].append(dict(id="q1", support="ambiguous",
                                                  targets=[dict(record_id="m3", field="/function")]))
        self.reject(self.plan[:2])
