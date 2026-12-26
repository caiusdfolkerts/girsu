"""Calendar labels, period boundaries, repeated months and source binding."""

import csv
from pathlib import Path
import unittest

from chronology.months import match_month, match_source_month


REFS = Path(__file__).resolve().parents[1] / "chronology" / "refs"


def rows(filename):
    with (REFS / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def readings(matches):
    return {(m.calendar, m.number, m.intercalary) for m in matches}


class MonthNames(unittest.TestCase):
    def test_girsu_sequence(self):
        names = ("GAN2-masz gu4-ra2-bi2-mu2-mu2 ezem-{d}li9-si4 szu-numun "
                 "munu4-gu7 ezem-{d}dumu-zi ezem-{d}szul-gi ezem-{d}ba-ba6 "
                 "mu-szu-du7 amar-a-a-si sze-sag11-ku5 sze-il2-la").split()
        for number, name in enumerate(names, 1):
            with self.subTest(name=name):
                match, = match_month(name, ("AS", 2))
                self.assertEqual(match[:4], ("Girsu", name, number, False))
                self.assertEqual(match.quality, "established")
                self.assertTrue(match.source)

    def test_variants(self):
        for name, number in (("iti GAN₂ maš-ta", 1), ("gu4-ra2 bi2-mu2", 2),
                             ("gu4-ra2-izi-mu2", 2), ("mu-šu-du₈", 9),
                             ("amar-a-se-ge4", 10), ("še gur₁₀ ku₅", 11),
                             ("ezen še-il₂-la-še₃", 12)):
            with self.subTest(name=name):
                match, = match_month(name)
                self.assertEqual((match.number, match.quality), (number, "established"))

    def test_editorial_marks(self):
        for name in ("[sze]-sag11-ku5", "sze-sag11-<ku5>", "sze-sag11-ku5#",
                     "iti? sze-sag11-ku5", "sze-sag11-ku5!"):
            match, = match_month(name)
            self.assertEqual((match.number, match.quality), (11, "possible"))

    def test_lexical_variants(self):
        for raw, number in (("gu4 bi2-mu2-mu2", 2), ("gu4-izi-DU-DU", 2),
                            ("munu4-gu4", 5), ("munu4-ku5-ka", 5),
                            ("ezem-{d}szul-gi-ra", 7), ("amar-a-a-si-ig", 10),
                            ("amar-a-a-zi", 10)):
            with self.subTest(raw=raw):
                hit, = match_month(raw)
                self.assertEqual((hit.number, hit.quality), (number, "established"))
                self.assertIn("OR22.P", hit.source)
        self.assertEqual(match_month("gu4#-bi2-mu2-mu2")[0].quality, "possible")

    def test_nonlocal_lexical_candidates(self):
        brick = match_month("sig4-ba-gar-ra", ("AS", 7))
        self.assertEqual(readings(brick), {("Umma", 2, False), ("Nippur", 3, False)})
        early = match_month("masz-gu7-gu7", ("SH", 44))
        late = match_month("masz-gu7-gu7", ("IS", 3))
        self.assertEqual(readings(early), {("Ur", 2, False), ("Drehem", 1, False)})
        self.assertEqual(readings(late), {("Ur", 2, False), ("Drehem", 2, False)})
        self.assertTrue(all(m.quality == "possible" for m in brick + early + late))

    def test_no_guess_from_singleton_or_unparsed_signs(self):
        for raw in ("e-la2-a", "izi-la2-a", "izi la2", "gu4", "gu4-ra2-bi2-NE",
                    "ezem-{d}szu-en3?", "ezem-{d}su4-an-na", "sze-mu-ku5",
                    "szu-numun masz", "sze-il2-la-kam!", "sze-il2-la-[...]"):
            with self.subTest(raw=raw):
                self.assertEqual(match_month(raw, calendar=None), ())

    def test_no_substring_or_arithmetic(self):
        for raw in ("", "[...]", "sze-[...]", "iti 1(u) 3(disz)", "ezem-{d}x",
                    "GAN2-masz gu4-ra2-bi2-mu2-mu2", "diri [...]",
                    "sze-sag11-ku5 u3 iti diri", "iti a2-ki-ti szu-numun",
                    "mu {d}szul-gi", "diri 1(disz)-am3", "iti 2(disz)-kam"):
            with self.subTest(raw=raw):
                self.assertEqual(match_month(raw), ())

    def test_harvest_across_calendars(self):
        all_hits = match_month("sze-sag11-ku5", ("AS", 5), calendar=None)
        self.assertTrue(all(m.quality == "possible" for m in all_hits))
        self.assertEqual({(m.calendar, m.number) for m in all_hits},
                         {("Girsu", 11), ("Drehem", 12), ("Nippur", 12),
                          ("Ur", 1), ("Umma", 1), ("Irisagrig", 12)})
        self.assertIn(("Umma", 9, False),
                      readings(match_month("ezem-{d}li9-si4", calendar=None)))

    def test_intercalation_keeps_base(self):
        for text, number, intercalary in (("sze-sag11-ku5", 11, False),
                                          ("iti diri sze-sag11-ku5-sze3", 11, True),
                                          ("diri sze-il2-la", 12, True),
                                          ("sze-sag11-ku5 min", 11, None),
                                          ("iti diri", None, True),
                                          ("diri-a-ka", None, True)):
            with self.subTest(text=text):
                match, = match_month(text)
                self.assertEqual((match.number, match.intercalary), (number, intercalary))
        self.assertEqual(match_month("sze-sag11-ku5 min")[0].quality, "possible")

    def test_drehem_reform(self):
        harvest = "sze-sag11-ku5"
        for year, number in ((2, 12), (4, 1)):
            hit, = match_month(harvest, ("SS", year), calendar="Drehem")
            self.assertEqual(hit.number, number)
        transitional = match_month(harvest, ("SS", 3), calendar=None)
        self.assertFalse(any(m.calendar == "Drehem" for m in transitional))
        fallback = match_month(harvest, ("SS", 3), calendar="Drehem")
        self.assertTrue(all(m.quality == "possible" and "other-calendar" in m.rule
                            for m in fallback))
        for year, number in ((3, 11), (5, 12)):
            hit, = match_month("diri ezem-me-ki-gal2", ("SS", year), calendar="Drehem")
            self.assertEqual((hit.number, hit.intercalary), (number, True))
        both = match_month("ezem-mah", calendar="Drehem")
        self.assertEqual({m.number for m in both}, {9, 10})
        self.assertTrue(all(m.quality == "possible" for m in both))

    def test_drehem_atypical_insertion_is_only_possible(self):
        for year in (3, 4):
            hit, = match_month("diri sze-sag11-ku5", ("AS", year), calendar="Drehem")
            self.assertEqual(hit.quality, "possible")
            self.assertIn("exceptional-insertion", hit.rule)
            local, = match_month("diri sze-sag11-ku5", ("AS", year), calendar="Girsu")
            self.assertEqual((local.number, local.quality), (11, "established"))
        ninth, = match_month("ezem-mah min-kam", ("AS", 4), calendar="Drehem")
        self.assertEqual((ninth.number, ninth.intercalary, ninth.quality),
                         (9, True, "established"))

    def test_boundaries_and_period_conflicts(self):
        self.assertEqual(match_month("UR", ("SH", 11))[0].number, 7)
        self.assertTrue(all(m.quality == "possible" for m in match_month("UR", ("SH", 12))))
        self.assertFalse(any(m.calendar == "Umma" for m in
                             match_month("UR", ("SH", 30), calendar=None)))
        self.assertEqual(match_month("UR", ("SH", 29), calendar="Umma")[0].number, 10)
        for year, valid in ((("AS", 6), True), (("AS", 7), False),
                            (("SS", 2), False), (("SS", 3), True)):
            self.assertEqual(bool(match_month("min-esz3", year, calendar="Umma")), valid)

    def test_royal_festivals(self):
        shulgi = "ezem-{d}szul-gi"
        self.assertEqual(match_month(shulgi, ("SH", 20))[0].quality, "possible")
        self.assertEqual(match_month(shulgi, ("SH", 25))[0].quality, "established")
        self.assertEqual(match_month(shulgi)[0].quality, "established")
        self.assertFalse(match_month(shulgi, ("SH", 9), calendar=None))
        for place in ("Ur", "Irisagrig"):
            self.assertFalse(match_month(shulgi, ("UN", 1), calendar=place))
        shu_suen = "ezem-{d}szu-{d}suen"
        self.assertFalse(match_month(shu_suen, ("AS", 5), calendar="Ur"))
        self.assertEqual(match_month(shu_suen, ("SS", 3), calendar="Ur")[0].number, 9)
        self.assertEqual(match_month("szu-esz-sza", ("IS", 6), calendar="Ur")[0].number, 9)

    def test_all_reference_rows_reachable(self):
        for row in rows("months.tsv"):
            slot = row["slot"]
            number = slot.rstrip("dm")
            target = (row["calendar"], None if number == "?" else int(number),
                      None if slot.endswith("m") else slot.endswith("d"))
            for key in row["forms"].split("|"):
                with self.subTest(form=key, calendar=row["calendar"]):
                    self.assertIn(target, readings(match_month(key, calendar=None)))


class SourceContext(unittest.TestCase):
    contexts = {r["source_id"]: r for r in rows("month_context.tsv")}

    def lookup(self, sid, raw, year=None):
        return match_source_month(sid, raw, year, version_hash=self.contexts[sid]["version_hash"])

    def test_pinned_cross_readings(self):
        keys = set()
        for r in rows("month_segments.tsv"):
            sid, raw, version = r["source_id"], r["reviewed_form"], r["version_hash"]
            with self.subTest(sid=sid, raw=raw):
                self.assertNotIn((sid, raw), keys)
                keys.add((sid, raw))
                self.assertNotIn(sid, self.contexts)
                self.assertRegex(version, r"^[0-9a-f]{64}$")
                self.assertTrue(r["source"].startswith("OR22." + sid + "."))
                self.assertEqual(match_month(raw), ())
                for stale in (None, "0" * 64):
                    self.assertEqual(match_source_month(sid, raw, version_hash=stale), ())
                self.assertEqual(match_source_month(sid, raw + " ", version_hash=version), ())
                hit, = match_source_month(sid, raw, version_hash=version)
                self.assertEqual(hit.quality, "possible")
                self.assertIn(r["source"], hit.source)
                self.assertTrue(hit.rule.endswith("." + r["basis"]))
                self.assertEqual(hit.intercalary, "diri" in raw)
                if raw == "munu3-gu7":
                    self.assertEqual(hit.number, 5)
                if "ba-zal" in raw:
                    self.assertEqual(hit.number, 2 if sid == "P108999" else 4)
        self.assertEqual({sid for sid, raw in keys if raw == "munu3-gu7"},
                         {"P248978", "P330681", "P330686"})

    def test_reviewed_nonlocal_contexts(self):
        for sid, raw, year, expected in (
            ("P142555", "NE-NE-gar", ("SS", 9), ("Nippur", 5, False)),
            ("P210020", "kin-{d}inanna", ("SH", 43), ("Nippur", 6, False)),
            ("P128458", "diri sze-sag11-ku5", ("SH", 44), ("Drehem", 12, True)),
        ):
            self.assertEqual(readings(self.lookup(sid, raw, year)), {expected})
        for raw, number in (("ki-siki-{d}nin-a-[zu-sze3]", 4),
                            ("ezem-{d}nin-a-[zu-sze3]", 5)):
            hit, = self.lookup("P203222", raw, ("SH", 45))
            self.assertEqual((hit.calendar, hit.number, hit.quality), ("Drehem", number, "possible"))

    def test_context_requires_hash_and_exact_form(self):
        for version in (None, "0" * 64):
            hits = match_source_month("P128458", "sze-sag11-ku5", ("SH", 44),
                                      version_hash=version)
            self.assertIn(("Girsu", 11, False), readings(hits))
            self.assertTrue(all(m.quality == "possible" and "CAT22." not in m.source
                                for m in hits))
        mismatch = self.lookup("P205196", "GAN2-masz")
        self.assertEqual(mismatch[0].quality, "possible")
        self.assertIs(mismatch[0].intercalary, False)

    def test_repeated_outside_name(self):
        for sid, raw, n in (("P205196", "ezem-{d}dumu-zi", 6),
                            ("P205469", "szu-numun", 4),
                            ("P205297", "sze-sag11-ku5 a-ra2 2(disz)-kam", 11)):
            hit, = self.lookup(sid, raw)
            self.assertEqual((hit.number, hit.intercalary, hit.quality), (n, None, "possible"))

    def test_conflicts_remain_open(self):
        self.assertEqual(readings(self.lookup("P111462", "UR", ("SH", 11))),
                         {("Girsu", 7, False), ("Umma", 10, False)})
        for year in (15, 16):
            hits = self.lookup("P135850", "UR", ("SH", year))
            self.assertEqual(readings(hits), {("Girsu", 7, False), ("Umma", 10, False)})
            self.assertTrue(all(m.quality == "possible" for m in hits))
            self.assertEqual({m.calendar for m in hits if "period-conflict" in m.rule}, {"Girsu"})
        shared = self.lookup("P108975", "szu-numun")
        self.assertEqual({m.number for m in shared}, {4, 6})
        self.assertTrue(all(m.quality == "possible" for m in shared))
        disputed = self.lookup("P114847", "ki-siki-{d}nin-a-zu", ("SS", 8))
        self.assertEqual({m.number for m in disputed}, {5})
        self.assertTrue(all("ordinal-conflict" in m.rule for m in disputed))
