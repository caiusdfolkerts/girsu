from copy import deepcopy
from unittest import TestCase

from maintenance import mixed_stock
from maintenance.author import RecordBuilder


class MixedStockTests(TestCase):
    def setUp(self):
        caption = "szunigin-ba 3(gesz2) 1(u) 6(disz) ab2 gu4 hi-a"
        self.raw = f"&P999998 = Example\n1. {caption}\n".encode()
        builder = RecordBuilder("P999998", self.raw)
        self.r = builder.record
        ref = builder.anchor(2, 4, 7)
        heads = {word: builder.anchor(2, i, i + 1) for i, word in enumerate(("ab2", "gu4"), 4)}
        members = []
        for i, count in enumerate(("113", "18", "10", "9", "12", "18", "16", "196")):
            head = "gu4" if i in (4, 6) else "ab2"
            sex = dict(value="atf:" + head, evidence=[heads[head]])
            item = dict(id=f"i{i}", attributes={"sex": sex})
            amount = dict(id=f"m{i}", subject_ref=item["id"], function="amount",
                          adopted=dict(components=dict(count=count)))
            entry = dict(id=f"e{i}", kind="subtotal", items=[item], measurements=[amount])
            self.r["entries"].append(entry)
            if i < 7:
                members.append(amount["id"])
        item.update(type_id="unclassified", designation=[ref], native_term_id="atf:ab2%20gu4%20hi-a")
        entry.update(kind="total", membership=dict(id="group", state="complete",
                     target_measurement_ref="m7", member_measurement_ids=members))
        for key, field in (("i7", "/type_id"), ("group", "/member_measurement_ids")):
            self.r["qualifications"].append(dict(id="q" + key, support="well_supported",
                                               targets=[dict(record_id=key, field=field)]))
        self.step = dict(entry="e7", item="i7", measure="m7", line=2, words=caption.split(),
                         designation=ref, first=heads["ab2"], members=members[:],
                         claims=["qi7", "qgroup"], reason="Both cattle classes appear in the total.")

    def test_only_total_loses_single_sex(self):
        expected = deepcopy(self.r)
        del expected["entries"][-1]["items"][0]["attributes"]
        mixed_stock.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, expected)

    def test_reject_partial_or_disputed_and_changed_constituents(self):
        for change in (
            lambda r: r["entries"][-1]["membership"].update(state="partial"),
            lambda r: r["qualifications"][0].update(support="ambiguous"),
            lambda r: r["qualifications"][0]["targets"][0].update(field="/attributes/sex/value"),
            lambda r: r["entries"][4]["items"][0]["attributes"]["sex"].update(value="atf:ab2"),
            lambda r: r["entries"][-1]["items"][0].update(native_term_id="atf:ab2"),
        ):
            record = deepcopy(self.r)
            change(record)
            expected = deepcopy(record)
            with self.assertRaises(ValueError):
                mixed_stock.repair(record, [self.step], self.raw)
            self.assertEqual(record, expected)
