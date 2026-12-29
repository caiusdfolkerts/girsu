"""Exact page, table, note and plate retrieval in printed works."""
from unittest import TestCase
from types import SimpleNamespace

from enrichment import Catalogue
from enrichment.acquire import europe_greco as greco
from enrichment.acquire.publication_review import comparisons
from enrichment.acquire.relations_ast_works import cited
from enrichment.acquire.relations import Field
from enrichment.acquire.relations_expenses import record
from enrichment.acquire.relations_legal import table
from enrichment.build import build
from enrichment.catalogue import reference_matches, reference_term, split_reference
from enrichment.common import ROOT, read, write
from enrichment.display import publication
from enrichment.identifiers import publication_locator
from enrichment.locators import column_match, locator
from enrichment.publications import reviewed_heading
from enrichment.reconcile import Cautions
from enrichment.tests import test_catalogue as fixtures
from enrichment.work_catalogue import WorkCatalogue, citation_sources


class PrintedCoordinates(TestCase):
    def test_adjacent_note_numbers_keep_the_page(self):
        for loc in ("p. 58, nn. 73–74", "p. 58 nn. 73–74", "p. 58 and nn. 73–74"):
            for q in ("p. 58 n. 73", "p. 58, n. 74", "p. 58 notes 73-74", "p. 58 and nn. 73–74"):
                self.assertEqual(split_reference("Jones, AS 20 " + q), ("Jones, AS 20", q))
                self.assertTrue(reference_matches(loc, reference_term(q), source="afo_passages"))
            for q in ("p. 59 n. 74", "p. 58 n. 75", "p. 58 no. 74", "p. 58 nn. 73–75"):
                self.assertFalse(reference_matches(loc, reference_term(q), source="afo_passages"))
        for loc in ("p. 58 nn. 72–75", "p. 58 and n. 74", "p. 58 nn. 73–74?", "p. 58 nn. 73–74 (cf. X)"):
            self.assertFalse(reference_matches(loc, "p. 58 n. 73", source="afo_passages"))

    def test_journal_shorthand_distinguishes_item_and_note_numbers(self):
        for marker in ("Nr.", "Nr", "n°", "nº", "No."):
            query = f"ZA 53, 90 {marker} 26"
            self.assertEqual(split_reference(query), ("ZA 53", "p. 90 no. 26"))
            self.assertEqual(reference_term(f"p. 90 {marker} 26"), "p. 90 no. 26")
            self.assertEqual(reference_term(split_reference(f"DAS {marker} 311")[1]), "311")
        self.assertEqual(split_reference("Fs. Greenfield 610 Nr.1"), ("Fs. Greenfield", "p. 610 no. 1"))
        self.assertEqual(split_reference("ITT 2/1 p. 43, n° 910"), ("ITT II", "II/1, p. 43, no. 910"))
        self.assertIsNone(split_reference("ZA 53 90"))
        self.assertIsNone(split_reference("ZA 53 90 n. 26"))
        self.assertNotEqual(split_reference("DAS 311 Nr. 26"), ("DAS", "p. 311 no. 26"))
        self.assertNotEqual(reference_term("p. 90 n. 26"), reference_term("p. 90 Nr. 26"))
        self.assertNotEqual(reference_term("Nr. 311*"), reference_term("311"))
        from enrichment.identifiers import compatible_label
        self.assertFalse(compatible_label("Heuzey 1902 n. 40", "Heuzey, 1902, n° 40"))
        self.assertTrue(compatible_label("Heuzey 1902 N°040", "Heuzey, 1902, n° 40"))

    def test_pinches_headings_bind_the_number_to_the_secondary_mark(self):
        def find(work, number, item, label, query):
            scan = dict(printed_item=item, printed_secondary_label=label)
            return reference_matches(number, reference_term(query), scan=scan, key=work)

        self.assertEqual(split_reference("Berens 37 (16)"), ("Berens", "37 (16)"))
        for q in ("37 (16)", "no. 037 (16)"):
            self.assertTrue(find("cdli:13235", "037", "37", "16", q))
            self.assertFalse(find("cdli:13235", "059", "59", "37", q))
        for q in ("16 (37)", "37 (16a)", "37 (15)", "p. 37 (16)"):
            self.assertFalse(find("cdli:13235", "037", "37", "16", q))
        label = "Dec. '05, 35 and 36"
        for letter in "ab":
            for q in (f"80 ({label})", f"80{letter} ({label})"):
                self.assertTrue(find("cdli:8213", "080" + letter, "80", label, q))
        self.assertFalse(find("cdli:8213", "080a", "80", label, f"80b ({label})"))
        for q in ("Appendix", "Appendix (136)", "p. 199 (136)"):
            self.assertEqual(split_reference("Amherst " + q), ("Amherst", q))
            self.assertTrue(find("cdli:8213", "p.199", "Appendix", "136", q))
        for q in ("136", "no. 136", "p. 198 (136)", "Appendix (137)"):
            self.assertFalse(find("cdli:8213", "p.199", "Appendix", "136", q))

    def test_nisaba_catalogue_concordance_and_edition_are_separate(self):
        sources = (("american_notizia", "cdli:110576", "§8 no. 76, catalogue p. 193, concordance p. 196"),
                   ("relations_nisaba22", "bdtns:B005859", "§8.1 p. 193, BM 23446, numbered 76"),
                   ("relations_nisaba22", "bdtns:B005859", "§8.3 pp. 235–236, no. 76"))
        for q, expected in (("§8.1 no. 76", [0, 1]), ("§8.2 no. 76", [0]), ("§8.3 no. 76", [2]),
                            ("§8.1 p. 193 no. 76", [0, 1]), ("§8.1 p. 196 no. 76", []),
                            ("§8.3 pp. 235–236 no. 76", [2]), ("§8.3 p. 235 no. 76", []),
                            ("§8.1 no. 75", []), ("p. 193 no. 76", [0, 1])):
            self.assertEqual(split_reference("Nisaba 22 " + q), ("Nisaba 22", q))
            actual = [i for i, (src, key, ref) in enumerate(sources)
                      if reference_matches(ref, reference_term(q), source=src, key=key)]
            self.assertEqual(actual, expected, q)

    def test_molina_paragraph_is_bound_to_the_same_page(self):
        for q, result in (("p. 274 ¶16", True), ("¶ 16 p. 274", True), ("p. 274 §16", False),
                          ("p. 274 ¶17", False), ("¶16 p. 270", False), ("no. 16", False)):
            self.assertEqual(split_reference("Molina 2026 " + q), ("Molina 2026", q))
            self.assertEqual(reference_matches("p. 274, ¶16", reference_term(q), source="relations_molina",
                                               key="bdtns:B007499"), result, q)

    def test_oip_compound_preserves_the_published_heading(self):
        q = "§5.2 p. 193 no. 357, §5.3 p. 196, §8.3 p. 278"
        for label in ("OIP 104", "OIP 104 Text"):
            self.assertEqual(split_reference(label + " " + q), ("OIP 104", q))

    def test_journal_columns_need_a_column_extent_and_an_item_reference(self):
        self.assertEqual(split_reference("OLZ 15 cols. 392-393"), ("OLZ 15", "cols. 392-393"))
        for value, query, source, extent, expected in (
                ("p. 392", "col. 392", "bdtns", "392-393", True),
                ("p. 392", "col. 392", "bdtns", None, False),
                ("p. 392", "col. 392", "bdtns", "196-197", False),
                ("p. 392", "col. 392", "history", "392-393", False),
                ("cols. 392–393, P. 284", "cols. 392-393", "europe_weidner", "392-393", True),
                ("LB 2720, pp. 284–286", "cols. 284-286", "glyptic", "283–286", True),
                ("LB 2720, pp. 284–286", "col. 285", "glyptic", "283–286", False)):
            self.assertEqual(column_match(reference_term(value), reference_term(query), source, extent), expected)

    def test_scans_require_the_same_leaf_fascicle_and_item(self):
        scan = dict(part="III/2", printed_plate="I")
        for locator, good in (("III/2 pl. I no. 6654", True), ("pl. I, no. 06654", True),
                               ("III/1 pl. I no. 6654", False), ("pl. 1 no. 6654", False),
                               ("pl. I no. 6655", False), ("p. I no. 6654", False)):
            self.assertEqual(reference_matches("6654", reference_term(locator), scan=scan), good, locator)
        self.assertFalse(reference_matches("p. 7 n. 2 (RTC 399)", "pl. i no. 399", scan=scan))
        self.assertEqual(split_reference("ITT III/2 pl. 1 no. 4847"), ("ITT III", "III/2, pl. 1 no. 4847"))
        self.assertEqual(split_reference("ITT 2/1 p. 43, no. 910"), ("ITT II", "II/1, p. 43, no. 910"))

    def test_multi_section_references(self):
        catalogue = "§5.2 p. 191 no. 259, §5.3 pp. 195, 196, §8.3 p. 273"
        def locate(ref, query):
            return reference_matches(ref, reference_term(query), source="edition_oip104", key="bdtns:B001115")
        for q in ("p. 191", "no. 259", "p. 191 no. 259", "§5.3 p. 196", "p. 195", "§8.3 p. 273"):
            self.assertTrue(locate(catalogue, q), q)
        for q in ("p. 196 no. 259", "§5.2 p. 195", "p. 194", "pl. 195", "no. 196"):
            self.assertFalse(locate(catalogue, q), q)
        mention = "pp. 34, 54 (ITT 3, 5258:2)"
        for q in ("p. 34", "p. 54"):
            self.assertTrue(locate(mention, q))
        for q in ("p. 3", "no. 5258", "p. 44", "p. 2"):
            self.assertFalse(locate(mention, q))
        ref = "§4.1, p. 276 and §4.2, p. 277, text 1 and p. 285, table 1"
        for q, good in (("§4.1 p. 276", True), ("§4.2 p. 277 text 1", True), ("p. 277, no. 1", True),
                        ("p. 285 table 1", True), ("p. 276 no. 1", False), ("p. 277 table 1", False)):
            self.assertEqual(reference_matches(ref, reference_term(q), source="europe_notizia",
                                               key="cdli:53560"), good, q)
        notes = "p. 274, nn. 8, 11"
        for n in (8, 9, 10, 11):
            self.assertEqual(reference_matches(notes, f"p. 274 n. {n}",
                            source="europe_notizia_citations", key="cdli:53560"), n in (8, 11))

    def test_ebl_unmarked_numerals_require_a_reviewed_work_and_role(self):
        for key, name, n in (("TSDU", "TSDU", "3"), ("Pinches1915Berens", "Berens", "152")):
            pub = dict(key="ebl:" + key, designation=name, type="discussion", reference=n)
            self.assertEqual(publication_locator(pub), f"{name} p. {n}")
            self.assertIsNone(publication_locator(dict(pub, type="edition")))
            self.assertIsNone(publication_locator(dict(pub, reference="999")))
            for source in ("ebl", "ebl_search"):
                self.assertEqual(locator(n, name, key=pub["key"], source=source, role="discussion"), {"page": n})
                self.assertIsNone(locator(n, name, key=pub["key"], source=source, role="copy"))
        self.assertIsNone(publication_locator(dict(key="ebl:Other", type="discussion",
                                                   designation="Other", reference="3")))

    def test_buchanan_comparison_suffixes_and_seal_letters(self):
        for number, page in (("541", 210), ("541x", 210), ("617", 233),
                             ("617x", 233), ("617xx", 233), ("673 B", 258)):
            raw = f"{number}, p. {page}"
            def matches(text):
                return reference_matches(raw, reference_term(text), "ENES", key="cdli:1645589",
                                         source="yale_seals")
            for ref in (number, "no. " + number, f"p. {page} no. {number}"):
                self.assertTrue(matches(ref), ref)
                self.assertEqual(split_reference("ENES " + ref), ("ENES", ref))
            self.assertFalse(matches(f"p. {page+1} no. {number}"))
            self.assertFalse(matches("no. " + number + "x"))
            self.assertFalse(matches(f"pl. {page}"))
            if not number.isdecimal():
                self.assertFalse(matches("no. " + number[:3]))

    def test_explicit_page_lists_are_neither_ranges_nor_items(self):
        source, key = "relations_expenses", "bdtns:B005859"
        def matches(ref, query):
            return reference_matches(ref, reference_term(query), source=source, key=key)
        for ref in ("pp. 114, 143", "§6 pp. 114, 143"):
            self.assertEqual(locator(ref, None, source=source, key=key), {"pages": ["114", "143"]})
            for yes in ("p. 114", "p. 143", "pp. 114, 143"):
                self.assertTrue(matches(ref, yes))
            for no in ("p. 127", "no. 114", "pl. 143", "p. 143 n. 2", "pp. 114–143"):
                self.assertFalse(matches(ref, no))
        for ref in ("p. 114, 143", "pl. 114, 143", "pp. 114–143", "pp. 114, 143–145",
                    "pp. 114, 143, BM 123", "pp. 114, 143 n. 2", "§7 pp. 114, 143"):
            self.assertFalse(matches(ref, "p. 143"), ref)
        self.assertFalse(reference_matches("§6 pp. 114, 143", "p. 143", source="other", key=key))

    def test_compact_page_and_item_are_work_specific(self):
        for key, raw, page, number in (("cdli:19761", "47 57", "47", "57"),
                                       ("cdli:19757", "179 46", "179", "46"),
                                       ("cdli:1649494", "139 008", "139", "008")):
            for source in ("cdli", "history"):
                self.assertEqual(locator(raw, None, key=key, source=source),
                                 {"page": page, "item": number})
                self.assertTrue(reference_matches(raw, f"p. {page} no. {int(number)}", key=key, source=source))
                self.assertFalse(reference_matches(raw, f"p. {page} n. {int(number)}", key=key, source=source))
            self.assertIsNone(locator(raw, None, key=key, source="oracc"))
        for key, raw in (("cdli:19757", "47 57"), ("cdli:19761", "47 54"),
                         ("cdli:1649494", "142 54"), ("cdli:1649494", "139 8?")):
            self.assertIsNone(locator(raw, None, key=key, source="cdli"))

    def test_colon_identifies_the_note(self):
        for label in ("NABU 2011:50", "NABU 2011: 50", "N.A.B.U. 2008:60", "NABU 2011/50", "CDLB 2002:3"):
            self.assertEqual(split_reference(label + " p. 52"), (label, "p. 52"))
        self.assertEqual(split_reference("Maekawa 1997: 114"), ("Maekawa 1997", "114"))

    def test_itt_fascicle_and_complete_range(self):
        self.assertEqual(reference_term("p. 114-115"), reference_term("pp. 114–115"))
        self.assertNotEqual(reference_term("pl. 114-115"), reference_term("pp. 114–115"))
        for part, page, number in (("II/1", "p. 24", 762), ("II/2", "p. 18", 3160),
                                   ("II/1", "pp. 29-30", 824)):
            ref = f"{page}, no. {number}"
            def matches(text):
                return reference_matches(ref, reference_term(text), "ITT " + part, key="cdli:17906",
                                         source="istanbul_itt", role="historical_catalogue")
            self.assertTrue(matches(f"{part}, {page} no. {number}"))
            self.assertFalse(matches(f"{part}, {page} no. {number+1}"))
            self.assertFalse(matches(f"{'II/1' if part == 'II/2' else 'II/2'}, {page} no. {number}"))
        self.assertFalse(matches("II/1, p. 30 no. 824"))

    def test_inventory_qualifiers(self):
        for pid, key, cited_as, expected in (
                ("P112797", 20135, "32 Liv 63", [("63", "candidate"), ("Liv 63", "asserted")]),
                ("P127949", 35156, "p. 145 FM 56", [("FM 56", "asserted")])):
            field = Field("publications.exact_reference", "/publications/0", cited_as, publication_id=key)
            entries = [(i, r) for i, r in table("expenses") if r["cdli_id"] == pid]
            row = record(SimpleNamespace(by_id={pid: [field]}, current=set()), pid, entries)
            self.assertEqual([(r["reference"], r["status"]) for r in row["publications"][1:]], expected)
        for key in ("cdli:1648545", "bdtns:B000976"):
            for ref, yes, no in (("00824 + 27774", "824", "27774"), ("1021+1022", "1022", "1023")):
                self.assertTrue(reference_matches(ref, yes, "TCTI 1", key=key, number=True))
                self.assertFalse(reference_matches(ref, no, "TCTI 1", key=key, number=True))
        for key in ("cdli:39298", "bdtns:B000814"):
            for ref, yes, no in (("04284 + 07211", "4284", "7211"), ("03944+04759", "3944", "4759"),
                                 ("3345 + 3395", "3395", "3394"), ("3796 + 3801", "3801", "3802")):
                self.assertTrue(reference_matches(ref, ref, "TCTI 2", key=key))
                self.assertTrue(reference_matches(ref, yes, "TCTI 2", key=key, number=True))
                self.assertFalse(reference_matches(ref, no, "TCTI 2", key=key, number=True))
        self.assertFalse(reference_matches("63", "p. 63", key="cdli:20135", source="relations_expenses"))
        self.assertTrue(reference_matches("63", "p. 63", key="cdli:20135", source="cdli"))

    def test_text_numbers_inside_article_page_span(self):
        for label, item, cdli in (("OMRO 56", "07", 31750), ("LAOS 1", "13", 207178),
                                  ("LAOS 1", "16", 207178)):
            pub = cited(f"{label} {item}")
            self.assertEqual(pub["key_basis"], f"reviewed volume and item in CDLI {cdli}")
            self.assertEqual(locator(item, label, key=pub["key"], data=pub), {"item": item})
        self.assertEqual(cited("OMRO 68 7")["key_basis"], "reviewed volume and page range")
        self.assertEqual(cited("LAOS 1 p. 13")["key_basis"], "reviewed volume and page range")
        self.assertEqual(locator("7", "LAOS 1", key="cdli:207178"), {"item": "7"})
        self.assertIsNone(locator("18", "LAOS 1", key="cdli:207178"))
        self.assertEqual(locator("p. 7", "OMRO 56", key="cdli:31750"), {"page": "7"})
        self.assertIsNone(locator("007", "RA 019", key="cdli:34975"))

    def test_seal_and_tablet_catalogue_entries(self):
        for label, item in (("Parrot, Glyptique 131", "131"), ("ENES", "538"),
                            ("UCP 09-02-2, 046", "046"), ("LEM 195", "195")):
            self.assertEqual(locator(item, label), {"item": item})
        self.assertIsNone(locator("046", "UCP 9/2"))
        self.assertIsNone(locator("195", "LEM", key="ebl:example"))
        self.assertEqual(locator("19", "Notizia, MT, 19 (BM 109747)",
                                 key="bdtns-abbrev:messaggeri-diss"), {"item": "19"})

    def test_same_edition_numbers(self):
        for cited_as, label, role, number, expected in (
                ("677 = 682", "NATN", "primary", "677", True),
                ("677 = 682", "NATN 677 = 682", "edition", "682", True),
                ("282 = 787", "MVN 13", "history", "282", False),
                ("282 = MVN 13, 787", "MVN 3", "primary", "787", False),
                ("677 = 682", "RA 19", "primary", "682", False),
                ("677–682", "NATN", "primary", "682", False),
                ("p. 16 = p. 300", "NATN", "primary", "300", False),
                ("pl. 3 no. 10", "Atiqot 4", "edition", "10", True),
                ("pl. 3 no. 10", "Atiqot 4", "edition", "3", False),
                ("084 no. 26", "ZA 82", "primary", "26", True),
                ("084 no. 26", "ZA 82", "primary", "84", False)):
            self.assertEqual(reference_matches(cited_as, number, label, role=role, number=True), expected)

    def test_explicit_coordinates(self):
        for source, key, cited, included, excluded in (
            ("cdli", "cdli:1512708", "p. 49, p. 86 n. 279, p. 87 n. 282",
             ("p. 86", "p. 86, n. 279", "p. 87 note 282"), ("p. 49 n. 279", "p. 86 n. 282", "p. 86 no. 279")),
            ("cdli", "cdli:1647814", "p. 75 no. 13, p. 83",
             ("p. 75, no. 13", "p. 83"), ("p. 83 no. 13",)),
            ("bdtns", "bdtns:B000067", "p. 133 no. 1",
             ("p. 133 no.1", "p.133, no. 001"), ("p. 133 n. 1", "p. 133 no. 11")),
            ("bdtns", "bdtns:B005779", "001 (pl. 51)",
             ("pl. 051", "pl. 51 no. 001", "no. 1"), ("p. 51", "no. 51", "pl. 51 no. 2")),
            ("bdtns", "bdtns:B005779", "2 Gould (pl. 100)", ("pl. 100",), ("no. 2",)),
            ("bdtns", "bdtns:B005780", "299+357 (pl. 135)",
             ("pl. 135", "no. 357", "no. 299"), ("no. 135",)),
            ("bdtns", "bdtns:B005780", "241 (pl. 110) (A 31903)",
             ("pl. 110", "no. 241"), ("pl. 100", "no. 31903")),
            ("bdtns", "bdtns:B005778", "024 (pl. 16+154)", (), ("pl. 154",)),
            ("bdtns", "bdtns:B000067", "001 (pl. 51)", (), ("pl. 51",)),
            ("edition_nsgu", None, "p. 6, p. 86, p. 118 with n. 4, p. 119 ff.",
             ("p. 118", "p. 118 n. 4", "p. 119 ff."), ("p. 86 n. 4", "p. 119", "p. 119 f.")),
            ("bdtns", "bdtns:B000052", "p. 106 f. no. 11", ("p. 106 f.", "p. 106 f. no. 11"),
             ("p. 106", "p. 107", "p. 106 ff.", "p. 106 f. no. 1")),
            ("bdtns", "bdtns:B000844", "p. 114 n. 92; 141 n. 267 (last ref.=?)",
             ("p. 114", "p. 114 n. 92"), ("p. 141", "p. 141 n. 267", "p. 114 n. 267")),
            ("edition_nsgu", None, "addenda p. 7, no. 35, l. 31, under II p. 58 on no. 34",
             ("p. 7", "p. 7 no. 35"), ("p. 58", "II p. 58", "p. 7 no. 34")),
            ("yale_seals", "cdli:1645589", "617xx, p. 233", ("p. 233",), ("p. 617",)),
            ("american_eames", "cdli:1653846", "P 6, pp. 127–128", ("pp. 127-128",), ("p. 6", "p. 127")),
            ("civil", "handle:2445/129686", "II.21, p. 565, comment on line 49 (AO 4209:6 (NFT p. 185))",
             ("II.21, p. 565", "p. 565, line 49"), ("p. 185", "p. 49", "p. 565, line 6")),
            ("edition_pinches", None, "p. 164, ll. 1–15",
             ("p. 164, lines 1-15", "p. 164 (ll. 1-15)"), ("p. 164, line 2", "p. 15")),
            ("paris_janneau", None, "p. 10 fig. III and p. 11 n. 3, AO 4359",
             ("p. 11 n. 3",), ("p. 10 n. 3",)),
            ("bdtns", "bdtns:B007629", "I, p. 155, II, p. 48",
             ("I p. 155", "II p. 48"), ("I p. 48", "II p. 155", "p. 48")),
            ("american_haverford", "cdli:17304", "part 2, p. 29, no. 1, register cites pl. 51",
             ("2, p. 29", "part 2, p. 29 no. 1"), ("p. 29", "1, p. 29", "pl. 51")),
            ("europe_judge", None, "p. 5 §7.2; p. 7 Table 4, item 6, AAICAB 1/3 pl. 204, Bod B 20 (127)",
             ("p. 7", "Table 4", "p. 7, table 4", "Table 4, item 6"), ("p. 5, table 4", "pl. 204")),
            ("relations_such", None, "p. 90, Table I.B, no. 37",
             ("Table I.B", "Table I.B, no. 37"), ("Table I", "p. 90, table B")),
            ("relations_allred", None, "p. 114, Table 3.1", ("Table 3.1",), ("Table 3",)),
            ("relations_veldhuis", None, "p. 91, Table 2a", ("Table 2a",), ("Table 2",)),
            ("specialist_adab", None, "table B.3, p. 145, A1153", ("Table B.3", "p. 145"), ("Table B",)),
            ("cdli", None, "pl. 69. fig. 2c, p. 85", ("p. 85", "pl. 69"), ("pl. 2",)),
            ("oracc", "cdli:18567", "06993 pl. I", ("pl. I",), ("pl. II",)),
            ("louvre", "citation:ada8ea26b62162381d68f768", "FT 2, pl.L", ("pl. L",), ("pl. LI",)),
            ("bdtns", None, "no. 465, pl. LI no. 304", ("pl. LI", "pl. LI no. 304"), ("pl. L",)),
            ("american_reid", None, "p. 30, n. 72, CT 10, pl. 24", ("p. 30",), ("pl. 24",)),
            ("europe_cripps", None, "Table 3, appendix, CT 7, pl. 21, BM 13165", ("Table 3",), ("pl. 21",)),
            ("relations_chronology", None, "p. 81, AS 1, VI, Yoshikawa, ASJ 10, p. 249, 7",
             ("p. 81",), ("p. 249",)),
        ):
            for query in (*included, *excluded):
                with self.subTest(reference=cited, at=query):
                    self.assertEqual(reference_matches(cited, reference_term(query), key=key, source=source),
                                     query in included)

    def test_distinct_components(self):
        for work, query in (("ENES", "p. 233 no. 617"), ("BBVO 10", "p. 86 n. 279"),
                            ("Nisaba 22", "Table L"), ("HSAO 16", "pl. LI no. 304"),
                            ("BBVO 10", "p. 237 (ll. 1–6)")):
            self.assertEqual(split_reference(f"{work} {query}"), (work, query))


