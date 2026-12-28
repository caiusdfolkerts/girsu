from copy import deepcopy
from unittest import TestCase
from maintenance import receipt_clauses as clauses
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ReceiptClauseTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. 2(disz) udu\n2. 4(disz) udu\n"
                    b"3. ki a-a-ta\n4. na-ni\n5. szu ba-ti\n6. iti GAN2-masz\n")
        b = RecordBuilder("P999998", self.raw)
        b.record["document"]["coverage"]["status"] = "complete"
        part = b.add("parts", dict(kind="tablet", parent_id=None,
                                   line_ranges=[dict(start=1, end=8)]))
        src = b.anchor(4, 1, 2)
        rec = b.anchor(5, 0, 1)
        verb = b.anchor(6, 0, 2)
        month = b.anchor(7, 0, 2)
        date = b.add("dates", dict(kind="calendar", month_name="GAN2-masz", evidence=[month]))
        source = b.mention("person", [src], part, "a-a")
        recipient = b.mention("person", [rec], part, "na-ni")
        for n in (2, 3):
            line = b.anchor(n, 0, 2)
            spec = dict(type_id="sheep", designation=[b.anchor(n, 1, 2)],
                        terms=[b.term([b.anchor(n, 0, 1)], "count")], evidence=[line],
                        rule="entity_count", dimension="count", adopt=True)
            b.quantity_panel(part, "detail", [line], [spec],
                             action=b.action("receipt", "source_asserts_completed", [verb]),
                             participants=[b.link(source, "source", [src]),
                                           b.link(recipient, "recipient", [rec])],
                             dates=[b.link(date, "document_date", [month])])
        self.record = b.record
        self.plan = [clauses._panel(b.record, self.raw)[0]]

    def reject(self, r, plan):
        before = deepcopy(r)
        with self.assertRaises(ValueError):
            clauses.repair(r, plan, self.raw)
        self.assertEqual(before, r)

    def test_share_only_assertion(self):
        old = deepcopy(self.record)
        edit, = clauses.repair(self.record, self.plan, self.raw)
        self.assertEqual(old["entries"], self.record["entries"])
        claim = local_index(self.record)[edit["assessment"]]
        self.assertEqual(claim["impact"], ["permitted_use"])
        self.assertEqual(claim["targets"], [
            dict(record_id=e["action"]["id"], field="/state") for e in old["entries"]])
        self.reject(self.record, self.plan)

    def test_conflicting_context(self):
        for mode in ("party", "act", "scope", "date", "recap", "repeat", "cue"):
            r = deepcopy(self.record)
            first, second = r["entries"]
            if mode == "party":
                second["participants"][1]["ref"] = first["participants"][0]["ref"]
            elif mode == "act":
                first["action"]["state"] = "intended"
            elif mode == "scope":
                second["action"]["evidence"] = second["evidence"]
            elif mode == "date":
                first["dates"][0]["role"] = "entry_date"
            elif mode == "recap":
                second["kind"] = "subtotal"
            elif mode == "repeat":
                second["measurements"][0]["evidence"] = first["measurements"][0]["evidence"]
            else:
                first.pop("action")
            with self.assertRaises(ValueError):
                clauses._panel(r, self.raw)
            self.reject(r, self.plan)

    def test_bound_plan(self):
        self.reject(self.record, self.plan * 2)
        self.reject(self.record, [dict(self.plan[0], line=5)])
        self.reject(self.record, [dict(self.plan[0], actions=["action1"])])
        with self.assertRaises(ValueError):
            clauses.repair(self.record, self.plan, self.raw + b"\n")
