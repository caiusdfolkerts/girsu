"""Isolated year-name regressions. None of the expected dates come from a join."""
import csv
import gzip
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chronology.years import FORMULAS, REFERENCE, STANDARD, _key, match_year


def labels(raw):
    return {f"{h.ruler}{h.year:02}" if h.year else h.ruler for h in match_year(raw)}


class YearNames(unittest.TestCase):
    def test_controlled_examples(self):
        for raw, expected in (
            ("mu {d}amar-{d}suen lugal", "AS01"),  # P204239 and P361899
            ("mu e2 puzur4-{d}da-gan ba-du3", "SH39"),  # P361899, distinct date
            ("{d}szu-{d}suen lugal uri5{ki}-ma-ke4 ma2-gur8-mah "
             "{d}en-lil2 {d}nin-lil2-ra mu-ne-dim2", "SS08"),  # P320461
            ("mu us2-sa ma2-dara4-ab-zu ba-ab-du8", "SS03"),  # P131488
            ("mu en {d}nanna masz-e i3-pa3", "SH43"),  # P100145
            ("mu us2-sa en-am-gal-an-na ba-hun", "IS05"),  # P109997
            ("mu us2-sa {d}nanna kar-zi-da", "SH37"),  # P202328
            ("mu {d}isztaran us2-sa", "SH11"),  # Molina 2023 SH11 A
        ):
            with self.subTest(raw=raw):
                self.assertEqual(labels(raw), {expected})
                self.assertEqual(match_year(raw)[0].quality, "established")

    def test_girsu_spellings(self):
        for raw, expected, quality in (
            ("mu en-unu6-gal-an-na en {d}nanna ba-hun", "AS05", "possible"),  # P204796
            ("mu lugal-e uri5{ki}-ta", "SH06 SH07", "possible"),  # P128434
            ("mu ma-da za-ab-sza-<<li>>-li{ki} ba-hul", "SS07", "possible"),  # P506871
            ("mu ma2-dara3-abzu ba-ab-du", "SS02", "possible"),  # P100310
            ("mu en-me-mah-gal-an-na en {d}nanna ba-hun-a", "AS04", "possible"),  # P100916
            ("mu ur-bi2-lum{ki} si-[mu-ru-um{ki}] lu-lu-bu{ki} u3 kar2#-[har{ki}] "
             "1(asz)?-esz sagdu-bi [szu-bur2-a] im-mi#-[ra]", "SH45", "possible"),  # P101742
            ("mu dumu-munus lugal ensi2 an-sza-na-ke4 ba-du", "SH30", "established"),
            ("mu {d}szu-{d}suen lugal uri5{ki} ma-da za-ab-sza-li{ki} mu-hul",
             "SS07", "established"),  # P110861, ma belongs to ma-da
            ("mu us2-sa {d}szu-{d}suen lugal uri5{ki}-ke4 bad3 mar-tu "
             "mu-ri2-iq-ti-id-ni-im mu-du3", "SS05", "established"),
            ("mu {d}szul-gi nita kal-ga lugal uri5{ki}-ma lugal an-ub-da limmu2-ba "
             "ki-masz{ki} hu-ur5-ti{ki} u3 ma-da-bi u4 1(asz) mu-hul mu us2-sa-a-bi",
             "SH47", "established"),  # P108479
        ):
            with self.subTest(raw=raw):
                self.assertEqual(labels(raw), set(expected.split()))
                self.assertEqual({m.quality for m in match_year(raw)}, {quality})
        self.assertFalse(match_year("mu en-mah-gal-an-na en {d}inanna ba-hun"))
        self.assertFalse(match_year("mu a2 mah sum-ma"))
        self.assertFalse(match_year("mu ma-da za-ab-sza-[x]-li{ki} ba-hul"))

    def test_numbers_count_events(self):
        for raw, year in (
            ("mu karx(GAN2)-har{ki} a-ra2 3(disz)-kam-asz ba-hul", "SH33"),
            ("mu a-ra2 3(disz@t)-kam-asz si-mu-ur4-um{ki} ba-hul", "SH32"),
            ("mu us2-sa a-ra2 3(disz)-kam si-mu-ru-um{ki} ba-hul", "SH33"),
            ("mu ki-masz{ki} a-ra2 2(disz)-kam ba-hul", "SH48"),
            ("mu si-mu-ru-um{ki} a-ra2 1(u) la2 1(disz)-kam-[asz] ba-hul", "SH44"),
        ):
            with self.subTest(raw=raw):
                self.assertEqual(labels(raw), {year})
        self.assertEqual(labels("mu si-mu-ru-um lu-lu-bu a-ra2 9-kam ba-hul"),
                         {"SH44", "SH45"})  # Disputed 45b, Firth 2013 n. 17.
        for raw, year in (("mu an-sza-an{ki} a-ra2 2-kam ba-hul", 34),
                          ("mu us2-sa a-ra2 2-kam an-sza-an{ki} ba-hul", 35)):
            hit, = match_year(raw)
            self.assertEqual((hit.ruler, hit.year, hit.quality), ("SH", year, "possible"))
        aleppo, = match_year("mu us2-sa an-sza-an{ki} ba-hul a-ra2 2(disz)-kam")
        self.assertEqual((aleppo.ruler, aleppo.year, aleppo.quality), ("SH", 35, "possible"))
        self.assertIn("Patterson", aleppo.source)
        self.assertFalse(match_year("mu us2-sa an-sza-an{ki} a-ra2 3(disz)-kam"))

    def test_successions_are_listed(self):
        for event, expected in (
            ("ki-masz{ki}", "SH46 SH47 SH48"),
            ("e2 puzur4-isz-{d}da-gan ba-du3", "SH39 SH40 SH41 SH42"),
            ("bad3 mar-tu ba-du3", "SS04 SS05 SS06"),
            ("ha-ar-szi{ki} ki-masz{ki} ba-hul", "SH48 AS01"),
            ("en {d}nanna kar-zi-da ba-hun", "AS09 SS01"),
            ("e2 {d}szara2 ba-du3", "SS09 IS01"),
        ):
            with self.subTest(event=event):
                raw = "mu " + event
                for n, label in enumerate(expected.split()):
                    self.assertEqual(labels(raw), {label})
                    raw = "mu us2-sa " + event if n == 0 else raw + " mu us2-sa-a-bi"
                self.assertFalse(match_year(raw))  # No extrapolation beyond table.
        self.assertEqual(labels("mu ki-masz{ki} ba-hul-a mu us2-sa-bi"), {"SH47"})

    def test_molina_ambiguities(self):
        # Molina 2023, pp. 281–89. Keep potential years before prosopographic filtering.
        rows = (
            ("kar2-har{ki} ba-hul", "SH24 SH31 SH33", "SH25 SH32 SH34"),
            ("si-mu-ru-um{ki} ba-hul", "SH25 SH32 SH44 IS03", "SH26 SH33 SH45 IS04"),
            ("ha-ar-szi{ki} ba-hul", "SH27 SH48", "SH28 AS01"),
            ("en eridu{ki} ba-hun", "SH28 AS08", "SH29 AS09"),
            ("dumu-munus lugal", "SH30 IS05", "SH31 IS06"),
            ("bad3 ba-du3", "SH37 SS04", "SH38 SS05", "SH39 SS06"),
            ("sza-asz-ru{ki} ba-hul", "SH42 AS06", "SH43 AS07"),
            ("en {d}nanna", "SH43 AS04 AS09"),
            ("en {d}nanna ba-hun", "AS04 AS09", "AS05 SS01"),
            ("ur-bi2-lum{ki} ba-hul", "SH45 AS02", "SH46 AS03"),
            ("en {d}inanna", "AS05 IS02 IS04"),
            ("en {d}inanna ba-hun", "AS05 IS04", "AS06 IS05"),
            ("us2-sa mu us2-sa-a-bi", "SH41 SH48 SS06"),
        )
        sources = set()
        for event, *stages in rows:
            raw = "mu " + event
            for n, expected in enumerate(stages):
                with self.subTest(raw=raw):
                    self.assertEqual(labels(raw), set(expected.split()))
                    for h in match_year(raw):
                        self.assertEqual(h.quality, "possible")
                        sources.add(h.source)
                raw = "mu us2-sa " + event if n == 0 else raw + " mu us2-sa-bi"
        self.assertEqual(len(sources), 24)
        self.assertEqual(labels("mu dumu lugal-ke4 us2-sa"), {"SH31", "IS06"})
        self.assertFalse(labels("mu dumu lugal-ke4"))

        # A check on the corpus of marked codes. Never infer extra
        # alternatives or an interval from '+' itself.
        groups = [set(stage.split()) for _, *stages in rows for stage in stages]
        with gzip.open(REFERENCE.with_name("oracc.csv.gz"), "rt", encoding="utf-8") as stream:
            tokens = [r["date"].split(" - ")[0] for r in csv.DictReader(stream)]
        marked = [t for t in tokens if "+" in t]
        self.assertEqual((len(marked), len(set(marked))), (1649, 58))
        for token in set(marked):
            codes = set(re.findall(r"(?:SH|AS|SS|IS)\d\d", token))
            self.assertTrue(codes and any(codes <= group for group in groups), token)

    def test_explicit_ruler_restricts_match(self):
        raw = "mu {d}amar-{d}en.zu lugal-e ur-bi2-lum{ki} mu-hul"
        hit, = match_year(raw)
        self.assertEqual(labels(raw), {"AS02"})
        self.assertEqual(hit.quality, "established")
        self.assertIn("amar", FORMULAS[hit.rule])
        self.assertEqual(labels("ᵈi-bi₂-ᵈsuen lugal si-mu-ru-umᵏⁱ mu-ḫul"), {"IS03"})
        self.assertEqual(labels("mu en ᵈInana Unuᵏⁱ maš-e i₃-pa₃"), {"IS02"})
        self.assertEqual(labels("mu ᵈšu-ᵈsuen lugal"), {"SS01"})
        self.assertEqual(labels("mu uš-sa bàd mar-tu ba-dù"), {"SS05"})
        self.assertEqual(labels("mu lugal-e bad3 mu-du3"), {"SH37"})
        self.assertEqual(labels("mu en {d}inanna unu{ki}-ga ba-hun"), {"AS05", "IS04"})
        self.assertFalse(match_year("mu {d}szu-{d}suen lugal-e ur-bi2-lum{ki} mu-hul"))

    def test_competing_numbering(self):
        self.assertEqual(labels("ma2 {d}nin-lil2 ba-du8"), {"SH07", "SH08"})
        self.assertEqual(labels("ma2 {d}nin-lil2 us2-sa"), {"SH08", "SH09"})
        hits = match_year("mu e2-hur-sag ba-du3")
        self.assertEqual({(h.year, h.source) for h in hits},
                         {(9, "Molina 2023 SH09"), (10, "CDLI T6K2 10")})
        self.assertEqual(len({FORMULAS[h.rule] for h in hits}), 1)

    def test_expanded_concordance_forms(self):
        # T6K2 21b / 22a, 28b, 36Ur, 45a and T6K5 19.
        fields = ("{d}nin-urta ensi2 gal {d}en-lil2-la2-ke4 e2-{d}en-lil2 "
                  "{d}nin-lil2-la2-ke4 esz-bar kin ba-an-du11-ga {d}szul-gi "
                  "lugal ur2i{ki}-ma-ke4 gan2 ni3-ka9 sza3 e2 {d}en-lil2 "
                  "{d}nin-lil2-la2-ke4 si bi2-sa2-a")
        self.assertEqual(labels("mu " + fields), {"SH20", "SH21"})
        self.assertEqual(labels("mu us2-sa " + fields), {"SH21", "SH22"})
        self.assertEqual(labels("mu en-nam-szita4 {d}szul-gi-ra-ke4 ba-gub en-{d}en-ki "
                                "eridu{ki}-ga dumu {d}szul-gi nita kalag-ga lugal ur2i{ki}-ma "
                                "lugal an ub-da limmu2-ba-ka ba-a-hun"), {"SH28"})
        for word in ("e2-nun-na", "agrun-na"):
            self.assertEqual(labels(f"mu {{d}}nanna kar-zi-da{{ki}} {word}-sze3"), {"SH36"})
        self.assertEqual(labels("mu ar-bi2-lum{ki} si-mu-ru-um{ki} lu-lu-bu{ki} "
                                "u3 kara2-har{ki} asz-sze3 sag-du-bi szu-bur2-a im-mi-ra"),
                         {"SH45"})
        store = ("mu us2-sa {d}i-bi2-{d}en.zu lugal ur2i{ki}-ma-ke4 {d}nin-lil2 "
                 "u3 {d}inanna e2-gi-na-ab-tum ku3 mu-ne-du3")
        self.assertEqual(labels(store), {"IS19"})
        self.assertEqual(match_year(store)[0].quality, "possible")

    def test_published_fragments_are_literal(self):
        fragment = "mu {d}szul-gi lugal-e a2 mah {d}en-lil2 sum-ma-ni..."
        self.assertEqual(labels(fragment), {"SH23"})
        self.assertEqual(match_year(fragment)[0].quality, "possible")
        self.assertFalse(labels(fragment.replace("en-lil2", "en-...-lil2")))
        self.assertFalse(labels("mu {d}i-bi2-{d}en.zu lugal ur2i{ki}-ma-ke4 ... bi2-ra"))

    def test_broken_and_short(self):
        hit, = match_year("mu us2-sa {d}szu-{d}suen lugal-e bad3 mar#-tu mu-du3#")
        self.assertEqual((hit.ruler, hit.year, hit.quality), ("SS", 5, "possible"))
        self.assertEqual(match_year("[mu] {d}amar-{d}suen [lugal]")[0].quality, "possible")
        postposed = "{d}szu-{d}suen lugal-e bad3 mar-tu mu-du3-a mu us2-sa-bi"
        self.assertEqual(match_year(postposed)[0].quality, "possible")
        for raw in (None, "", "mu ...", "[mu ...]-{d}suen lugal", "mu {d}amar-{d}suen",
                    "mu us2-sa", "mu 2(disz)-kam", "mu {d}amar-{d}suen lugal-e [...]",
                    "mu ki-masz{ki} ba-hul / mu an-sza-an{ki} ba-hul", "lugal"):
            self.assertFalse(match_year(raw), raw)

    def test_unplaced_ur_namma(self):
        hit, = match_year("mu ur-{d}namma lugal-e sig-ta igi-nim-sze3 giri3 si bi2-sa2-a")
        self.assertEqual((hit.ruler, hit.year, hit.quality), ("UN", None, "unplaced"))
        self.assertEqual(hit.source, "Molina 2023 UNa, CDLI T6K1 b")
        self.assertEqual(labels("mu {d}lugal-ba-gara2"), {"UN", "SH22", "SH12"})
        self.assertEqual(labels("mu us2 e2 {d}nin-gubalag ki ba-a-gar"), {"UN", "SH02"})

    def test_published_short_forms(self):
        for raw, expected in (
            ("mu lugal-e giri3 si bi-sa2-a", "UN SH06"),  # BM 28770
            ("mu lugal-e {d}nibru{ki}-ta", "SH02 SH06"),  # RTC 272
            ("mu us2 {d}nin-urta-ta", "SH04"),  # RTC 276
            ("mu us2 {d}nin-urta us2-sa", "SH05"),
            ("mu us2-sa e2 {d}nin#-urta ki ba-a-gar", "SH04"),
            ("mu us2-sa e2 {d}nin-urta us2-sa", "SH05"),
            ("mu us2 en {d}inanna ba-hun-ga2", "AS06 IS05"),
            ("us2-sa en {d}inanna", "AS06 IS03 IS05"),
            ("mu us2-sa en {d}inanna unu{ki}-ga masz2-e3 in-pa3", "IS03"),
            ("mu en-am-gal-an-na en {d}inanna masz-e i3-pa3#", "IS02 IS04"),
            ("sze mu ur-bi2-lum{ki}", "SH45 AS02"),
            ("nig2-ka9 mu us2-sa bad3 ma-da ba-du3-ka", "SH38"),
            ("mu hu-hu-uh2-nu-ri{ki} ba-hul", "AS07"),
        ):
            self.assertEqual(labels(raw), set(expected.split()), raw)
        self.assertFalse(labels("mu us2-sa ma2"))
        self.assertFalse(labels("mu us2-sa e2"))
        self.assertFalse(labels("mu {d}szu-{d}suen lugal-e ur-bi2-lum{ki} mu-hul"))

    def test_reference_round_trips(self):
        for (ruler, year), raw in STANDARD.items():
            self.assertIn(f"{ruler}{year:02}", labels(raw), raw)
        for rule, raw in FORMULAS.items():
            self.assertIn(rule, {h.rule for h in match_year(raw)}, raw)
        with REFERENCE.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                forms = row["formulas"].split("|")
                self.assertEqual(len({_key(f) for f in forms}), len(forms), row["rule"])
                for n, stage in enumerate(row["years"].split(">")):
                    codes = (c.lstrip("?MFCL") for c in stage.split(","))
                    expected = {c[:4] if c[2].isdigit() else c[:2] for c in codes}
                    for s in forms:
                        raw = "mu " + ("us2-sa " if n else "") + s.removeprefix("mu ")
                        raw += " mu us2-sa-bi" * max(0, n-1)
                        self.assertEqual(labels(raw), expected, raw)
                        self.assertEqual(len(match_year(raw)), len(expected), raw)
                        for hit in match_year(raw):
                            self.assertRegex(hit.source, r"^(CDLI T6K[1-5] |Molina 2023 |"
                                                         r"Firth 2013 |Carroué 2000 |Sollberger 1954–56 )")


if __name__ == "__main__":
    unittest.main()