class ReverseQueries(TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_jones_two_notes_on_one_page(self):
        examples = {r["source_id"]:r for r in read(ROOT / "evidence/afo_passages.jsonl.gz")}
        self.put("afo_passages", [dict(examples[pid], source_id=f"P{i:06d}") for i, pid in
                                  enumerate(("P108595", "P123187", "P108533"), 1)])
        self.put("cdli_works", [dict(key="cdli:1648502", designation="Jones, AS 20")])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for ref in ("p. 58 n. 73", "p. 58 n. 74", "p. 58 nn. 73–74", "p. 58, nn. 73-74"):
                expected = ["P000001", "P000002"]
                self.assertEqual(c.work_tablets("cdli:1648502", reference=ref), expected)
                self.assertEqual([x["source_id"] for x in c.find("Jones, AS 20 " + ref,
                                                                include_candidates=False)], expected)
            self.assertEqual(c.work_tablets("cdli:1648502", reference="p. 58 n. 74", include_candidates=True),
                             ["P000001", "P000002", "P000003"])

    def test_ebl_page_and_item_can_coincide(self):
        key = "ebl:TSDU"
        def claim(kind, ref):
            return dict(key=key, designation="TSDU", type=kind, reference=ref)
        self.put("ebl", [
            dict(source_id="P000001", publications=[claim("edition", "no. 3"), claim("discussion", "3")]),
            dict(source_id="P000002", publications=[claim("edition", "no. 7"), claim("discussion", "3")]),
            dict(source_id="P000003", publications=[claim("copy", "pl. 3"), claim("edition", "14")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for query, pids in (("3", ["P000001"]), ("no. 3", ["P000001"]),
                                ("p. 3", ["P000001", "P000002"]), ("pl. 3", ["P000003"])):
                self.assertEqual([x["source_id"] for x in c.find("TSDU " + query)], pids)
                if query != "3":
                    self.assertEqual(c.work_tablets(key, reference=query), pids)
            self.assertEqual(c.work_tablets(key, reference="3"), ["P000001", "P000002"])
            self.assertEqual(c.work_tablets(key, reference="14"), ["P000003"])
            for prefix in ("p. ", "pl. ", "no. "):
                self.assertFalse(c.work_tablets(key, reference=prefix + "14"))
            for pid, raw, label in (("P000002", "3", "TSDU p. 3"), ("P000003", "14", "untyped reference 14")):
                row, = [r for r in c.entry(pid)["publications"] if r.get("work_key") == key and r["reference"] == raw]
                self.assertIn(label, str(publication(row)))

    def test_buchanan_qualifications_depend_on_the_exact_suffix(self):
        cases = [r for r in read(ROOT/"acquire"/"publication_reviews.jsonl")
                 if r["witness"]["dataset"] == "yale_seals"]
        self.assertEqual({r["source_id"] for r in cases}, {"P136151", "P136142"})
        path = self.src / "cases.gz"
        write(path, cases)
        for case in cases:
            self.put(case["claim"]["dataset"], [
                dict(source_id=case["source_id"], publications=[case["claim"]["citation"]])])
        for changed in (False, True):
            self.put("yale_seals", [
                dict(source_id=case["source_id"], publications=[dict(case["witness"]["citation"],
                     **({"reference": "617, p. 233"} if changed else {}))]) for case in cases])
            rows = list(comparisons(self.src, path))
            self.assertEqual([r["issues"][0]["kind"] for r in rows],
                             ["review_evidence_changed" if changed else "reviewed_locator"] * 2)

    def test_full_table_row_belongs_to_one_citation(self):
        examples = [r for r in read(ROOT / "evidence/headbands.jsonl.gz")
                    if r["source_id"] in ("P109033", "P112793")]
        self.put("headbands", [dict(r, source_id=f"P{i:06d}") for i, r in enumerate(examples, 1)])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for label in ("Firth, ATR 54", "Firth 2012", "ATR 54"):
                page = label + " p. 58, Table 1"
                self.assertEqual(len(c.find(page)), 2)
                self.assertEqual(c.resolve(page + ", DAS 311"), "P000001")
                self.assertEqual(c.resolve(page + ", MCS 5, 31 AOTc 229"), "P000002")
                # DAS 229 is an edition of the same tablet, but it is
                # not the designation Firth actually uses in this row.
                self.assertFalse(c.find(page + ", DAS 229"))
                for bad in ("p. 59, Table 1, DAS 311", "p. 58, Table 2, DAS 311",
                            "p. 58, Table 1, DAS 3110", "p. 58, Table 1, DAS 311?"):
                    self.assertFalse(c.find(label + " " + bad))

    def test_quoted_coordinate_needs_a_whole_reference_and_accepted_key(self):
        work = "Example 2022, ch. II"
        ref = "p. 3, Table L, BM 12439B"
        self.put("cdli_works", [dict(key="cdli:1", designation=work)])
        self.put("cdli", [dict(source_id=f"P{i:06d}", details=dict(snapshot="base"), publications=[
            dict(type="discussion", key="cdli:1", designation="Alternate title", reference=ref, **options)])
            for i, options in enumerate(({}, {"key_status": "candidate"}, {"scope": "group"}), 1)])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            query = work + " " + ref
            self.assertEqual([x["source_id"] for x in c.find(query)], ["P000001", "P000002"])
            self.assertEqual(c.resolve(query), "P000001")
            self.assertFalse(c.find(query[:-1]))
            self.assertFalse(c.find(query.replace("Table L", "Table K")))

    def test_complete_label_before_its_page(self):
        names = ["Molina 2023, ch. IX", "Molina 2023, ch. X", "Garcia Ventura 2012, PhD"]
        self.put("cdli_works", [dict(key=f"cdli:{index}", designation=label)
                                for index, label in enumerate(names, 1)])
        self.put("cdli", [dict(source_id=f"P{i:06d}", details=dict(snapshot="base"), publications=[
            dict(type="discussion", key=f"cdli:{i}", designation=label, reference=ref)])
            for i, (label, ref) in enumerate(zip(names, ("pp. 265, 268", "p. 268", "p. 146")), 1)])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for label, page, pid in zip(names, (268, 268, 146), ("P000001", "P000002", "P000003")):
                self.assertEqual([x["source_id"] for x in c.find(f"{label} p. {page}")], [pid])
            self.assertFalse(c.find(names[0] + " p. 266"))
            self.assertFalse(c.find(names[0] + " no. 268"))
            self.assertFalse(c.find("Molina 2023, ch. XI p. 268"))
            for ref in ("pp. 265, 268", "p. 265", "p. 268"):
                self.assertEqual(c.work_tablets("cdli:1", reference=ref), ["P000001"])
                self.assertEqual(c.work("cdli:1", reference=ref)["tablets"], ["P000001"])

    def test_volume_and_page_across_articles_retain_proposed_labels(self):
        self.put("bdtns_works", [dict(key=f"bdtns:B00010{i}", citation=f"Example {i}, RA 8, pp. 1–40")
                                  for i in range(1,4)])
        self.put("bdtns", [dict(source_id=f"P{i:06d}", publications=[dict(
            key=f"bdtns:B00010{i}", designation=f"Article {i}", abbreviation="RA 8",
            type="study", reference=ref, key_status=status)])
            for i,(ref,status) in enumerate((("p. 5 f. no. 4", "confirmed"),("p. 9 n. 2", "confirmed"),
                                            ("p. 9 n. 3", "candidate")), 1)])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            with self.assertRaises(ValueError):
                c.resolve_work("RA 8")
            self.assertEqual(c.resolve("RA 8 p. 5 f."), "P000001")
            self.assertEqual(c.resolve("RA 8 p. 9"), "P000002")
            self.assertFalse(c.find("RA 8 9 Nr. 2"))
            self.assertFalse(c.find("RA 8 p. 9 n° 3"))
            self.assertFalse(c.find("RA 8 p. 10"))
            hit, = [h for h in c.find("RA 8 p. 9") if h["source_id"] == "P000003"]
            self.assertEqual(hit["matches"][0]["status"], "candidate")
            # The complete reference is an attested alias even though its
            # mapping to a bibliographic work still awaits confirmation.
            self.assertEqual(c.resolve("RA 8 p. 9 n. 3"), "P000003")
            self.assertFalse(c.work_tablets("bdtns:B000103", reference="p. 9 n. 3"))

    def test_greco_section_requires_its_text_and_preserves_conflicting_study(self):
        key = "bdtns:B006946"
        pids = ["P110612", "P133343", "P113377"]
        cases = [r for r in read(ROOT/"acquire"/"publication_reviews.jsonl")
                 if r["witness"]["dataset"] == "europe_greco"]
        self.assertEqual({r["source_id"] for r in cases}, set(pids[:2]))
        self.put("girsu", [dict(source_id=p, details=dict(partition="catalogue")) for p in pids])
        self.put("cdli", [dict(source_id=p, details=dict(snapshot="base")) for p in pids])
        self.put("oracc", [])
        self.put("bdtns_works", [dict(key=key, abbreviation="CDLJ 2021/2")])
        self.put("europe_greco", [greco.record(int(pid[1:])) for pid in pids])
        formats = ["transliteration", "translation"]
        self.put("bdtns", [dict(source_id=case["source_id"], publications=[
            dict(case["claim"]["citation"], abbreviation="CDLJ 2021", formats=formats)]) for case in cases])
        path = self.src / "cases.gz"
        write(path, cases)
        self.put("reviewed", comparisons(self.src, path))
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for n, pid in zip((11, 18, 1), pids):
                section = greco.section(n)
                self.assertFalse(c.work_tablets(key, reference=section))
                for ref in (f"{section}, text {n}", f"{section}. Text {n}", f"{section} Text {n}"):
                    self.assertEqual(c.work_tablets(key, reference=ref), [pid])
                    self.assertEqual(c.work(key, reference=ref)["tablets"], [pid])
                    self.assertEqual([x["source_id"] for x in c.find("CDLJ 2021:2 " + ref)], [pid])
            for case in cases:
                raw, pid = case["claim"]["citation"], case["source_id"]
                for label in (raw["designation"], "B006946 " + raw["reference"].removeprefix("2 ")):
                    self.assertFalse(c.find(label, include_candidates=False))
                    self.assertEqual([x["source_id"] for x in c.find(label)], [pid])
                study, = [r for r in c.entry(pid)["publications"] if r["type"] == "study"]
                self.assertEqual(study["reference"], raw["reference"])
                self.assertEqual(study["formats"], formats)
                self.assertEqual((study["status"], study["key_status"]), ("candidate", "confirmed"))

    def test_lambert_installment_distinguishes_note_and_disputed_number(self):
        key = "cdli:1649494"
        self.put("cdli", [dict(source_id=pid, details=dict(snapshot="base"), publications=[
            dict(type="history", key=key, designation="RA 55 (pp. 135-146)", reference=ref)])
            for pid, ref in [("P000001", "142 59"), ("P000002", "136 3"), ("P000003", "139 11")]])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for ref, pid in (("p. 142", "P000001"), ("p. 142 no. 59", "P000001"),
                             ("no. 59", "P000001"), ("p. 136 n. 3", "P000002"), ("p. 139", "P000003")):
                self.assertEqual(c.work_tablets(key, reference=ref), [pid])
                self.assertEqual([x["source_id"] for x in c.find("RA 55 " + ref)], [pid])
            self.assertEqual(c.work_tablets(key, reference="139 11"), ["P000003"])
            for ref in ("no. 11", "p. 139 no. 10", "p. 136 no. 3", "no. 3", "p. 142 no. 58"):
                self.assertFalse(c.work_tablets(key, reference=ref))

    def test_mercer_article_heading_and_different_text_number(self):
        pid, key = "P135253", "cdli:19761"
        old = "JSOR 14, 47 54"
        pub = dict(type="history", key=key, link_id=276487388, designation=old,
                   title="Babylonian Contracts", bibtexkey="Mercer1930JSOR14", reference="47 57")
        for change in (dict(reference="47 54"), dict(link_id=1), dict(key="cdli:19757")):
            self.assertIsNone(reviewed_heading(dict(source="cdli", source_id=pid), {**pub, **change}))
        self.put("girsu", [dict(source_id=p, details=dict(partition="catalogue"))
                            for p in (pid, "P000001", "P000002")])
        self.put("cdli", [dict(source_id=p, details=dict(snapshot="base"),
                               publications=[pub] if p == pid else [])
                          for p in (pid, "P000001", "P000002")])
        self.put("factgrid", [dict(source_id=pid, details=dict(aliases=[old + ", 47 57"]))])
        self.put("cdli_works", [dict(key=key, designation=old, title=pub["title"])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for bad in (old, old + ", 47 57"):
                self.assertFalse(c.find(bad, include_candidates=False))
                self.assertEqual([x["source_id"] for x in c.find(bad)], [pid])
            for good in ("JSOR 14 47 57", "JSOR 14 no. 57", "JSOR 14 p. 47 no. 57"):
                self.assertEqual([x["source_id"] for x in c.find(good, include_candidates=False)], [pid])
            self.assertFalse(c.work_tablets(key, reference="no. 54"))
            self.assertEqual(c.work_tablets(key, reference="no. 57"), [pid])
            entry = c.entry(pid)["publications"][0]
            self.assertEqual(entry["source_designation"], old)
            self.assertEqual(entry["locator"], {"page": "47", "item": "57"})
            raw = next(x["data"] for x in c.get(pid)["evidence"] if x["source"] == "cdli")
            self.assertEqual(raw["publications"], [pub])
            record = WorkCatalogue(c.db).record(key)
            self.assertEqual(record["title"], pub["title"])
            self.assertEqual(record["sources"][0]["source_designation_scope"], "locator")
            for item in (record, *citation_sources(c.db, key)):
                self.assertNotEqual(item.get("designation"), old)

    def test_star_on_the_item(self):
        key = "bdtns:B000410"
        self.put("bdtns", [dict(source_id=pid, publications=[dict(
            type="edition", key=key, abbreviation="RA 62", designation="RA 62, " + ref, reference=ref)])
            for pid, ref in [("P000001", "p. 14 no. 22"), ("P000002", "p. 14 no. 22*")]])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for item, pid in (("22", "P000001"), ("22*", "P000002")):
                for ref in (f"no. {item}", f"p. 14, no. {item}", f"p. 14 no.{item}"):
                    self.assertEqual(c.work_tablets(key, reference=ref), [pid])
                    self.assertEqual(c.work(key, reference=ref)["tablets"], [pid])
                    self.assertEqual([x["source_id"] for x in c.find("RA 62 " + ref)], [pid])
            self.assertFalse(c.find("RA 62 p. 14* no. 22"))
            self.assertFalse(reference_matches("p. 73*", "p. 73"))

    def test_leiden_range_includes_only_its_numbered_text(self):
        key = "cdli:31750"
        self.put("europe_omro", [dict(source_id="P000001", publications=[dict(
            type="edition", key=key, designation="OMRO 56", reference="p. 9-12 8")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for ref in ("p. 9–12 8", "p. 9-12", "pp. 9–12, no. 8", "p. 9-12 no. 8"):
                self.assertEqual(c.work_tablets(key, reference=ref), ["P000001"])
                self.assertEqual([x["source_id"] for x in c.find("OMRO 56 " + ref)], ["P000001"])
            for ref in ("p. 9", "p. 10", "p. 12", "p. 9-12 no. 9"):
                self.assertFalse(c.work_tablets(key, reference=ref))
                self.assertFalse(c.find("OMRO 56 " + ref))
            self.assertFalse(reference_matches("p. 9-12 8", "8", key="cdli:1597758", source="europe_omro"))

    def test_barton_register_selects_one_part_at_a_time(self):
        self.put("cdli_works", [dict(key="cdli:17304", designation="HLC")])
        self.put("bdtns_works", [dict(key=f"bdtns:B00{5777+n}", abbreviation=f"HLC {n}") for n in (1, 2, 3)])
        self.put("history", [dict(source_id="P000001", publications=[dict(
            type="primary", designation="HLC 001 (pl. 051)")])])
        def line(part, page, number, plates):
            return dict(key="cdli:17304", designation="HLC", url="https://example.org/register",
                        reference=f"part {part}, p. {page}, no. {number}, register cites pl. {plates}")
        self.put("american_haverford", [
            dict(source_id="P000001", publications=[line(2, 29, 1, "51")], details=dict(register=[
                dict(part=2, page=29, number="1", plates_as_printed=[51])])),
            dict(source_id="P000002", publications=[line(1, 19, 24, "16"), line(3, 54, 24, "154")],
                 details=dict(register=[dict(part=1, page=19, number="24", plates_as_printed=[16]),
                                        dict(part=3, page=54, number="24", plates_as_printed=[154])])),
            dict(source_id="P000003", status="candidate", publications=[line(1, 19, 3, "38, 39")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for label, pids in (("HLC 2 p. 29", ["P000001"]), ("HLC II p. 29 no. 1", ["P000001"]),
                                ("HLC 1 pl. 51", []), ("HLC 001 (pl. 051)", ["P000001"]),
                                ("HLC 1 pl. 16 no. 24", ["P000002"]), ("HLC 3 pl. 154", ["P000002"]),
                                ("HLC 1 pl. 154", []), ("HLC 3 pl. 16", []), ("HLC 1 pl. 38", [])):
                self.assertEqual([r["source_id"] for r in c.find(label, include_candidates=False)], pids, label)
            for key, ref in (("cdli:17304", "3, pl. 154 no. 24"), ("bdtns:B005780", "no. 24"),
                             ("bdtns:B005778", "pl. 16"), ("bdtns:B005780", "p. 54 no. 024")):
                self.assertEqual(c.work_tablets(key, reference=ref), ["P000002"])
                self.assertEqual(c.work(key, reference=ref)["tablets"], ["P000002"])

    def test_virolleaud_requires_the_printed_heading_and_both_inscriptions(self):
        case, = [r for r in read(ROOT/"acquire"/"publication_reviews.jsonl")
                 if r["source_id"] == "P133516" and r["claim"]["citation"].get("link_id") == 276896461]
        path = self.src/"cases.gz"
        write(path, [case])
        first, second = case["source_id"], case["witness"]["source_id"]
        self.put("cdli", [dict(source_id=pid, publications=[dict(case[key]["citation"], status="asserted")])
                          for pid, key in ((first, "claim"), (second, "witness"))])
        scan = case["scan"]
        for scans, changed in (([scan], None), ([scan, scan], None), ([dict(scan, reference="010")], None),
                               ([scan], first), ([scan], second)):
            self.put("girsu", [dict(source_id=pid, details=dict(atf=dict(
                numbered_sha256=d if pid != changed else "new"))) for pid, d in case["numbered_sha256"].items()])
            self.put("literature_pages", scans)
            result, = comparisons(self.src, path)
            checks = Cautions()
            checks.register(result)
            trusted = scans == [scan] and changed is None
            self.assertEqual(result["issues"][0]["kind"],
                             "reviewed_locator" if trusted else "review_evidence_changed")
            self.assertEqual(checks.label_status(first, "Comptabilité 009", "asserted"),
                             "candidate" if trusted else "asserted")
            self.assertEqual(checks.label_status(first, "TÉL 010", "asserted"), "asserted")
            self.assertEqual(checks.label_status(second, "Comptabilité 009", "asserted"), "asserted")

    def test_printed_roman_numeral_and_conflicting_omro_page(self):
        self.put("cdli_works", [dict(key="cdli:1649743", designation="Comptabilité")])
        self.put("literature_pages", [dict(source_id=pid, publication_id=1649743, status=status,
                 reference=ref, details=dict(section="transcription", printed_page=10, entries=[dict(label="IX")]))
                 for pid, ref, status in (("P000001", "09", "candidate"), ("P000002", "009", "asserted"))])
        self.put("bdtns", [dict(source_id="P000001", publications=[dict(key="bdtns:B000483",
            designation="OMRO 56, p. 8 no. 7", reference="p. 8 no. 7", abbreviation="OMRO 56")])])
        self.put("oracc", [dict(source_id="P000002", publications=[dict(key="oracc:P000002:primary",
            designation="OMRO 56, p. 8")])])
        self.put("reviewed", [dict(source_id="P000002", details=dict(scope="cross_check",
            qualifications=dict(headings=["OMRO 56, p. 8"])))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.work_tablets("cdli:1649743", reference="IX"), ["P000002"])
            self.assertEqual(c.resolve("Comptabilité IX"), "P000002")
            self.assertEqual(c.resolve("OMRO 56 p. 8"), "P000001")
            self.assertEqual(len(c.find("OMRO 56 p. 8", include_candidates=True)), 2)

    def test_explicit_and_unmarked_pages_and_numbers(self):
        self.put("cdli_works", [dict(key="cdli:23579", designation="MVN 12"),
                                dict(key="cdli:53932", designation="Fs Foster (pp. 185-202)")])
        self.put("cdli", [dict(source_id=f"P{i:06d}", details=dict(snapshot="base"), publications=[pub])
                          for i, pub in enumerate((
                              dict(key="cdli:23579", designation="MVN 12", type="collation", reference="p. 94"),
                              dict(key="cdli:23579", designation="MVN 12", type="primary", reference="94"),
                              dict(key="cdli:53932", designation="Fs Foster (pp. 185-202)",
                                   type="citation", reference="190")), 1)])
        self.put("history", [
            dict(source_id="P000001", publications=[dict(type="published_collation", designation="MVN 12, 94")]),
            dict(source_id="P000003", publications=[dict(type="citation", designation="Fs Foster 190",
                                                         series="Fs Foster", reference="190")])])
        self.put("relations_ast_bdtns", [
            dict(source_id="P000002", publications=[cited("OrAnt 13 209")])])
        self.put("bdtns_works", [
            dict(key="bdtns:B006256", citation="Notizia, P., “Collations”, "
                 "Nouvelles Assyriologiques Brèves et Utilitaires 2011:50"),
            dict(key="bdtns:B005654", citation="Nouvelles Assyriologiques Brèves et Utilitaires 2000:010, 030")])
        self.put("bdtns", [dict(source_id="P000003", publications=[dict(
            key="bdtns:B006256", designation="NABU 2011: 50", abbreviation="NABU 2011",
            key_basis="author, journal and article number, year", reference="50", type="collation")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for key, label, query, expected in (
                    ("cdli:23579", "MVN 12", "no. 94", ["P000002"]),
                    ("cdli:23579", "MVN 12", "p. 94", ["P000001"]),
                    ("cdli:53932", "cdli:53932", "p. 190", ["P000003"]),
                    ("cdli:53932", "cdli:53932", "no. 190", []),
                    ("bdtns:B001203", "B001203", "no. 209", []),
                    ("bdtns:B001203", "B001203", "p. 209", ["P000002"]),
                    ("bdtns:B006256", "B006256", "no. 50", ["P000003"]),
                    ("bdtns:B006256", "B006256", "p. 50", [])):
                with self.subTest(key=key, query=query):
                    self.assertEqual(c.work_tablets(key, reference=query), expected)
                    self.assertEqual(c.work(key, reference=query)["tablets"], expected)
                    self.assertEqual([x["source_id"] for x in c.find(f"{label} {query}")], expected)
            self.assertEqual(c.resolve_work("NABU 2011:50"), "bdtns:B006256")
            self.assertFalse(c.find_work("NABU 2000:010"))
            self.assertEqual(c.work_tablets("bdtns:B001203", reference="209"), ["P000002"])
            collation, = [item for item in c.entry("P000001")["publications"]
                          if item["type"] == "published_collation"]
            self.assertEqual(collation["reference"], "94")
            self.assertEqual(collation["locator"], {"page": "94"})

    def test_no_false_singleton_or_bis_substitution(self):
        self.put("cdli_works", [dict(key="cdli:11", designation="Nisaba 22"),
                                dict(key="cdli:12", designation="FT 1")])
        self.put("references", [
            dict(source_id="P000001", publications=[dict(key="cdli:11", reference="Table 4"),
                                                    dict(key="cdli:12", reference="pl. 70 bis, 2c")]),
            dict(source_id="P000003", publications=[dict(key="cdli:11", reference="p. 38, Table 4, ABTR 9"),
                                                    dict(key="cdli:12", reference="p. 86, pl. 70, fig. 3d")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            with self.assertRaises(ValueError):
                c.resolve("Nisaba 22 Table 4")
            self.assertEqual(c.work_tablets("cdli:11", reference="Table 4"), ["P000001", "P000003"])
            self.assertEqual(c.resolve("FT 1 pl. 70"), "P000003")
            self.assertEqual(c.resolve("FT 1 pl. 70 bis"), "P000001")
