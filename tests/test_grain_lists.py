"""Nonadditive positions in otherwise comparable royal grain lists."""
from copy import deepcopy
from unittest import TestCase

from maintenance import grain_lists
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class GrainListTests(TestCase):
    def setUp(self):
        raw = (b"&P999998 = Example\n"
               b"1. 1(asz) sze gur lugal\n"
               b"2. 1(barig) ninda\n"
               b"3. 1(asz) gur\n"
               b"4. szunigin 4(asz) gur\n")
        b = self.builder = RecordBuilder("P999998", raw)
        self.r = b.record
        refs = []
        for i, unit in enumerate(("gur", "barig", "gur", "gur"), 1):
            ref = b.anchor(i + 1, 0, (4, 2, 2, 3)[i - 1])
            refs.append(ref)
            number = "4" if i == 4 else "1"
            item = dict(id=f"i{i}", type_id="bread" if i == 2 else "barley")
            m = dict(id=f"m{i}", subject_ref=item["id"], function="amount", evidence=[ref],
                     expression=dict(rule="native_vector", terms=[dict(op="add", unit=unit,
                                                                       number=number)]),
                     adopted=dict(dimension="capacity", components={unit: number}, standard_ref=None,
                                  native_standard=dict(native_term_id="atf:gur%20lugal")))
            self.r["entries"].append(dict(id=f"e{i}", kind="total" if i == 4 else "detail",
                                          measurements=[m], items=[item], part_id="tablet"))
        self.step = dict(entry="e4", state="partial", target="m4", members=["m1", "m3"],
                         pending="m2", lines=[2, 3, 4, 5], refs=refs)

    def check_positions(self, **changes):
        return grain_lists._positions(self.r, local_index(self.r), dict(self.step, **changes))

    def test_keep_bread_apart_and_disagreement_intact(self):
        prior = deepcopy(self.r)
        self.assertEqual(self.check_positions(), ["m1", "m2", "m3", "m4"])
        self.assertEqual(self.r, prior)
        for changes in (dict(members=["m1", "m2", "m3"]), dict(members=["m3", "m1"]),
                        dict(pending="m3", members=["m1", "m2"]), dict(state="complete")):
            with self.assertRaises(ValueError):
                self.check_positions(**changes)
        self.assertEqual(self.r, prior)

    def test_no_number_requires_the_existing_hold(self):
        ix = local_index(self.r)
        ix["i2"]["type_id"] = "barley"
        ix["m2"].update(adopted=None, expression=None)
        with self.assertRaises(ValueError):
            self.check_positions()
        self.builder.qualify([dict(record_id="m2", field=f) for f in ("/expression", "/adopted")],
                             "unresolved", ["permitted_use"], "The amount is unwritten.",
                             ix["m2"]["evidence"], null_reason="not_written")
        self.assertEqual(self.check_positions(), ["m1", "m2", "m3", "m4"])
        self.assertIsNone(ix["m2"]["adopted"])

    def test_repeated_or_previously_used_amounts(self):
        for key in ("m1", "e2", "m4"):
            self.r["relations"] = [dict(id="r", type="repeated_representation", members=[key, "other"])]
            with self.assertRaises(ValueError):
                self.check_positions()
        self.r["relations"] = []
        self.r["entries"].append(dict(id="other", membership=dict(member_measurement_ids=["m1"])))
        with self.assertRaises(ValueError):
            self.check_positions()

    def test_changed_standard_or_measurement_function(self):
        m = local_index(self.r)["m3"]
        m["function"] = "rate"
        with self.assertRaises(ValueError):
            self.check_positions()
        m["function"] = "amount"
        del m["adopted"]["native_standard"]
        with self.assertRaises(ValueError):
            self.check_positions()
