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


def allowance(key, population, n=3, per=1):
    r = posting(key, n)
    m = r["measurements"][0]
    den = dict(dimension="count", components={"count": str(per)}, standard_ref=None)
    m.update(function="rate", adopted=dict(numerator=m["adopted"], denominator=den,
                                          population_ref=population))
    return r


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

    def test_reconstruction_cannot_include_the_missing_quantity_in_a_subtotal(self):
        x, y = posting("x", 5), posting("y", 3)
        z = posting("z", 2, "subtract", "x", "y")
        z["measurements"][0]["derivation"]["mode"] = "reconstruct"
        x["membership"] = dict(id="g", state="complete", target_measurement_ref="x",
                               member_measurement_ids=["z", "y"])
        for pair in (("y", "z"), ("ey", "ez")):
            self.assertIsNone(ledger(x, y, z, repeats=[pair])["z"].value)
        y["membership"] = dict(id="h", state="complete", target_measurement_ref="y",
                               member_measurement_ids=["z", "u"])
        self.assertIsNone(ledger(x, y, z, posting("u", 1))["z"].value)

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
        r = allowance("r", "ix", per=2)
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
        for ids in (["x", "y", "z"], ["y", "x", "z"], ["x", "z"]):
            y["action"]["state"] = "stated"
            b = Account(row, b"", "conventional")
            with self.assertRaisesRegex(Incompatible, "q1"):
                b.aggregate(ids)
            self.assertEqual(b.aggregate(ids, reviewed={"q1"}).number, 4)
            y["action"]["state"] = "owed"
            with self.assertRaises(Incompatible):
                Account(row, b"", "conventional").aggregate(ids, reviewed={"q1"})

    def test_nested_use_restrictions_follow_the_posting(self):
        row = ledger(posting("x", 2), posting("y", 3), posting("z", 2, "copy", "x")).row
        row["record"]["qualifications"] = [
            dict(id="q" + k, impact=["permitted_use"], support="well_supported",
                 targets=[dict(record_id=k, field=field)])
            for k, field in (("ty", "/unit"), ("xy", "/rule"), ("rz", "/operation"))]
        b = Account(row, b"", "conventional")
        for key in ("qty", "qxy", "qrz"):
            with self.assertRaisesRegex(Incompatible, key):
                b.aggregate(["y", "z"], reviewed={"qty", "qxy", "qrz"} - {key})

    def test_invalid_repeated_copy_cannot_certify_an_earlier_sum(self):
        entries = [posting("x", 2), posting("y", 3), posting("z", 5, "add", "x", "y"),
                   posting("t", 2, "copy", "y")]
        for order in (entries, reversed(entries)):
            b = ledger(*order, repeats=[("x", "t")])
            self.assertIsNone(b["t"].value)
            self.assertIsNone(b["z"].value)

    def test_only_a_written_membership_can_use_one_witness(self):
        x, y, z, t = (posting(k, n) for k, n in zip("xyzt", (2, 3, 5, 6)))
        x["part_id"] = y["part_id"] = z["part_id"] = "tablet"
        t["part_id"] = "envelope"
        z["kind"] = "total"
        z["membership"] = dict(id="g", state="complete", target_measurement_ref="z",
                               member_measurement_ids=["x", "y"])
        row = ledger(x, y, z, t, posting("s", 5, "sum_members", "g"), repeats=[("x", "t")]).row
        row["record"]["document"]["parts"] = [dict(id=k, kind=k) for k in ("tablet", "envelope")]
        b = Account(row, b"", "conventional")
        self.assertEqual(next(b.checks()).status, "equal")
        self.assertIsNone(b["s"].value)
        for part in (None, "tablet", "unknown"):
            t["part_id"] = part
            self.assertEqual(next(Account(row, b"", "conventional").checks()).status, "unresolved repetition")
        t["part_id"] = "envelope"
        for members in (["t", "y"], ["x", "t", "y"]):
            z["membership"]["member_measurement_ids"] = members
            self.assertEqual(next(Account(row, b"", "conventional").checks()).status, "unresolved repetition")

    def test_products_require_independent_contributions(self):
        x, y = posting("x", 2, unit="count"), posting("y", 3, unit="count")
        a = posting("a", 5, "add", "x", "y", unit="count")
        b = posting("b", 5, "add", "y", "x", unit="count")
        b["measurements"][0]["subject_ref"] = "ia"
        totals = ledger(x, y, a, b, allowance("r", "ia"), allowance("s", "ia", 2),
                        posting("z", 15, "multiply", "r", "a"),
                        posting("w", 15, "multiply", "b", "r"),
                        posting("v", 10, "multiply", "b", "s"))
        with self.assertRaisesRegex(Incompatible, "overlapping"):
            totals.aggregate(["z", "w"])
        self.assertEqual(totals.aggregate(["z", "v"]).number, 25)
        other = ledger(x, y, allowance("r", "ix"), allowance("s", "iy"),
                       posting("z", 6, "multiply", "x", "r"),
                       posting("w", 9, "multiply", "y", "s"), repeats=[("ex", "ey")])
        with self.assertRaisesRegex(Incompatible, "unpaired repeated entries"):
            other.aggregate(["z", "w"])

    def test_shared_premise_with_paired_witnesses_is_still_one_premise(self):
        b = ledger(posting("x", 2, unit="count"), posting("y", 2, unit="count"),
                   allowance("r", "ix"), allowance("s", "ix", 2),
                   posting("z", 6, "multiply", "x", "r"), posting("w", 4, "multiply", "x", "s"),
                   posting("a", 2, "add", "x", "y", unit="count"),
                   repeats=[("ex", "ey"), ("x", "y")])
        self.assertEqual(b.aggregate(["z", "w"]).number, 10)
        for mode in ("native", "strict", "conventional"):
            self.assertEqual(Account(b.row, b"", mode)["a"].value.number, 2)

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
        rate = allowance("r", "ip", per=2)
        m = rate["measurements"][0]
        den = m["adopted"]["denominator"]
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
