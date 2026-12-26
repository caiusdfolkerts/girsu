import unittest

from chronology.catalogues import parse, attributions, load_catalogues
from chronology.regnal import YEARS, position, year_difference


class RegnalTests(unittest.TestCase):
    def test_scale(self):
        for i, (ruler, year) in enumerate(YEARS, 1):
            self.assertEqual(position(f"{ruler}{year:02}"), i)
        self.assertEqual(position("IS24"), 108)
        self.assertEqual(year_difference("SH48", "AS01"), 1)
        self.assertEqual(year_difference("AS01", "SH39"), -10)
        for bad in ["AS00", "IS25", "SS10", "SH49", "UNa", "UN19", "AS08+", "SH03*"]:
            with self.assertRaises(ValueError):
                position(bad)


class CatalogueTests(unittest.TestCase):
    def test_paired_alternatives(self):
        rows = list(parse("SH45 - 09 - 00 // AS02 - 00 - 00"))
        self.assertEqual([(a.ruler, a.year, a.month) for a in rows],
                         [("SH", 45, 9), ("AS", 2, None)])
        self.assertTrue(all("multiple" in a.flags for a in rows))
        rows = list(parse("SH45//AS02+ - 11d - 03"))
        self.assertEqual([a.year for a in rows], [45, 2])
        self.assertIn("year:02+", rows[1].flags)
        self.assertTrue(all(a.intercalary and a.month == 11 for a in rows))
        self.assertEqual([a.month for a in parse("XXXX - 09//11 - 00")], [9, 11])
        self.assertIsNone(next(parse("XXXX - 09-11 - 00")).month)

    def test_qualified(self):
        a = next(parse("Ur III.Shulgi.23.04.5 (us2 year)"))
        self.assertEqual((a.ruler, a.year, a.month, a.day), ("SH", 23, 4, 5))
        self.assertIn("(us2 year)", a.flags)
        self.assertIsNone(next(parse("Šulgi.43.02.00 (intercalated)")).intercalary)
        for token in ("11m", "11b", "13", "XX"):
            self.assertIsNone(next(parse("AS01 - " + token + " - 00")).intercalary)
        a = next(parse("SH22* - XX - 32?"))
        self.assertIn("year:22*", a.flags)
        self.assertIn("exceptional_day", a.flags)
        self.assertEqual(a.day, 32)
        self.assertIsNone(next(parse("SS10 - 00 - 00")).year)
        self.assertEqual(next(parse("Šū-Suen.09")).year, 9)
        self.assertEqual([a.month for a in parse("Amar-Suen.05.09.00 Amar-Suen.05.10.00")], [9, 10])

    def test_unplaced(self):
        for code in ("UN0a - 00 - 00", "Ur-Namma.M2.11.00", "UNg? - XX - 00"):
            a = next(parse(code))
            self.assertEqual(a.ruler, "UN")
            self.assertIsNone(a.year)
            self.assertIn("year:lettered", a.flags)
        self.assertNotEqual(next(parse("00.00.00.00")).flags, next(parse("--.--.--.--")).flags)
        self.assertIsNone(next(parse("XX01 - 00 - 00")).year)
        self.assertEqual(next(parse("unknown")).flags, ("unparsed",))
        self.assertEqual(list(parse("")), [])

    def test_scopes(self):
        row = dict(date="Amar-Suen.01.11.00", alternative_years="SH 25, SH 44",
                   dates_referenced="Šulgi.39.00.00, Amar-Suen.01.11.00",
                   accounting_period="Šulgi.39.00.00 to Amar-Suen.01.11.00")
        self.assertEqual([(a.scope, a.year) for a in attributions(row)], [
            ("origin", 1), ("alternative", 25), ("alternative", 44), ("referenced", 39),
            ("referenced", 1), ("start", 39), ("end", 1)])
        self.assertFalse(next(parse("IS.05", "alternative")).flags)

    def test_irregular_boundaries(self):
        unknown, = parse("Ur-Ninmar ensi2.00.00.00")
        self.assertIn("ruler:unplaced", unknown.flags)
        self.assertEqual(unknown.raw, "Ur-Ninmar ensi2.00.00.00")
        for raw, month, day in (("00.00..03.12", 3, 12), ("--.--11.00", 11, None),
                                ("00.0004.00", 4, None)):
            item, = parse(raw)
            self.assertEqual((item.month, item.day), (month, day))
            self.assertEqual(item.raw, raw)
            self.assertIn("irregular_separator", item.flags)
        dates = list(parse("0000 - 00 - 00 // 0000 - 10 - 10 to 0000 - 11 - 20"))
        self.assertEqual([(a.scope, a.month, a.day) for a in dates],
                         [("origin", None, None), ("start", 10, 10), ("end", 11, 20)])
        self.assertTrue(all("explicit_period" in a.flags for a in dates[1:]))

    def test_checked_catalogue_spellings(self):
        for eid, code, year, month, day in (
            ("054588", "IS02 - 07?] 19", 2, 7, 19), ("188299", "SH23 08 - 00", 23, 8, None),
            ("196882", "0000 . 08 - 28", None, 8, 28), ("066288", "SH48 - XIbis - 00", 48, 11, None),
            ("036190", "SH46 - 11, - 00", 46, 11, None),
        ):
            row = dict(external_id=eid, date=code)
            item, = attributions(row, "bdtns")
            self.assertEqual(item.raw, code)
            self.assertIn("BD26." + eid, item.flags)
            self.assertEqual((item.year, item.month, item.day), (year, month, day))
            self.assertEqual(item.intercalary, eid == "066288")
            other, = attributions(dict(external_id="other", date=code), "bdtns")
            self.assertIsNone(other.month)
            self.assertIsNone(next(attributions(row, "oracc")).month)

    def test_pinned_crosswalk(self):
        rows = load_catalogues()
        self.assertEqual([r["date"] for n, r in rows["P204239"]],
                         ["IS01 - 11 - 00", "Amar-Suen.01.11.00", "IS01 - 11 - 00"])
        self.assertEqual(dict(rows["P204239"])["oracc"]["external_id"], "055101")
        self.assertEqual(sum(name == "bdtns" for name, _ in rows["P248978"]), 2)
        self.assertFalse(any({"oracc", "oracc_extra"} <= dict(group).keys() for group in rows.values()))
        self.assertEqual(sum("oracc_extra" in dict(group) for group in rows.values()), 11526)
        supplement = dict(rows["P362236"])["oracc_extra"]
        self.assertEqual(supplement["locator"], "cdli:P362236")
        self.assertEqual(supplement["external_id"], "204348")
        self.assertEqual(dict(rows["P362236"])["bdtns"]["external_id"], "164965")
