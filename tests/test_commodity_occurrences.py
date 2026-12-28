from copy import deepcopy
from unittest import TestCase

from maintenance import commodity_occurrences
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CommodityOccurrenceTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. 1(asz) sze gur\n2. sze-numun-bi 1(asz) gur\n"
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        old = b.anchor(2, 1, 2)
        clause = b.anchor(3, 0, 3)
        item = b.item("barley", [old])
        term = dict(id="term1", evidence=[b.anchor(3, 1, 2)], number="1", unit="gur", op="add")
        measure = dict(id="m1", subject_ref=item["id"], function="amount",
                       expression=dict(id="expr1", terms=[term]))
        e = b.add("entries", dict(kind="subtotal", evidence=[clause], items=[item],
                                  measurements=[measure]))
        rel = b.add("relations", dict(type="unclassified", subject_id=e, evidence=[clause],
                                      native_label="sze-numun-bi"))
        self.plan = dict(id=item["id"], entry=e, measure="m1", caption=rel,
                         at=[3, 0], literal="sze-numun-bi", prior="sze", old=old,
                         clause=clause, words="sze-numun-bi 1(asz) gur", type="barley",
                         function="amount", reason="The seed subtotal has a separate designation.")

    def test_select_the_written_counterpart(self):
        prior = deepcopy(self.record["entries"][0]["measurements"])
        commodity_occurrences.repair(self.record, [self.plan], self.raw)
        i = local_index(self.record)
        item = i[self.plan["id"]]
        self.assertEqual(item["native_term_id"], "atf:sze-numun-bi")
        self.assertEqual(i[item["designation"][0]]["spans"][0]["line"], 3)
        self.assertEqual(self.record["entries"][0]["measurements"], prior)
        with self.assertRaises(ValueError):
            commodity_occurrences.repair(self.record, [self.plan], self.raw)

    def test_reject_different_scope(self):
        for change in (dict(at=[3, 1]), dict(literal="sze-bi"), dict(clause=self.plan["old"])):
            with self.assertRaises(ValueError):
                commodity_occurrences.repair(deepcopy(self.record), [dict(self.plan, **change)], self.raw)
        self.record["relations"].append(dict(id="rep", type="repeated_representation", members=["m1", "m2"]))
        with self.assertRaises(ValueError):
            commodity_occurrences.repair(self.record, [self.plan], self.raw)
