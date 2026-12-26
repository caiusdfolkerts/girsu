"""Regression cases for local metrology, qualification scope and repeated witnesses."""
import unittest

from girsu import Graph
from metrology import Account, Incompatible, accounts


class StandardScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = Graph()

    def account(self, source, mode="strict"):
        return next(accounts(self.graph, mode, sources=[source]))

    def test_shared_anchor_does_not_spread_to_sibling_commodity(self):
        account = self.account("P100896")
        barley, emmer = account["measure1"], account["measure2"]
        self.assertEqual(barley.entry_id, emmer.entry_id)
        self.assertIn("ev33", barley.evidence[0].anchors)
        self.assertIn("ev33", account["measure3"].evidence[0].anchors)
        self.assertEqual(barley.value.number, 202 * 300 + 4 * 60)
        self.assertFalse(emmer.evidence[0].royal)
        self.assertIsNone(emmer.value)
        self.assertEqual(emmer.native["components"], {"gur": "38", "barig": "2", "ban2": "3"})

    def test_relation_scope_limits_conversion(self):
        row = self.graph.research("P110601")
        original = self.graph._source_original(row["record"])
        first = Account(row, original)["measure2"]
        self.assertIsNone(first.native["standard_ref"])
        self.assertIn("rel1", first.evidence[0].relations)
        self.assertEqual(first.value.number, 880)
        with self.assertRaises(Incompatible):
            first.value.to("atf:gin2")
        # Simulate a narrower future relation on a detached record.
        relation = next(r for r in row["record"]["relations"] if r["id"] == "rel1")
        relation["scope_refs"].remove(first.entry_id)
        narrowed = Account(row, original)
        self.assertIsNone(narrowed["measure2"].value)
        self.assertEqual(narrowed["measure1"].value.number, 420)

    def test_scoped_standard_covers_only_the_gur_ladder(self):
        for source, mid in (("P109969", "measure24"), ("P123187", "measure1")):
            r = self.account(source)[mid]
            self.assertEqual(r.reason, "partial standard scope")
            self.assertGreater(len(r.native_vector().components), 1)
            converted = self.account(source, "conventional")[mid]
            self.assertIsNotNone(converted.value)
            self.assertTrue(any("royal gur ladder" in a for a in converted.assumptions))
        large = self.account("P108484")["measure13"]
        self.assertEqual((large.value.number, large.value.scale.unit), (1, "atf:guru7"))
        with self.assertRaises(Incompatible):
            large.value.to("gur")

    def test_null_scope_warns_without_licensing(self):
        b = self.account("P379072", "conventional")
        self.assertEqual(b["measure1"].value.number, 310)
        bread = b["measure2"]
        self.assertIn("q2", bread.evidence[0].qualifications)
        self.assertEqual(bread.reason, "unresolved standard scope")
        self.assertFalse(bread.evidence[0].royal)

    def test_independent_rate_and_unresolved_instrument(self):
        self.assertEqual(self.account("P114786")["measure3"].value.number, 220922)
        apples = self.account("P204996")
        self.assertEqual(apples["measure1"].value.number, 9060)
        self.assertIsNone(apples["measure3"].value)
        self.assertEqual(self.account("P499279", "conventional")["measure1"].reason, "competing measure")
        self.assertEqual(self.account("P202615", "conventional")["measure1"].reason, "unresolved gur qualifier")
        b = self.account("P107209", "conventional")
        self.assertEqual(b["measure1"].value.number, 3000)
        self.assertEqual(b["measure2"].reason, "competing measure")
        b["measure1"].native["native_standard"]["native_term_id"] = "atf:lugal"
        changed = Account(b.row, self.graph._source_original(b.row["record"]))
        self.assertEqual(changed["measure1"].reason, "unverified native designation")

    def test_native_barig_equivalence_requires_the_convention(self):
        written = self.account("P378776")["measure17"]
        self.assertEqual(written.value.number, 59)
        with self.assertRaises(Incompatible):
            written.value.to("sila3")
        converted = self.account("P378776", "conventional")["measure17"]
        self.assertEqual(converted.value.number, 3540)
        self.assertIn("Powell IV B.1e", converted.rules[0][2].reference)

    def test_well_supported_hold_is_still_a_hold(self):
        account = self.account("P123177", "conventional")
        for n in (8, 9, 10):
            reading = account[f"measure{n}"]
            self.assertIn(f"q{n + 1}", reading.evidence[0].qualifications)
            self.assertIsNotNone(reading.native)
            self.assertIsNone(reading.value)
        self.assertIsNotNone(account["measure5"].value)

    def test_absence_without_a_use_restriction_remains_unmarked(self):
        for source in ("P115133", "P133759"):
            b = self.account(source, "conventional")
            check = next(b.checks())
            self.assertEqual(check.status, "equal")
            self.assertIn("ordinary Ur III capacity", check.assumptions)
            self.assertFalse(any(ev.royal for r in b for ev in r.evidence))
        strict = self.account("P115133")
        with self.assertRaises(Incompatible):
            strict["measure1"].value.to("sila3")
        self.assertIsNone(self.account("P101980", "conventional")["measure5"].value)

    def test_competing_measures_override_ordinary_conversion(self):
        for source, mid, anchor in (("P114628", "measure1", "ev4"),
                                    ("P108424", "measure18", "ev15")):
            with self.subTest(source=source):
                reading = self.account(source, "conventional")[mid]
                self.assertIn(anchor, reading.evidence[0].anchors)
                self.assertTrue(reading.evidence[0].problem)
                self.assertIsNone(reading.value)

    def test_unassigned_subtraction_is_not_repaired(self):
        b = self.account("P110112", "conventional")
        r = b["measure522"]
        self.assertEqual(r.reason, "unresolved subtraction")
        self.assertEqual(r.measurement["expression"]["terms"][0]["op"], "add")
        self.assertEqual(r.native["numerator"]["components"], {"ma-na": "1"})
        self.assertIsNone(r.value)

    def test_unresolved_rate_does_not_withhold_royal_amount(self):
        account = self.account("P115278")
        self.assertEqual(account["measure1"].value.number, 105 * 300)
        self.assertIsNone(account["measure2"].value)

    def test_future_standard_ambiguity_follows_only_dependent_recipes(self):
        row = self.graph.research("P100862")
        record = row["record"]
        original = self.graph._source_original(record)
        before = Account(row, original)
        self.assertEqual(before["measure17"].value.number, 16 * 60)
        # A rate and an independent rate both cite the same standard anchor.
        record["qualifications"].append({
            "id": "test_hold", "support": "ambiguous", "impact": ["permitted_use"],
            "targets": [{"record_id": "measure2",
                         "field": "/adopted/numerator/native_standard/native_term_id"}],
            "reasoning_ref": record["reasoning"][0]["id"],
        })
        after = Account(row, original)
        self.assertIsNone(after["measure2"].value)
        self.assertIsNone(after["measure17"].value)
        self.assertEqual(after["measure18"].value.number, 40)
        self.assertEqual(after["measure2"].native, before["measure2"].native)

    def test_measurement_copies_collapse_but_entry_links_do_not_pair_values(self):
        copies = self.account("P101981", "conventional")
        self.assertEqual(copies.aggregate(["measure1", "measure3"]).number, 80430)
        self.assertIn("measure3", {r.id for r in copies.support(["measure1"])})
        entries = self.account("P102112", "conventional")
        self.assertEqual(entries["measure1"].value.number, entries["measure3"].value.number)
        with self.assertRaises(Incompatible):
            entries.aggregate(["measure1", "measure3"])

    def test_main_and_bala_are_not_additive_by_default(self):
        account = self.account("P102152", "conventional")
        with self.assertRaises(Incompatible):
            account.aggregate(["measure3", "measure4"])


if __name__ == "__main__":
    unittest.main()
