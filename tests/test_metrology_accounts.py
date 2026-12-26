"""Small synthetic accounts isolate the effects of individual accounting decisions."""
import unittest
from fractions import Fraction

from metrology import Account, Incompatible


def posting(key, n, operation=None, *inputs, unit="sila3"):
    dim = "count" if unit == "count" else "capacity"
    item = dict(id="i" + key, type_id="sheep" if dim == "count" else "barley",
                native_term_id="atf:udu" if dim == "count" else "atf:sze")
    term = dict(id="t" + key, unit=unit, number=str(n), op="add")
    m = dict(id=key, subject_ref=item["id"], function="amount", evidence=[],
             adopted=dict(dimension=dim, components={unit: str(n)}, standard_ref=None),
             expression=dict(id="x" + key, rule="native_vector", terms=[term]))
    if operation:
        recipe = dict(id="r" + key, mode="calculate", operation=operation)
        if operation == "sum_members":
            recipe["membership_id"] = inputs[0]
        else:
            recipe["input_measurement_ids"] = list(inputs)
        m.update(expression=None, derivation=recipe)
    return dict(id="e" + key, kind="detail", items=[item], measurements=[m],
                action=dict(id="a" + key, type="issue", state="stated"))


def ledger(*entries, repeats=()):
    relations = [dict(id=f"rel{i}", type="repeated_representation", members=list(ids))
                 for i, ids in enumerate(repeats)]
    record = dict(document=dict(evidence=[]), entries=entries, relations=relations)
    row = dict(source_id="test", version_hash="v", default_record_sha256="d",
               original_hash="o", record=record)
    return Account(row, b"", mode="conventional")


