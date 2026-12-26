"""Numerical properties plus published and source-bound checks."""
from fractions import Fraction
from itertools import product
from random import Random
import unittest

from girsu import Graph, digest, resolve_pointer
from metrology import Account, Incompatible, RULES, Scale, Value, accounts, exact, replay


def amount(n, dimension="capacity", unit="sila3"):
    return Value(n, Scale(dimension, unit, "ur-iii"))


class Arithmetic(unittest.TestCase):
    def test_exact_input(self):
        for bad in (0.25, 0.1, True, None, "01", " 3", "+2", "1.5", "3/1", "6/4", "-0", "1e2"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                exact(bad)
        self.assertEqual(exact("-5/6"), Fraction(-5, 6))

    def test_round_trips_and_linearity(self):
        rng = Random(8802)
        for (dim, unit), rule in RULES.items():
            if rule.condition != "ordinary":
                continue
            for _ in range(10):
                a, b = [Fraction(rng.randrange(-10**30, 10**30), rng.randrange(1, 120))
                        for _ in range(2)]
                x, y = amount(a, dim, unit), amount(b, dim, rule.base)
                self.assertEqual(x.to(rule.base).number, a * rule.factor)
                self.assertEqual(x.to(rule.base).to(unit).number, a)
                self.assertEqual(x + y - y, x)
                self.assertEqual((x + y).to(rule.base), x.to(rule.base) + y)
                self.assertEqual(x < y, a * rule.factor < b)
                self.assertEqual(x == y, a * rule.factor == b)

    def test_equivalent_decompositions(self):
        for g, b, t, s in product(range(3), range(5), range(6), range(10)):
            x = amount(g, unit="gur") + amount(b, unit="barig") + amount(t, unit="ban2")
            self.assertEqual(x + amount(s), amount(((g * 5 + b) * 6 + t) * 10 + s))
        self.assertEqual(amount(1, "mass", "gu2"), amount(3600, "mass", "gin2"))
        self.assertEqual(amount(1, "area", "bur3"), amount(1800, "area", "sar"))

    def test_published_examples(self):
        # Brunke 1.1.2.1, mixed numbers plus small capacity fractions.
        self.assertEqual(amount("10/3") + amount(9, unit="atf:gin2"), amount("209/60"))
        # Englund, TRU 374. The increment is separate from the principal.
        self.assertEqual(amount(240 * 5 * 2).to("gur").number, 8)
        # ORACC's CDLI ATF surface example, 6 bur, 2 esze and 4 1/4 iku.
        field = amount(6, "area", "bur3") + amount(2, "area", "esze3")
        self.assertEqual((field + amount("17/4", "area", "iku")).to("iku").number, Fraction(497, 4))

    def test_rational_rates_and_signed_carries(self):
        rng = Random(1347)
        for _ in range(120):
            x, y = [Fraction(rng.randrange(-999, 1000), rng.randrange(1, 150)) for i in range(2)]
            u = amount(x, unit="gur")
            v = amount(y, unit="barig")
            self.assertEqual(u - v, amount(300*x - 60*y))
            rate = Value(x, u.scale, Scale("area", "bur3", "ur-iii"), ("cohort",))
            self.assertEqual(rate.to("sila3").per_unit("iku").number, x * 300 / 18)
            self.assertEqual(rate.per_unit("sar").to("ban2").per_unit("bur3").to("gur"), rate)
            if y:
                self.assertEqual(u.ratio(v), x * 5 / y)

    def test_dimensions_standards_and_periods(self):
        x = amount(2)
        for y in (amount(2, "mass", "gin2"), Value(2, Scale("capacity", "sila3", "other"))):
            for op in (lambda: x + y, lambda: x - y, lambda: x < y, lambda: x.ratio(y)):
                with self.assertRaises(Incompatible):
                    op()
        with self.assertRaises(ZeroDivisionError):
            x.ratio(amount(0))
        with self.assertRaises(Incompatible):
            amount(1, "time", "month").to("u4")
        with self.assertRaises(Incompatible):
            x.to("atf:id-gur2")
        rate = Value(25, x.scale, Scale("area", "iku", "ur-iii"), ("a",))
        self.assertEqual(rate.per_unit("bur3").number, 450)
        self.assertEqual(rate.per_unit("bur3"), rate)
        with self.assertRaises(Incompatible):
            rate - Value(25, x.scale, rate.per, ("b",))

    def test_written_terms(self):
        expr = dict(rule="native_vector", terms=[
            dict(unit="gur", number="2", op="add"),
            dict(unit="sila3", number=None, deleted=True),
            dict(unit="gur", number="1/2", op="subtract")])
        self.assertEqual(replay(expr), {"gur": Fraction(3, 2)})
        del expr["terms"][1]["deleted"]
        with self.assertRaises(ValueError):
            replay(expr)


class Corpus(unittest.TestCase):
    graph = Graph()

    def book(self, source, mode="conventional", **kwargs):
        return next(accounts(self.graph, mode, sources=source, **kwargs))

    def test_barley_and_provenance(self):
        row = self.graph.research("P100163")
        b = Account(row, self.graph._source_original(row["record"]))
        self.assertEqual([r.value.number for r in b], [689, 262, 282, 50])
        total = b.aggregate(b.readings, reviewed={"q4", "q6"})
        self.assertEqual(total.number, 1283)
        self.assertEqual(total.scale, Scale("capacity", "sila3", "royal:atf:lugal"))
        self.assertEqual(row["default_record_sha256"], digest(row["record"]))
        for r in b:
            self.assertEqual(resolve_pointer(row["record"], r.pointer), r.measurement)
            self.assertEqual(r.witness, row["record"]["document"]["source_version"]["sha256"])
        x, y, *_ = self.book("P100163", "native")
        self.assertIsNone(x.value)
        self.assertEqual(dict((x.native_vector() - y.native_vector()).components),
                         {"gur": 2, "barig": -3, "ban2": 1, "sila3": -3})

    def test_hss_4_24(self):
        self.assertEqual(self.book("P110297", "strict")["measure13"].reason, "partial standard scope")
        # A coded phrase and an open, literal designation stay distinct
        # until the comparison convention is explicitly selected.
        b = self.book("P102067", "strict")
        with self.assertRaises(Incompatible):
            b["measure1"].value - b["measure3"].value
        with self.assertRaises(Incompatible):
            b["measure3"].value.to("atf:guru7")
        b = self.book("P110297")
        self.assertEqual(b["measure3"].value - b["measure12"].value, b["measure13"].value)
        self.assertEqual(b["measure13"].value, amount(Fraction(19771, 6)))
        self.assertEqual([c.status for c in b.checks()], ["equal", "unresolved"])

    def test_bm_19027_ouyang_tables_1_2_and_4(self):
        b = self.book("P108470")
        # Compare written recaps directly. No exchange rate or missing gin
        # is needed to check the published arithmetic.
        self.assertEqual(b["measure9"].value.number, 535595)
        balance = b["measure9"].value - b["measure10"].value
        self.assertEqual(balance.number, 153*300 + 4*60 + 2*10 + 9 + Fraction(10, 60))
        self.assertIsNone(b["measure11"].native)
        self.assertIsNone(b["measure21"].native)
        millers = next(c for c in b.checks() if c.target == "measure20")
        self.assertEqual(millers.residual.to("atf:gin2").number, -5)
        self.assertEqual(b["measure76"].native["components"]["gur"], "293")

    def test_multiple_dimensions(self):
        for sid, mid, n, unit in [
                ("P129998", 1, 7365, "ma-na"), ("P132750", 4, 16, "atf:kusz3"),
                ("P102273", 1, Fraction(60201, 2), "iku"), ("P107220", 8, Fraction(3, 4), "sar"),
                ("P132412", 117, Fraction(21625, 18), "worker-day"),
                ("P102004", 3, 318293000, "sila3"), ("P135575", 7, 25, "sila3")]:
            with self.subTest(sid=sid):
                self.assertEqual(self.book(sid)[f"measure{mid}"].value.to(unit).number, n)

    def test_qualifier_is_not_a_new_radix(self):
        for sid in ("P101954", "P202615"):
            self.assertIsNone(self.book(sid)["measure1"].value)
        b = self.book("P102537")
        self.assertIsNone(b["measure35"].value)
        self.assertEqual(b["measure1"].value.times(Fraction(2, 60)), b["measure2"].value)
        b = self.book("P205735", "strict")
        self.assertEqual(b["measure1"].value.number, 500)
        self.assertIsNone(b["measure2"].value)

    def test_elective_ladle_does_not_change_counts(self):
        self.assertIsNone(self.book("P107023")["measure3"].value)
        self.assertEqual(self.book("P107023", messenger_oil=True)["measure3"].value,
                         amount(Fraction(1, 15)))
        self.assertIsNone(self.book("P136050", messenger_oil=True)["measure1"].value)
        count = self.book("P141935", messenger_oil=True)["measure30"]
        self.assertEqual(count.native["components"], {"atf:id-gur2": "87"})
        self.assertEqual(count.value.number, 87)
        self.assertEqual(count.value.scale.dimension, "count")
        with self.assertRaises(Incompatible):
            count.value.to("sila3")

    def test_exact_allocation_classes_do_not_imply_identical_populations(self):
        b = self.book("P100862", "strict")
        with self.assertRaises(Incompatible):
            b["measure2"].value.ratio(b["measure6"].value)
        self.assertEqual(b.class_rate("measure2").ratio(b.class_rate("measure6")), Fraction(3, 2))
        self.assertIn("one stated period date2", b["measure17"].assumptions)

    def test_selected_branch_and_surviving_discrepancy(self):
        b = self.book("P102673")
        results = {c.target: c for c in b.checks() if c.pointer.endswith("membership")}
        self.assertEqual(results["measure6"].expected.number, 177)
        self.assertIn("selected default q14", results["measure6"].assumptions)
        self.assertEqual(b["measure5"].value.number, 217)
        self.assertEqual(results["measure5"].residual.number, -20)
        self.assertEqual(self.book("P108856", "native")["measure17"].value.number, 3)

    def test_ledger_boundaries(self):
        with self.assertRaises(ValueError):
            self.book("P100163", "conventonal")
        with self.assertRaises(ValueError):
            self.book("P100163", "strict", messenger_oil=True)
        b = self.book("P101940", "strict")
        self.assertEqual(b["measure1"].value.to("sila3").number, 32400)
        self.assertIsNone(b["measure3"].value)
        with self.assertRaises(Incompatible):
            b["measure4"].value.to("sila3")

    def test_scoped_abbreviations_and_workdays(self):
        examples = [("P107220", 11, 1592), ("P110668", 35, Fraction(1583, 30)),
                    ("P110207", 1, 16), ("P142063", 15, Fraction(514, 15)),
                    ("P432384", 1, 738)]
        for source, mid, expected in examples:
            with self.subTest(source=source):
                self.assertEqual(self.book(source)[f"measure{mid}"].value.number, expected)
        self.assertIsNone(self.book("P102514")["measure4"].value)
        worker = self.book("P123189")["measure17"].value
        self.assertEqual(worker.number, 64)
        with self.assertRaises(Incompatible):
            worker.to("u4")
        axes = self.book("P206139")
        self.assertEqual(axes["measure2"].value.ratio(axes["measure3"].value), Fraction(5, 16))
        with self.assertRaises(Incompatible):
            axes["measure2"].value.to("atf:kusz3")

    def test_work_sar_is_separate_from_days_and_volume(self):
        canal = self.book("P102542")
        rate = canal["measure5"].value.per_unit("atf:ninda")
        self.assertEqual(rate.number, Fraction(15, 60))
        self.assertEqual(rate.number * 430, canal["measure6"].value.number)
        self.assertEqual(canal["measure82"].value.number, 574 + Fraction(10, 60))
        self.assertEqual(next(c for c in canal.checks() if c.target == "measure82").status, "equal")
        self.assertIn("ev16", canal["measure5"].evidence[0].anchors)
        survey = self.book("P102516")
        for mid in ("measure33", "measure43"):
            self.assertIsNone(survey[mid].value)
            self.assertEqual(survey[mid].reason, "unresolved work gin2 basis")
            self.assertEqual(survey[mid].native["components"], {"atf:gin2": "10"})
        self.assertEqual(survey["measure7"].value.number, Fraction(97, 3) + Fraction(59, 360))
        self.assertEqual(next(c for c in survey.checks() if c.target == "measure117").residual.number,
                         Fraction(1, 3))
        for other in (amount(1, "relative_work", "worker-day"), amount(1, "volume", "sar"),
                      amount(1, "area", "sar"), survey["measure7"].value):
            with self.assertRaises(Incompatible):
                canal["measure6"].value + other
        # A detached correction removes the sar counterpart for this gin.
        original = self.graph._source_original(canal.row["record"])
        canal["measure6"].measurement["adopted"] = None
        b = Account(canal.row, original, "conventional")
        self.assertFalse(b["measure5"].evidence[0].work_sar)
        self.assertIsNone(b["measure5"].value)
        self.assertIsNotNone(b["measure11"].value)

    def test_fractions_are_applied_once(self):
        silver = self.book("P102654")
        self.assertEqual(silver["measure9"].value.number, Fraction(271, 6))
        self.assertEqual(silver["measure14"].value.number, Fraction(499, 30))
        self.assertIsNone(self.book("P110961")["measure2"].value)
        self.assertEqual(self.book("P499296")["measure2"].value.number, Fraction(118, 3))
        ratios = self.book("P204523")
        for mid, n in [(46, 15), (49, 5), (51, 15)]:
            self.assertEqual(ratios[f"measure{mid}"].value.number, Fraction(1, n))
        self.assertEqual(self.book("P500292")["measure5"].value.number, Fraction(301, 30))

    def test_local_counts_and_work_coefficients(self):
        packages = self.book("P204092")
        self.assertEqual(next(packages.checks()).expected.number, 82)
        self.assertIn("atf:%5Bgurdub", packages["measure1"].native["components"])
        self.assertEqual(next(self.book("P112255").checks()).residual.number, 198)
        bale = self.book("P108821")["measure1"].value
        self.assertEqual((bale.number, bale.scale.unit), (Fraction(1909, 3), "atf:gu2"))
        with self.assertRaises(Incompatible):
            bale.to("gu2")
        half = self.book("P132664")["measure3"].value
        self.assertEqual((half.number, half.scale.unit), (Fraction(1, 2), "atf:a2"))
        with self.assertRaises(Incompatible):
            half.to("worker-day")
        b = self.book("P131513")
        third = b["measure36"].value
        self.assertEqual(third.number, Fraction(1, 3))
        self.assertEqual(third, b["measure34"].value - b["measure35"].value)
        with self.assertRaises(Incompatible):
            third + half

    def test_sowing_norm_and_native_survey_axes(self):
        b = self.book("P135588")
        work, rate = b["measure61"].value, b["measure62"].value
        self.assertEqual(work.scale, rate.per)
        self.assertEqual(work.number * rate.number, b["measure63"].value.number)
        self.assertEqual(b["measure63"].value.number, 735)
        self.assertIsNone(b["measure295"].value)
        with self.assertRaises(Incompatible):
            work.to("worker-day")
        survey = self.book("P102527")
        self.assertEqual(survey["measure115"].value.scale.dimension, "area")
        self.assertIsNone(survey["measure139"].value)
        with self.assertRaises(Incompatible):
            survey["measure115"].value.to("iku")
        roster = self.book("P114487")
        with self.assertRaises(Incompatible):
            roster["measure1"].value + roster["measure2"].value

    def test_adopted_day_formula_does_not_convert_calendar_periods(self):
        b = self.book("P205657")
        self.assertEqual(b["measure8"].value.number, Fraction(195991, 10))
        self.assertIsNone(b["measure1"].value)
        self.assertEqual(dict(b["measure1"].native_vector().components), {"month": 24, "u4": 23})
        work = self.book("P111567")
        self.assertEqual(work["measure3"].value.number, 62580)
        self.assertIsNone(work["measure1"].value)

    def test_local_units_and_linked_time(self):
        b = self.book("P205142")
        recap = next(c for c in b.checks() if c.target == "measure34")
        self.assertEqual((recap.expected.number, recap.status), (64, "equal"))
        with self.assertRaises(Incompatible):
            recap.expected.to("count")
        b = self.book("P203111")
        self.assertEqual(b["measure4"].value, amount(1650))
        with self.assertRaises(Incompatible):
            b["measure1"].value.to("worker-day")
        b = self.book("P202241")
        self.assertEqual(b["measure59"].value, amount(74690))
        b = self.book("P108953")
        self.assertEqual(b["measure7"].value, amount(510))
        c = next(c for c in b.checks() if c.target == "measure7")
        self.assertEqual(c.assumptions, b["measure7"].assumptions)
        self.assertIn("duration date1 from measure2", c.assumptions)
        row = b.row
        b.context.dates["date1"]["measurement_ref"] = "measure5"
        changed = Account(row, self.graph._source_original(row["record"]), "conventional")
        self.assertIsNone(changed["measure7"].value)

    def test_reconstruction_keeps_unreadable_term(self):
        b = self.book("P133011")
        r = b["measure1"]
        self.assertEqual(r.value.number, 1380)
        self.assertIsNone(r.measurement["expression"]["terms"][0]["number"])
        self.assertIn("q2", r.evidence[0].qualifications)
        self.assertIn("reconstructed amount, written coefficient unknown", r.assumptions)
        self.assertIn("dependent membership", {c.status for c in b.checks()})
        group = b.memberships["membership4"][1]
        original = self.graph._source_original(b.row["record"])
        group["state"] = "partial"
        changed = Account(b.row, original, "conventional")
        self.assertIsNone(changed["measure1"].value)
        self.assertEqual(changed["measure22"].value, b["measure22"].value)
        self.assertEqual(changed["measure2"].value.number, 480)
        group["state"] = "complete"
        group["member_measurement_ids"].remove("measure11")
        self.assertIsNone(Account(b.row, original, "conventional")["measure1"].value)

    def test_reconstruction_cannot_contradict_written_terms(self):
        b = self.book("P141890")
        self.assertEqual(b["measure2"].value.number, 9960)
        terms = b["measure2"].measurement["expression"]["terms"]
        original = self.graph._source_original(b.row["record"])
        for i, n in [(0, "3"), (1, "47")]:
            old = terms[i]["number"]
            terms[i]["number"] = n
            for mode in ("native", "strict", "conventional"):
                r = Account(b.row, original, mode)["measure2"]
                self.assertEqual(r.reason, "expression mismatch")
                with self.assertRaises(Incompatible):
                    r.native_vector()
            terms[i]["number"] = old
        self.assertIsNone(terms[2]["number"])
        self.assertEqual(self.book("P132759")["measure7"].value.number, 3)

    def test_royal_caption_is_not_a_literal_standard(self):
        self.assertIsNone(self.book("P114361", "strict")["measure2"].value)
        r = self.book("P114361")["measure2"]
        self.assertFalse(r.evidence[0].royal)
        self.assertIn("contextual royal code, literal gur lugal unverified", r.assumptions)
        self.assertEqual(r.value.number, 50)
        # A deleted gur before the intact phrase is not its support.
        self.assertEqual(self.book("P116432", "strict")["measure1"].value.number, 420)
        self.assertIsNone(self.book("P116508")["measure3"].value)

    def test_dated_wages_and_valuation_are_distinct(self):
        wages = self.book("P114551")
        self.assertEqual(wages["measure3"].value.number, 1)
        self.assertEqual(wages["measure6"].value.number, Fraction(2, 3))
        jars = self.book("P203032")
        self.assertEqual(jars["measure30"].reason, "commodity or price basis")
        self.assertIsNone(jars["measure43"].value)
        self.assertEqual(jars["measure43"].native["components"], {"gin2": "42"})
        for source, mid in (("P131532", "measure2"), ("P129896", "measure4"),
                            ("P130377", "measure118"), ("P113326", "measure16")):
            self.assertEqual(self.book(source)[mid].reason, "commodity or price basis")

    def test_measured_denominators_without_exchange(self):
        salt = self.book("P101918", "strict")["measure7"].value
        self.assertEqual(salt.per_unit("barig").number, 6)
        self.assertEqual(self.book("P128559")["measure2"].value.per_unit("gur").number, 90)
        self.assertEqual(self.book("P463986")["measure35"].value.per_unit("gu2").number, 120)
        for sid, denom in (("P206629", 3), ("P127271", 3), ("P204095", 6), ("P321086", 3),
                           ("P203954", 5), ("P129801", 10)):
            self.assertEqual(self.book(sid)["measure2"].value.number, Fraction(1, denom))
        # A named increment can use either 60 + 40 sila or 1 barig + 4 ban.
        # A bare per-gur clause does not establish an interest rate.
        self.assertEqual(self.book("P127271", "strict")["measure2"].value.number, 100)
        self.assertIsNone(self.book("P114608")["measure2"].value)
        self.assertIsNone(self.book("P340539")["measure23"].value)
        for sid, mid in (("P108561", "measure10"), ("P203032", "measure35"), ("P203430", "measure38")):
            self.assertEqual(self.book(sid)[mid].reason, "commodity or price basis")

    def test_work_rates_keep_their_own_basis(self):
        r = self.book("P317042")["measure65"].value
        self.assertEqual(r.number, Fraction(1, 2))
        with self.assertRaises(Incompatible):
            r.to("worker-day")
        q = self.book("P114768")["measure12"].value
        self.assertEqual(q.to("sar").number, 20)
        with self.assertRaises(Incompatible):
            q.per_unit("worker-day")
        self.assertEqual(self.book("P111573")["measure2"].value.number, 10)
        self.assertEqual(self.book("P113425")["measure7"].value.number, 3890)

    def test_population_and_period_are_references_not_coefficients(self):
        for source, mid, n in [("P102090", 1, 30), ("P141846", 2, 240),
                               ("P132753", 7, 10), ("P111125", 1, 2)]:
            with self.subTest(source=source):
                self.assertEqual(self.book(source)[f"measure{mid}"].value.number, n)
        r = self.book("P111308")["measure2"]
        self.assertEqual(r.value.number, Fraction(3, 2))
        self.assertIn("time basis explicitly unwritten", r.assumptions)
        for source, mid in [("P115654", 11), ("P203825", 2), ("P340530", 80)]:
            r = self.book(source)[f"measure{mid}"]
            self.assertIsNotNone(r.native)
            self.assertIsNone(r.value)

    def test_nypl_346_keeps_tablet_and_envelope_totals_separate(self):
        b = self.book("P122884")
        self.assertEqual({c.target: c.residual.number for c in b.checks()},
                         {"measure6": -5, "measure12": 0})
        for ids in (["measure6"], ["measure12"], ["measure6", "measure12"]):
            with self.assertRaisesRegex(Incompatible, "unresolved repetition"):
                b.aggregate(ids)

    def test_conflicting_detail_does_not_replace_either_written_recap(self):
        for mode in ("strict", "conventional"):
            b = self.book("P113368", mode)
            tablet, _, envelope = b.checks()
            self.assertEqual((tablet.residual.number, envelope.residual.number), (0, -300))
            self.assertIn("written membership on part1 only", tablet.assumptions)
            self.assertIn("written membership on part2 only", envelope.assumptions)
            with self.assertRaisesRegex(Incompatible, "unresolved repetition"):
                b.aggregate(["measure12", "measure27"])
        native = next(self.book("P113368", "native").checks())
        self.assertEqual(dict(native.residual.components), {"gur": 1, "barig": -5})

    def test_paired_wool_totals_leave_both_spellings_intact(self):
        b = self.book("P133118")
        for check in b.checks():
            self.assertEqual(check.expected.number, 77910)
            self.assertEqual(check.status, "equal")
        self.assertEqual(b["measure3"].item["native_term_id"], "atf:%5Bsiki%5D")
        self.assertEqual(b["measure10"].item["native_term_id"], "atf:siki")
        with self.assertRaises(Incompatible):
            b.aggregate(["measure3", "measure10"])
        self.assertTrue(all(c.reason for c in self.book("P133118", "strict").checks()))

    def test_written_discrepancies(self):
        def residuals(source):
            return {c.pointer: c.residual.number for c in self.book(source).checks()
                    if c.residual is not None}
        counts = residuals("P100904")
        self.assertEqual([counts[f"/entries/{i}/membership"] for i in (23, 24, 30)], [59, -60, 0])
        self.assertEqual(residuals("P116098")["/entries/8/membership"], -300)

    def test_native_disagreement_is_not_a_scalar_discrepancy(self):
        native = self.book("P100856", "native")
        c = next(native.checks())
        self.assertEqual(c.status, "different vector")
        self.assertEqual(dict(c.residual.components), {"ban2": -5, "barig": 1, "sila3": -10})
        converted = next(self.book("P100856").checks())
        self.assertEqual(converted.status, "equal")
        self.assertEqual(converted.operands, c.operands)
        b = self.book("P100163", "native")
        total = b.aggregate(b.readings, reviewed={"q4", "q6"})
        self.assertEqual(total, sum((r.native_vector() for r in list(b)[1:]), b["measure1"].native_vector()))
