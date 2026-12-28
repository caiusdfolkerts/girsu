from copy import deepcopy
from unittest import TestCase

from maintenance import class_rates
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ClassRateTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Example\n1. 1(disz) ma-na siki\n"
                    b"2. 7(disz) dumu 1(disz)\n3. 7(disz) dumu 1(disz)\n")
        b = RecordBuilder("P999999", self.raw)
        self.r = r = b.record
        self.plan = []
        context = b.anchor(2, 0, 3)
        for tag in ("3", "4"):
            n = int(tag)
            head = b.anchor(n, 0, 3)
            pop = dict(id="children" + tag, type_id="personnel", native_term_id="atf:dumu",
                       designation=[b.anchor(n, 1, 2)])
            wool = dict(id="wool" + tag, type_id="unclassified", native_term_id="atf:siki",
                        designation=[b.anchor(2, 2, 3)])
            ms = []
            for item, name, rule, dim, unit, value, i in [
                    (pop, "count", "entity_count", "count", "count", "7", 0),
                    (wool, "norm", "native_vector", "mass", "ma-na", "1", 2)]:
                term = dict(id="term_" + name + tag, op="add", unit=unit,
                            number=value, evidence=[b.anchor(n, i, i + 1)])
                ms.append(dict(id=name + tag, subject_ref=item["id"], function="amount",
                    adopted=dict(components={unit: value}, dimension=dim, standard_ref=None),
                    expression=dict(id="expr_" + name + tag, rule=rule, terms=[term]), evidence=[head]))
            r["entries"].append(dict(id="row" + tag, kind="total", measurements=ms,
                                     items=[pop, wool], evidence=[head]))
            r["relations"].append(dict(id="rel" + tag, subject_id="row" + tag, type="unclassified",
                native_label="7(disz) dumu 1(disz)", scope_refs=["row" + tag], evidence=[head]))
            scope = b.qualify([dict(record_id="rel" + tag, field="/scope_refs")],
                              "well_supported", ["meaning"], "Local class.", [head])
            assessment = b.qualify([dict(record_id=m["id"], field="/adopted") for m in ms],
                                   "well_supported", ["meaning"], "One mina per child.", [head, context])
            self.plan.append(dict(line=n, count="count" + tag, heads="7", rates=["norm" + tag],
                caption="rel" + tag, premises=[scope, assessment], evidence=[context],
                reason="The coefficient repeats the individual wool allowance for one child."))

    def apply(self):
        x = local_index(self.r)
        for step in self.plan:
            step["pin"] = class_rates.binding(self.r["document"], x, step)
        return class_rates.repair(self.r, self.plan, self.raw)

    def test_equal_counts_and_numerators_keep_local_population(self):
        x = local_index(self.r)
        old = deepcopy(self.r)
        self.assertEqual(len(self.apply()), 2)
        for i, tag in enumerate(("3", "4")):
            before = old["entries"][i]["measurements"]
            self.assertEqual(x["count" + tag], before[0])
            self.assertEqual(x["norm" + tag]["adopted"], dict(
                numerator=before[1]["adopted"], population_ref="children" + tag,
                denominator=dict(components={"count": "1"}, dimension="count", standard_ref=None)))
        with self.assertRaises(ValueError):
            self.apply()

    def test_crossed_references_even_if_rebound(self):
        for key in ("count", "rates", "premises"):
            a, b = self.plan
            a[key], b[key] = b[key], a[key]
            before = deepcopy(self.r)
            with self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(before, self.r)
            a[key], b[key] = b[key], a[key]

    def test_preserve_existing_unit_target(self):
        self.r["qualifications"].append(dict(id="q329", reasoning_ref="u", support="well_supported",
            targets=[dict(record_id="term_norm4", field="/unit")]))
        target = dict(record_id="norm4", field="/adopted/components/ma-na")
        self.r["qualifications"].append(dict(id="q_context_unit_q329", support="well_supported",
                                              reasoning_ref="u", targets=[target]))
        self.apply()
        self.assertEqual(target["field"], "/adopted/numerator/components/ma-na")

    def test_no_additive_or_disputed_norm(self):
        self.r["entries"].append(dict(id="sum", membership=dict(member_measurement_ids=["norm4"])))
        with self.assertRaises(ValueError):
            self.apply()
        self.r["entries"].pop()
        self.r["qualifications"][-1]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