class Accounting(unittest.TestCase):
    def test_equal_subtotal_does_not_establish_complete_scope(self):
        target = posting("z", 5)
        for state, ids, status in (
                ("complete", ["x", "y"], "equal"),
                ("partial", ["x", "y"], "partial"),
                ("unresolved", None, "unresolved"),
                ("complete", ["x", "missing"], "unavailable operand"),
                ("complete", ["x", "x"], "invalid operand list"),
                ("complete", [], "invalid operand list")):
            with self.subTest(state=state, ids=ids):
                target["membership"] = dict(id="g", state=state, target_measurement_ref="z",
                                            member_measurement_ids=ids)
                a = ledger(posting("x", 2), posting("y", 3), target,
                           posting("s", 5, "sum_members", "g"))
                self.assertEqual([c.status for c in a.checks()], [status, status])
                self.assertEqual(a["z"].value.number, 5)
                self.assertEqual(a["s"].value is not None, status == "equal")

    def test_stale_result_and_its_dependents_are_withheld(self):
        a = ledger(posting("w", 2, "copy", "z"), posting("z", 2, "subtract", "x", "y"),
                   posting("x", 4), posting("y", 3))
        by_target = {c.target: c for c in a.checks()}
        self.assertEqual(by_target["z"].residual.number, 1)
        self.assertEqual(a["z"].native["components"], {"sila3": "2"})
        self.assertIsNone(a["z"].value)
        self.assertIsNone(a["w"].value)

    def test_cycle_cannot_validate_itself(self):
        a = ledger(posting("x", 1, "copy", "y"), posting("y", 1, "copy", "x"))
        self.assertTrue(all(r.value is None for r in a))
        self.assertTrue(all(c.status != "equal" for c in a.checks()))

    def test_subtraction_needs_independent_membership_only_for_reconstruction(self):
        x, y = posting("x", 5), posting("y", 3)
        z = posting("z", 2, "subtract", "x", "y")
        self.assertEqual(ledger(x, y, z)["z"].value.number, 2)
        z["measurements"][0]["derivation"]["mode"] = "reconstruct"
        self.assertIsNone(ledger(x, y, z)["z"].value)
        x["membership"] = dict(id="g", state="complete", target_measurement_ref="x",
                               member_measurement_ids=["z", "y"])
        self.assertEqual(ledger(x, y, z)["z"].value.number, 2)
        row = ledger(x, y, z).row
        row["record"]["qualifications"] = [dict(id="q1", impact=["permitted_use"],
            support="ambiguous", targets=[dict(record_id="g", field="/member_measurement_ids")])]
        self.assertIsNone(Account(row, b"", "conventional")["z"].value)

    def test_withheld_recipe_has_no_native_arithmetic_escape(self):
        z = posting("z", 4, "copy", "x")
        z["measurements"][0]["adopted"]["components"]["ban2"] = "1"
        row = ledger(posting("x", 3), z).row
        for mode in ("native", "strict", "conventional"):
            r = Account(row, b"", mode)["z"]
            self.assertIsNotNone(r.native)
            self.assertIsNone(r.value)
            with self.assertRaises(Incompatible):
                r.native_vector()

    def test_native_mixed_recipe_and_membership(self):
        x, y = posting("x", 2, unit="gur"), posting("y", 3)
        z = posting("z", 3, "add", "x", "y")
        z["measurements"][0]["adopted"]["components"]["gur"] = "2"
        total = posting("s", 603)
        total["membership"] = dict(id="g", state="complete", target_measurement_ref="s",
                                   member_measurement_ids=["z"])
        row = ledger(x, y, z, total).row
        b = Account(row, b"", "native")
        self.assertEqual(dict(b["z"].native_vector().components), {"gur": 2, "sila3": 3})
        self.assertEqual([c.status for c in b.checks()], ["different vector", "same vector"])
        self.assertEqual([c.status for c in Account(row, b"", "conventional").checks()], ["equal", "equal"])

    def test_copy_does_not_create_new_product(self):
        x, y = posting("x", 6, unit="count"), posting("y", 6, "copy", "x", unit="count")
        y["measurements"][0]["subject_ref"] = "ix"
        r = posting("r", 3)
        m = r["measurements"][0]
        den = dict(dimension="count", components={"count": "2"}, standard_ref=None)
        m.update(function="rate", adopted=dict(numerator=m["adopted"], denominator=den, population_ref="ix"))
        b = ledger(x, y, r, posting("z", 9, "multiply", "x", "r"), posting("w", 9, "multiply", "y", "r"))
        self.assertTrue(all(c.status == "equal" for c in b.checks()))
        with self.assertRaisesRegex(Incompatible, "overlapping"):
            b.aggregate(["w", "z"])

    def test_ratio_does_not_create_an_independent_commodity(self):
        factor = posting("r", 1, unit="ratio")
        factor["measurements"][0]["adopted"]["dimension"] = "ratio"
        b = ledger(factor, posting("x", 2), posting("y", 2, "copy", "x"),
                   posting("z", 2, "multiply", "x", "r"))
        self.assertEqual(b["z"].value.number, 2)
        with self.assertRaisesRegex(Incompatible, "overlapping"):
            b.aggregate(["y", "z"])

    def test_copy_order_cannot_hide_a_qualification_or_action(self):
        x, y, z = (posting(k, 2) for k in "xyz")
        row = ledger(x, y, z, repeats=[("x", "y")]).row
        row["record"]["qualifications"] = [dict(id="q1", impact=["permitted_use"],
            support="well_supported", targets=[dict(record_id="y", field="/adopted")])]
        for ids in (["x", "y", "z"], ["y", "x", "z"]):
            y["action"]["state"] = "stated"
            b = Account(row, b"", "conventional")
            with self.assertRaisesRegex(Incompatible, "q1"):
                b.aggregate(ids)
            self.assertEqual(b.aggregate(ids, reviewed={"q1"}).number, 4)
            y["action"]["state"] = "owed"
            with self.assertRaises(Incompatible):
                Account(row, b"", "conventional").aggregate(ids, reviewed={"q1"})

    def test_native_labels_are_distinct_even_if_both_royal(self):
        row = ledger(posting("x", 2), posting("y", 3)).row
        row["record"]["relations"] = [
            dict(id="r" + mid, type="unclassified", subject_id=mid, native_label="metrological_standard",
                 value={"native_term": label}) for mid, label in (("x", "lugal"), ("y", "gur lugal"))]
        for mode in ("native", "strict"):
            with self.assertRaises(Incompatible):
                Account(row, b"", mode).aggregate(["x", "y"])
        self.assertEqual(Account(row, b"", "conventional").aggregate(["x", "y"]).number, 5)

    def test_derivation_cannot_drop_a_standard(self):
        x = posting("x", 3, unit="gur")
        x["measurements"][0]["adopted"]["native_standard"] = {
            "native_term_id": "atf:gur%20lugal", "evidence": ["ev1"]}
        row = dict(source_id="test", version_hash="v", default_record_sha256="d",
                   original_hash="o", record=dict(document=dict(evidence=[
                       dict(id="ev1", spans=[dict(line=1, token_start=0, token_end=2)])]),
                       entries=[x, posting("z", 3, "copy", "x", unit="gur")]))
        b = Account(row, b"gur lugal", "conventional")
        self.assertEqual(b["x"].value.number, 900)
        self.assertEqual(next(b.checks()).status, "changed recipe standard")
        self.assertIsNone(b["z"].value)

    def test_copied_target_is_not_independent_confirmation(self):
        target = posting("x", 2)
        target["membership"] = dict(id="g", state="complete", target_measurement_ref="x",
                                    member_measurement_ids=["z"])
        a = ledger(target, posting("z", 2, "copy", "x"))
        self.assertEqual(next(a.checks()).status, "dependent membership")

    def test_zero_operand_is_distinct_from_missing(self):
        target = posting("x", 2)
        target["membership"] = dict(id="g", state="complete", target_measurement_ref="x",
                                    member_measurement_ids=["y", "z"])
        zero = posting("z", 0)
        self.assertEqual(next(ledger(target, posting("y", 2), zero).checks()).status, "equal")
        zero["measurements"][0]["adopted"] = None
        check = next(ledger(target, posting("y", 2), zero).checks())
        self.assertEqual(check.status, "unavailable operand")
        self.assertIsNone(check.residual)

    def test_nested_overlaps_in_either_order(self):
        a = ledger(posting("x", 2), posting("y", 3), posting("z", 5, "add", "x", "y"),
                   posting("w", 5, "copy", "z"), posting("v", 2, "copy", "x"))
        self.assertEqual(a.aggregate(["v", "y"]).number, 5)
        for ids in (["x", "w"], ["w", "x"], ["w", "v"], ["x", "x"]):
            with self.assertRaises(Incompatible):
                a.aggregate(ids)

    def test_repeated_measurements_and_unpaired_entries(self):
        rows = [posting(k, 2) for k in "xyz"]
        a = ledger(*rows, repeats=[("x", "y"), ("y", "z")])
        self.assertEqual(a.aggregate(["x", "z"]).number, 2)
        linked = ledger(*rows, repeats=[("ex", "ey"), ("ey", "ez")])
        with self.assertRaises(Incompatible):
            linked.aggregate(["x", "z"])
        for b in (ledger(*rows, repeats=[("ex", "ey")]),
                  ledger(rows[0], posting("y", 3), repeats=[("x", "y")])):
            with self.assertRaises(Incompatible):
                b.aggregate(["x", "y"])

    def test_rate_denominator_and_population(self):
        pop = posting("p", 6, unit="count")
        rate = posting("r", 3)
        m = rate["measurements"][0]
        den = dict(dimension="count", components={"count": "2"}, standard_ref=None)
        m.update(function="rate", adopted=dict(numerator=m["adopted"], denominator=den,
                                               population_ref="ip"))
        product = posting("z", 9, "multiply", "r", "p")
        a = ledger(pop, rate, product)
        self.assertEqual(a["r"].value.number, Fraction(3, 2))
        self.assertEqual(a["z"].value.number, 9)
        repeated = ledger(pop, rate, product, posting("w", 9, "multiply", "p", "r"))
        with self.assertRaises(Incompatible):
            repeated.aggregate(["w", "z"])
        for ref in (None, "iq"):
            m["adopted"]["population_ref"] = ref
            b = ledger(pop, posting("q", 6, unit="count"), rate, product)
            self.assertIsNone(b["z"].value)
        m["adopted"]["population_ref"] = "ip"
        den["components"]["count"] = "0"
        self.assertIsNone(ledger(pop, rate, product)["z"].value)


if __name__ == "__main__":
    unittest.main()
