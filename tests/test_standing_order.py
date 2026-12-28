"""Source-ordered held rows and their conditional projections."""

from copy import deepcopy
from unittest import TestCase

from maintenance import option_accounts, standing_order
from maintenance.recaps import _unwritten_positions
from maintenance.author import RecordBuilder
from maintenance.storage import encode
from maintenance.validator import local_index


class StandingOrder(TestCase):
    def setUp(self):
        lines = ["&P999998 = Example", "@tablet", "@obverse", "$ blank space"]
        rows = ["2(disz) udu", "($ blank $) udu-gal", "3(disz) u8", "1(disz) u8",
                "4(disz) u8", "2(disz) udu", "szunigin 5(disz) gub-ba"]
        lines.extend(f"{n}. {row}" for n, row in enumerate(rows, 1))
        self.raw = ("\n".join(lines) + "\n").encode()
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        self.measures = {}
        for n, row in enumerate(rows, 5):
            key = f"m{n}"
            ref = b.anchor(n, 0, len(row.split()))
            blank = n == 6
            item = dict(id=f"i{n}")
            m = dict(id=key, function="amount", subject_ref=item["id"], evidence=[ref],
                     expression=None if blank else dict(terms=[dict(number="1", evidence=[ref])]),
                     adopted=None if blank else dict(dimension="count", components={"count": "1"}))
            self.measures[key] = m
            self.r["entries"].append(dict(id=f"e{n}", kind="total" if n == 11 else "detail",
                                           part_id="tablet", items=[item], measurements=[m]))
        self.prior = ["m5", "m7", "m8", "m9", "m10", "m6"]
        self.ordered = ["m5", "m6", "m7", "m8", "m9", "m10"]
        self.group = dict(id="g", state="partial", member_measurement_ids=self.prior[:],
                          target_measurement_ref="m11")
        self.r["entries"][-1]["membership"] = self.group
        b.qualify([dict(record_id="m6", field=f) for f in ("/expression", "/adopted")],
                  "unresolved", ["permitted_use"], "The number is not written.",
                  self.measures["m6"]["evidence"], null_reason="not_written")
        self.claim = b.qualify([dict(record_id="g", field="/member_measurement_ids")],
                               "well_supported", ["permitted_use"], "The six rows precede the recap.",
                               [m["evidence"][0] for m in self.measures.values()])
        self.step = dict(entry="e11", membership="g", target="m11", prior=self.prior[:],
                         ordered=self.ordered[:], blanks=["m6"],
                         rows=[[n, row] for n, row in enumerate(rows, 5)])
        self.step["pin"] = standing_order._pin(self.r, local_index(self.r), lines, self.step)

    def errors(self):
        return list(_unwritten_positions(self.r))

    def test_move_only_the_existing_blank(self):
        self.assertEqual(self.errors(), ["member_order g"])
        expect = deepcopy(self.r)
        local_index(expect)["g"]["member_measurement_ids"] = self.ordered
        standing_order.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, expect)
        self.assertEqual(self.errors(), [])

    def test_changed_scope_or_blanks_reject_before_write(self):
        for field, value in (("ordered", self.prior), ("blanks", ["m5"]), ("prior", self.ordered)):
            old = encode(self.r)
            with self.assertRaises(ValueError):
                standing_order.repair(self.r, [dict(self.step, **{field: value})], self.raw)
            self.assertEqual(encode(self.r), old)
        self.measures["m6"]["adopted"] = {"dimension": "count", "components": {"count": "0"}}
        old = encode(self.r)
        with self.assertRaises(ValueError):
            standing_order.repair(self.r, [self.step], self.raw)
        self.assertEqual(encode(self.r), old)

    def test_shared_or_multiline_evidence_is_not_a_position(self):
        blank = self.measures["m6"]
        blank["evidence"] = self.measures["m7"]["evidence"][:]
        self.assertEqual(self.errors(), [])
        blank["evidence"] += self.measures["m5"]["evidence"]
        self.assertEqual(self.errors(), [])

    def test_disjoint_tokens_on_one_line(self):
        blank = self.measures["m6"]
        earlier = self.measures["m5"]
        index = local_index(self.r)
        first = index[earlier["evidence"][0]]["spans"][0]
        second = index[blank["evidence"][0]]["spans"][0]
        second.update(line=5, token_start=1, token_end=2)
        first["token_end"] = 1
        self.assertEqual(self.errors(), ["member_order g"])
        self.group["member_measurement_ids"] = self.ordered
        self.assertEqual(self.errors(), [])
        first["token_end"] = 2
        self.group["member_measurement_ids"] = self.prior
        self.assertEqual(self.errors(), [])

    def test_secondary_anchor_does_not_override_written_term(self):
        self.measures["m7"]["evidence"] = self.measures["m11"]["evidence"][:]
        self.assertEqual(self.errors(), [])

    def test_calculated_member_has_no_written_position(self):
        self.measures["m6"]["derivation"] = {"operation": "copy", "input_measurement_ids": ["m5"]}
        self.assertEqual(self.errors(), [])

    def test_partial_option_is_checked_without_adoption(self):
        q = local_index(self.r)[self.claim]
        self.group.update(state="unresolved", member_measurement_ids=None)
        q["targets"].append(dict(record_id="g", field="/state"))
        assignments = [dict(target=t, value=v) for t, v in zip(q["targets"], [self.prior, "partial"])]
        q["alternatives"] = dict(options=[dict(id="o1", assignments=assignments)])
        self.assertEqual(self.errors(), [])
        self.assertEqual(list(option_accounts.errors(self.r)), [f"{self.claim}/o1: member_order g"])
        assignments[0]["value"] = self.ordered
        self.assertEqual(list(option_accounts.errors(self.r)), [])
        self.assertIsNone(self.group["member_measurement_ids"])
