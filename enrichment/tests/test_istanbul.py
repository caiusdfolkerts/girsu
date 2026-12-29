"""Reproduce the collation totals and exercise boundaries and ambiguous numbers."""
import unittest
from collections import Counter

from enrichment.acquire import istanbul as itt
from enrichment.acquire import istanbul_catalogue as source
from enrichment.acquire import istanbul_editions as editions
from enrichment.acquire import istanbul_maps as maps
from enrichment.acquire import istanbul_reviews as reviews
from enrichment.common import ROOT, encode, read


def sample(museum, number, *, pid=123, collection=326, publication=17906, extra=()):
    return {
        "id": pid, "museum_no": museum,
        "collections": [{"collection_id": collection}],
        "publications": [{"publication_id": publication, "exact_reference": str(number)}, *extra],
    }


class Collation(unittest.TestCase):
    def setUp(self):
        self.items = source.entries()

    def test_inventory_and_count_discrepancies(self):
        first = {n: item for n, item in self.items.items() if item["part"] == "II/1"}
        self.assertEqual(list(first), list(range(617, 1039)))
        self.assertEqual(sum("dimensions" in it for it in first.values()), 367)
        self.assertEqual({n for n, it in first.items() if "transfer" in it}, source.LOUVRE)
        lost = {n for n, it in first.items() if "missing at inventory" in it.get("reported_condition", ())}
        destroyed = {n for n, it in first.items() if "destroyed by humidity" in it.get("reported_condition", ())}
        self.assertEqual(destroyed, source.DESTROYED)
        self.assertEqual(len(lost), 21)
        self.assertEqual(lost - source.MISSING, {816, 854, 898, 1026})
        self.assertEqual(source.MISSING - lost, {1025})

    def test_units_and_axes(self):
        def dim(n):
            return self.items[n]["dimensions"]
        self.assertEqual(dim(725)["width_mm"], 280)
        self.assertEqual(dim(725)["reported_unit"], "cm")
        self.assertNotIn("height_mm", dim(725))
        self.assertEqual(dim(732)["width_mm"], 195)
        self.assertEqual(dim(732)["height_mm"], 200)
        self.assertEqual(dim(873)["maximum_thickness_mm"], 55)
        self.assertEqual(dim(992)["section_height_mm"], 43)
        self.assertEqual(dim(1037)["diameter_mm"], 73)
        self.assertEqual(dim(1037)["height_mm"], 100)
        self.assertEqual(dim(619)["first_dimension_mm"], 165)
        self.assertNotIn("height_mm", dim(619))
        self.assertEqual(dim(620)["width_mm"], 155)
        self.assertEqual(dim(618)["second_dimension_mm"], 140)
        self.assertNotIn("width_mm", dim(618))
        self.assertEqual(self.items[618]["measurement_page"], "6")
        self.assertEqual(dim(3160)["measured_part"], "fragment")
        self.assertEqual(dim(3160)["catalogue_year"], "1911")
        self.assertEqual(dim(1426)["first_dimension_mm"], 54)
        self.assertNotIn("dimensions", self.items[840])

    def test_index_and_cross_references(self):
        self.assertEqual(len(source.LEGENDS.splitlines()), 59)
        self.assertEqual(sum("seal_index" in it for it in self.items.values()), 64)
        self.assertEqual(sum("seal_described" in it for it in self.items.values()), 65)
        self.assertNotIn("seal_described", self.items[709])
        self.assertEqual(len(self.items[951]["seal_index"]), 3)
        self.assertEqual(len(self.items[998]["seal_index"]), 3)
        self.assertEqual(self.items[977]["seal_count"], 2)
        self.assertEqual(self.items[840]["same_seal_as"], "839")
        self.assertNotIn("same_seal_as", self.items[842])
        self.assertEqual(self.items[941]["alternative_number"], "724bis")
        self.assertNotIn("alternative_number", self.items[724])
        self.assertIn("/n70/", self.items[617]["seal_index"][0]["url"])
        self.assertEqual(self.items[733]["earlier_reference"], "Thureau-Dangin, RTC 295")
        self.assertEqual(self.items[1022]["same_tablet_fragment_as"], "1021")
        self.assertEqual(self.items[734]["comparable_text"], "892")

    def test_subjects_and_group_scope(self):
        labels = [(n, v) for n, it in self.items.items()
                  for tags in it.get("subject_index", {}).values() for v in tags]
        self.assertEqual(len(labels), 611)
        self.assertEqual(len({n for n, tag in labels}), 335)
        self.assertEqual(sum(tag.get("status") == "candidate" for n, tag in labels), 10)
        self.assertEqual(self.items[810]["form"], "basket label")
        self.assertNotIn("basket_index_note", self.items[810])
        self.assertEqual(self.items[860]["form"], "case-tablet")
        label = next(t for t in self.items[860]["subject_index"]["64"] if t["category"] == "document")
        self.assertEqual(label["status"], "candidate")
        self.assertEqual(self.items[704]["basket_index_note"]["scope"], "group")
        self.assertIn("burnt", self.items[704]["basket_label_note"])
        self.assertNotIn("burnt", self.items[651]["basket_label_note"])
        self.assertEqual(sum("seal_mention" in it for it in self.items.values()), 35)
        self.assertEqual(self.items[702]["seal_mention"]["on_behalf_of"], "Ur-gar")
        self.assertNotIn("seal_described", self.items[702])
        self.assertNotEqual(self.items[755]["seal_mention"]["names_or_offices"][0],
                            self.items[755]["seal_index"][0]["name"])
        self.assertNotIn("on_behalf_of", self.items[755]["seal_mention"])

    def test_runs_and_exclusions(self):
        for n in (0, 1039, 1107, 4343, 4707, 4714, 4744):
            self.assertIsNone(itt.inventory_history(n), n)
        self.assertIn("Rifat", itt.inventory_history(257)["consignment"])
        self.assertIn("Youssouf", itt.inventory_history(258)["consignment"])
        self.assertNotIn("campaign_year", itt.inventory_history(616))
        self.assertNotIn("campaign_year", itt.inventory_history(2366))
        self.assertEqual(itt.inventory_history(1426)["campaign_year"], "1895")
        self.assertEqual(itt.inventory_history(4713)["campaign_year"], "1894")
        self.assertEqual(itt.group_classification(3447)["form"], "envelope fragment")
        self.assertEqual(itt.group_classification(3477)["form"], "case-tablet")
        self.assertEqual(itt.group_classification(3478)["form"], "triangular bulla")
        self.assertEqual(itt.group_classification(3482)["status"], "candidate")
        self.assertTrue({3820, 3921, 4198, 4267} <= source.SEALS)
        self.assertFalse({3819, 3922, 4197, 4268} & source.SEALS)


class IstanbulLinks(unittest.TestCase):
    def test_inventory_syntax(self):
        self.assertEqual(list(itt.l_numbers("Ist L 01021+ 01022")), ["01021", "01022"])
        self.assertEqual(list(itt.l_numbers("Ist L 00866 & MAH 16278")), ["00866"])
        self.assertEqual(list(itt.l_numbers("Ist L 00244 + Ist L 00112 + L00243 + Ist L 00562 + P 00921")),
                         ["00244", "00112", "00243", "00562"])
        self.assertEqual(list(itt.l_numbers("Ist L 00617 + P 00921 + 00002")), ["00617"])
        for label in ("Ist L 03912bis", "Ist L 00042 ?", "Ist O 1107", "MIO 00617", "Ist L — ?", None):
            self.assertEqual(list(itt.l_numbers(label)), [], label)

    def test_scope_and_wrong_series(self):
        records = [
            sample("Ist L 00617", 617), sample("Ist L 00619", 619, pid=124, collection=279),
            sample("Ist L 02732", 2732, pid=125), sample("Ist L 03912bis", 3912, pid=126),
            sample("Ist L 03912", 3912, pid=127),
        ]
        rows = list(itt.build(records))
        self.assertEqual([r["source_id"] for r in rows], ["P000123", "P000125", "P000127"])
        first, seal, disputed = rows
        self.assertEqual(first["status"], "confirmed")
        self.assertEqual(first["object"]["dimensions"]["height_mm"], 123)
        self.assertEqual(seal["details"]["scope"], "inventory_range")
        self.assertIn("seal_report", seal["details"]["components"][0])
        self.assertNotIn("object", seal)
        self.assertEqual(disputed["status"], "candidate")

    def test_duplicate_and_joined(self):
        group = [sample("Ist L 00617", 617), sample("Ist L 00617", 617, pid=124)]
        self.assertTrue(all(r["status"] == "candidate" and "object" not in r for r in itt.build(group)))
        row, = itt.build([sample("Ist L 01021+ 01022", "1021 + 1022")])
        self.assertNotIn("object", row)
        self.assertEqual(row["details"]["scope"], "component")
        parts = row["details"]["components"]
        self.assertEqual([c["entry"]["dimensions"]["height_mm"] for c in parts], [100, 170])
        self.assertEqual([c["cdli_inventory_digits"] for c in parts], ["01021", "01022"])

    def test_conflict_and_bibliography(self):
        row, = itt.build([sample("Ist L 01004", 1004)])
        self.assertEqual(row["status"], "candidate")
        self.assertNotIn("object", row)
        first = row["details"]["components"][0]
        self.assertEqual(first["inventory_history"]["campaign_year"], "1894")
        self.assertEqual(first["appendix"]["campaign_year"], "1895")
        self.assertIn("/n64/", first["appendix"]["url"])
        self.assertIn("fish", first["appendix"]["subject_gloss"])
        self.assertIn("donkey", first["entry"]["subject_gloss"])
        r = sample("AO —", 759, pid=128442, collection=1)
        self.assertEqual(list(itt.build([r])), [])
        r["publications"].append({"publication_id": itt.RTC_ID, "exact_reference": "289"})
        link, = itt.build([r])
        self.assertEqual(link["details"]["scope"], "bibliographic_cross_reference")
        self.assertNotIn("object", link)

    def test_no_inventory_imputation(self):
        gap = sample("Ist —", 3304, pid=200642, publication=itt.TCTI_2)
        row, = itt.build([gap])
        self.assertEqual(row["status"], "candidate")
        self.assertNotIn("cdli_inventory_digits", row["details"]["components"][0])
        regular = sample("Ist L 03304", 3304)
        only, = itt.build([gap, regular])
        self.assertEqual(only["source_id"], "P000123")

    def test_publication_id_conflict(self):
        r = sample("Ist L 00617", 617)
        r["publications"][0]["publication"] = {"id": 123}
        with self.assertRaises(ValueError):
            list(itt.build([r]))

    def test_unique_comparisons(self):
        a = sample("Ist L 00840", 840)
        b = sample("Ist L 00839", 839, pid=124)
        c = sample("Ist L 00839", 839, pid=125)
        rows = list(itt.build([a, b]))
        self.assertEqual(rows[0]["relations"][0]["target"], "P000124")
        self.assertNotIn("relations", rows[1])
        self.assertFalse(any("relations" in row for row in itt.build([a, b, c])))
        self.assertFalse(any("relations" in row for row in itt.build([a])))
        b["publications"].clear()
        self.assertFalse(any("relations" in row for row in itt.build([a, b])))

    def test_release(self):
        data = ROOT / "evidence/istanbul_itt.jsonl.gz"
        rows = list(read(data))
        ids = [r["source_id"] for r in rows]
        self.assertEqual(ids, sorted(set(ids)))
        self.assertEqual(len(ids), 1915)
        self.assertEqual(Counter(r["status"] for r in rows), {"confirmed": 396, "asserted": 1493, "candidate": 26})
        self.assertEqual(sum("dimensions" in r.get("object", {}) for r in rows), 347)
        components = [c for r in rows for c in r["details"].get("components", ())]
        self.assertEqual(sum("dimensions" in c.get("entry", {}) for c in components), 21)
        self.assertEqual(sum("seal_report" in c for c in components), 222)
        self.assertEqual(sum("appendix" in c for c in components), 9)
        self.assertFalse(any("object" in r and r["status"] == "candidate" for r in rows))
        rels = [(r["source_id"], rel) for r in rows for rel in r.get("relations", ())]
        self.assertEqual(Counter(rel["kind"] for pid, rel in rels),
                         {"itt_same_seal": 3, "itt_textual_parallel": 4, "itt_comparison": 10})
        self.assertTrue(all(not rel["identity_merge"] and pid != rel["target"] for pid, rel in rels))
        self.assertIn(("P110710", "P110709"), [(pid, r["target"]) for pid, r in rels])
        for row in rows:
            self.assertNotIn(b'"atf"', encode(row))

    def test_conflicting_numbers_and_joins(self):
        records = {r["source_id"]: r for r in read(ROOT / "evidence/istanbul_itt.jsonl.gz")}
        for pid in ("P110631", "P110661", "P110662", "P110755", "P110769", "P110851"):
            record = records[pid]
            self.assertEqual(record["status"], "candidate")
            self.assertNotIn("object", record)
            self.assertIn("dimensions", record["details"]["components"][0]["entry"])
            self.assertIn("number_discrepancy", {x["kind"] for x in record["issues"]})
        self.assertNotIn("relations", records["P110661"])
        join = records["P110694"]
        self.assertEqual(join["details"]["scope"], "component")
        self.assertEqual(join["details"]["tcti_1_reference"], "824 (+ L. 27774)")
        self.assertNotIn("object", join)
        self.assertEqual(join["details"]["components"][0]["entry"]["dimensions"]["measured_part"], "fragment")
        self.assertIn("seal_reading", {x["kind"] for x in records["P110710"]["issues"]})


class EditionContexts(unittest.TestCase):
    def test_inventory_and_composites(self):
        labels = editions.inventory_tokens("Ist L 07814a")
        self.assertEqual(editions.compare_inventory("7814a", labels), "agreement")
        self.assertEqual(editions.compare_inventory("7814b", labels), "disagreement")
        self.assertEqual(editions.compare_inventory("7814", labels), "disagreement")
        self.assertEqual(editions.inventory_tokens("Ist L 07814bis"), [])
        self.assertEqual(editions.compare_inventory("7211", ["04284", "07211"]), "component")
        self.assertEqual(editions.compare_inventory("7211+", ["07211"]), "component")
        self.assertEqual(editions.compare_inventory("7238+7517", ["07238", "07517"]), "composite")
        self.assertEqual(editions.compare_inventory("7238+7238", ["07238", "07517"]), "disagreement")
        self.assertEqual(editions.compare_inventory("090XX", []), "non_numeric")

    def test_secondary_status_and_boundaries(self):
        a = sample("Ist L 07474", 7474, publication=editions.ITT_IV,
                   extra=[{"publication_id": editions.MVN_6, "exact_reference": "450 & 451 ?"}])
        row, = editions.build([a])
        self.assertEqual(row["status"], "asserted")
        primary, secondary = row["details"]["editions"]
        self.assertEqual(primary["edition_history"]["campaign_years_in_title"], ["1898", "1900"])
        self.assertEqual(secondary["status"], "candidate")
        self.assertEqual(secondary["inventory_digits_in_range"], ["07474"])
        for n in (9250, 9325, 9389, 9473):
            self.assertIsNone(editions.edition(editions.ITT_V, str(n), [str(n)], []))
        for n in (9251, 9324, 9390, 9472):
            entry, issues = editions.edition(editions.ITT_V, str(n), [str(n)], [])
            self.assertEqual(issues[0]["kind"], "period_difference")
            self.assertEqual(entry["status"], "candidate")

    def test_designation_only(self):
        a = sample("Ist L 06001", "06001", publication=18242)
        self.assertEqual(list(editions.build([a])), [])
        a["designation"] = "TCTI 3, 06001"
        row, = editions.build([a])
        self.assertEqual(row["status"], "candidate")
        context, = row["details"]["editions"]
        self.assertEqual(context["cdli_designation"], "TCTI 3, 06001")
        self.assertNotIn("cdli_publication_id", context)
        self.assertNotIn("year", context)
        self.assertNotIn("object", row)

    def test_release(self):
        rows = list(read(ROOT / "evidence/istanbul_editions.jsonl.gz"))
        ids = [r["source_id"] for r in rows]
        self.assertEqual(ids, sorted(set(ids)))
        self.assertEqual(len(ids), 2870)
        self.assertEqual(Counter(r["status"] for r in rows), {"asserted": 2754, "candidate": 116})
        self.assertTrue(all(r["details"]["scope"] == "edition" and "object" not in r for r in rows))
        evidence = [it for r in rows for it in r["details"]["editions"]]
        self.assertEqual(Counter(it["designation"] for it in evidence),
                         {"ITT 4": 831, "MVN 6": 403, "MVN 7": 427, "ITT 5": 7,
                          "TÉL": 333, "TCTI 3": 1607, "TCTI 1": 91, "TCTI 2": 5,
                          "OrAnt 15, pp. 1–9": 1})
        vase, = [r for r in rows if r["source_id"] == "P513686"]
        self.assertEqual(vase["status"], "candidate")
        self.assertEqual(vase["issues"][0]["kind"], "period_difference")
        self.assertEqual(vase["details"]["editions"][0]["cdli_reference"], "p. 9 ES 5295")
        self.assertNotIn("resources", vase)
        self.assertEqual(sum(it.get("has_numeric_cdli_inventory") is False for it in evidence), 315)
        self.assertEqual(sum("cdli_title_publication_ids" in it for it in evidence), 5)
        self.assertEqual(sum(it.get("basis") == "artifact designation only" for it in evidence), 94)
        self.assertEqual(sum(it.get("cdli_publication_id") == editions.TCTI_3 for it in evidence), 1508)
        self.assertEqual({r["source_id"] for r in rows
                          if any(p["kind"] == "edition_inventory" for p in r.get("issues", ()))},
                         {"P110851", "P114660", "P115087", "P115225"})
        self.assertFalse(any("campaign_year" in it["edition_history"] for it in evidence))

    def test_tcti_sections(self):
        rows = list(read(ROOT / "evidence/istanbul_editions.jsonl.gz"))
        item = [v for r in rows for v in r["details"]["editions"] if v["designation"] in ("TCTI 1", "TCTI 2")]
        self.assertEqual(Counter(v["edition_history"].get("section") for v in item),
                         {"texts and collations": 63, "hand copies": 6, "photographs": 19, None: 8})
        contexts = {r["source_id"]: r["details"]["editions"] for r in rows}
        self.assertEqual(contexts["P110488"][0]["cdli_roles"], ["citation", "collation"])
        self.assertEqual(contexts["P110600"][0]["status"], "candidate")
        self.assertEqual(contexts["P110634"][0]["edition_history"]["face"], "obverse")
        self.assertEqual(contexts["P114662"][-1]["edition_history"]["outside_section_range"], ["7211"])
        self.assertEqual(contexts["P110780"][0]["edition_history"]["reference_vs_inventory"], "disagreement")
        x = sample("Ist L 02751", "2751", publication=itt.TCTI_2)
        self.assertFalse(list(editions.build([x])))
        x["publications"][0]["exact_reference"] = "p. 31"
        with self.assertRaises(ValueError):
            list(editions.build([x]))


class IstanbulStudies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = list(read(ROOT / "evidence/istanbul_studies.jsonl.gz"))
        cls.rows = {r["source_id"]: r for r in rows}
        cls.items = [d for r in rows for d in r["details"]["studies"]]

    def test_release(self):
        self.assertEqual(len(self.rows), 108)
        self.assertEqual(list(self.rows), sorted(self.rows))
        self.assertEqual(Counter(r["status"] for r in self.rows.values()),
                         {"confirmed": 35, "asserted": 71, "candidate": 2})
        self.assertEqual(len(self.items), 110)
        self.assertEqual(sum("subject_in_1903" in it for it in self.items), 53)
        self.assertEqual(sum("group_history" in it for it in self.items), 54)
        self.assertEqual(sum("related_copying_report" in it for it in self.items), 53)
        self.assertEqual(sum("erratum" in it for it in self.items), 12)
        self.assertEqual(sum("source_of_reading" in it for it in self.items), 5)
        self.assertEqual(sum("seal_in_study" in it for it in self.items), 4)
        self.assertEqual(sum("addressee_in_edition" in it for it in self.items), 17)
        self.assertEqual(sum("seal_report" in it for it in self.items), 2)
        resources = [x for r in self.rows.values() for x in r.get("resources", ())]
        self.assertEqual(Counter(x["kind"] for x in resources), {"transliteration": 18, "translation": 18})
        self.assertFalse(any("object" in r or b'"atf"' in encode(r) for r in self.rows.values()))

    def test_copying_and_component_scope(self):
        one, = self.rows["P133652"]["details"]["studies"]
        self.assertNotIn("subject_in_1903", one)
        self.assertEqual(one["group_history"]["month_of_copying"], "1900-09")
        self.assertEqual(one["related_copying_report"]["months"], ["1900-07", "1900-08"])
        cch, later = self.rows["P133720"]["details"]["studies"]
        self.assertEqual(cch["scope"], "column reference")
        self.assertEqual(later["locator"], "p. 3 n. 9")
        second, = self.rows["P200606"]["details"]["studies"]
        self.assertEqual(second["part"], "II")
        self.assertNotIn("group_history", second)
        only, = self.rows["P107537"]["details"]["studies"]
        account = only["account_in_1903"]
        self.assertEqual(account["sheepskins_total"], sum(account["sheepskins_by_place"].values()))

    def test_conflicting_references(self):
        for pid in ("P133516", "P133608"):
            row = self.rows[pid]
            self.assertEqual(row["status"], "candidate")
            reading, = row["details"]["studies"]
            self.assertEqual(reading["cdli_reference"], "09")
            self.assertNotIn("subject_in_1903", reading)
            self.assertNotIn("group_history", reading)
        reading, = self.rows["P133651"]["details"]["studies"]
        self.assertEqual(reading["cdli_reference"], "009")
        self.assertIn("Nin-ana", reading["subject_in_1903"])
        self.assertEqual(reading["status"], "asserted")

    def test_letters(self):
        start, translation = self.rows["P332307"]["resources"]
        self.assertTrue(start["url"].endswith("page=5"))
        self.assertTrue(translation["url"].endswith("page=6"))
        self.assertEqual(translation["language"], "tr")
        self.assertEqual(self.rows["P332313"]["issues"][0]["kind"], "reverse_description")
        self.assertNotIn("addressee_in_edition", self.rows["P332322"]["details"]["studies"][0])
        from enrichment.acquire import istanbul_studies as studies
        for wrong in ("Ist L 09013 + 09014", "Ist L 09014", "Ist O 09013"):
            row, = studies.build([sample(wrong, "p. 261 3", publication=studies.YILDIZ)])
            self.assertEqual(row["status"], "candidate")
        self.assertFalse(list(studies.build([sample("Ist L 09013", 3, publication=123456)])))
        with self.assertRaises(ValueError):
            list(studies.build([sample("Ist —", 18, publication=studies.COMPTABILITE)]))


class PublishedPlans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = list(read(ROOT / "evidence/istanbul_maps.jsonl.gz"))
        cls.rows = {r["source_id"]: r for r in rows}

    def test_release_and_scope(self):
        self.assertEqual(list(self.rows), sorted(maps.MATCH))
        for pid in maps.COPIES:
            row = self.rows[pid]
            self.assertNotIn("object", row)
            self.assertEqual(row["details"]["scope"], "layout in hand copy")
            self.assertIn("reverse", row["details"])
        self.assertEqual(self.rows["P111941"]["details"]["inventory_in_study"], "HSM 1659")
        # Wengler 32 is a different field plan from Quillien's Wengler 36.
        self.assertFalse(list(maps.build([sample("AOFU Wengler 32", 32, pid=124820)])))

    def test_rtc_416(self):
        row = self.rows["P128569"]
        dim = row["object"]["dimensions"]
        self.assertEqual((dim["first_dimension_mm"], dim["second_dimension_mm"]), (127, 108))
        self.assertNotIn("height_mm", dim)
        self.assertEqual(dim["reported_values"], ["0.127", "0.108"])
        self.assertNotIn("provenience", row["object"])
        self.assertNotIn("campaign_year", row["details"]["catalogue"])
        self.assertEqual(row["details"]["catalogue"]["excluded_excavator"], "Ernest de Sarzec")
        readings = row["details"]["quillien"]["reverse"]
        self.assertEqual(readings["year_options"], ["Šulgi 42", "Amar-Sîn 6"])
        self.assertEqual(readings["land_areas_by_line"]["5"]["total"],
                         row["details"]["wheat"]["land_areas_on_page_54"]["total"])
        self.assertEqual([x["kind"] for x in row["resources"]],
                         ["hand_copy", "drawing", "transliteration", "translation", "drawing", "drawing"])
        self.assertEqual(row["resources"][3]["language"], "fr")
        self.assertTrue(row["resources"][3]["url"].endswith("page=14"))
        self.assertEqual(row["publications"][0]["reference"], "p. 7, no. 1107")

    def test_match_guard(self):
        for record in (
            sample("Ist L 01107", "416", pid=128569, publication=itt.RTC_ID),
            sample("Ist O 1107", "416", pid=128569, publication=itt.RTC_ID),
            sample("Ist L 01038", 1038, pid=110907, collection=17),
            sample("Ist L 06530", 6604, pid=143155, publication=maps.ITT_III),
        ):
            with self.assertRaises(ValueError):
                list(maps.build([record]))


class IstanbulReviews(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows = list(read(ROOT / "evidence/istanbul_reviews.jsonl.gz"))
        cls.rows = {r["source_id"]: r for r in rows}
        cls.notes = [n for r in rows for n in r["details"]["observations"]]

    def test_release(self):
        self.assertEqual(len(self.rows), 97)
        self.assertEqual(len(self.notes), 101)
        self.assertEqual(list(self.rows), sorted(self.rows))
        self.assertEqual(Counter(r["publications"][0]["key"] for r in self.rows.values()),
                         {reviews.ZA_KEY: 70, reviews.JAOS_KEY: 27})
        self.assertEqual({pid for pid, row in self.rows.items() if row["status"] == "candidate"},
                         {"P110768", "P110874"})
        self.assertFalse(any("object" in r or "relations" in r for r in self.rows.values()))
        self.assertEqual(sum("parallel_in_review" in n for n in self.notes), 7)
        self.assertEqual(sum("supplement to" in n["scope"] for n in self.notes), 12)

    def test_corrected_numbers(self):
        concordance, = self.rows["P110661"]["details"]["observations"]
        self.assertEqual(concordance["parallel_in_review"], "RT 18 66b")
        self.assertEqual(concordance["reference_in_review"], "ITT II/1 761 = TCTI 1 791")
        self.assertTrue(concordance["url"].endswith("page=7"))
        for r in self.rows.values():
            pub = r["publications"][0]
            if pub["key"] == reviews.ZA_KEY:
                self.assertEqual(pub["url"], r["url"])
                self.assertTrue(pub["url"].startswith(reviews.ZA))
        for r in read(ROOT / "evidence/museums_tcti_review.jsonl.gz"):
            self.assertEqual(r["url"], reviews.ZA + "6")
            self.assertEqual(r["url"], self.rows[r["source_id"]]["publications"][0]["url"])
        self.assertNotIn("parallel_in_review", self.rows["P110631"]["details"]["observations"][0])
        self.assertEqual(self.rows["P133553"]["publications"][-1]["reference"], "9667")
        self.assertEqual(self.rows["P132815"]["publications"][-1]["key"], "bdtns:B000765")
        self.assertEqual(self.rows["P211386"]["resources"][1]["language"], "en")
        self.assertTrue(all("inside" in self.rows[pid]["details"]["observations"][-1]["note"]
                            for pid in ("P110821", "P110822", "P110824")))
        with self.assertRaises(ValueError):
            list(reviews.build([sample("Ist L 00761", 791, publication=itt.TCTI_1)]))


class IstanbulNeumann(unittest.TestCase):
    def test_textual_duplicate(self):
        from enrichment.acquire import istanbul_neumann as study
        rows = list(read(ROOT / "evidence/istanbul_neumann.jsonl.gz"))
        self.assertEqual(len(rows), 14)
        self.assertEqual(sum(len(r["publications"]) for r in rows), 16)
        self.assertEqual([r["source_id"] for r in rows], sorted(set(r["source_id"] for r in rows)))
        self.assertEqual(Counter(r["status"] for r in rows), {"confirmed": 2, "asserted": 12})
        pairs = [(r["source_id"], rel["target"]) for r in rows for rel in r.get("relations", ())]
        self.assertEqual(pairs, [("P142552", "P500221"), ("P500221", "P142552")])
        self.assertTrue(all("object" not in r and b'"atf"' not in encode(r) for r in rows))
        for r in rows:
            if "relations" not in r:
                continue
            self.assertEqual(r["relations"][0]["kind"], "textual_duplicate")
            self.assertEqual(r["relations"][0]["status"], "asserted")
            self.assertEqual([p["page"] for p in r["publications"]], [132, 134])
            self.assertEqual([p["footnote"] for p in r["publications"]], [9, 18])
            self.assertTrue(r["publications"][1]["url"].endswith("#page=4"))
        authorities = study.check_authorities(ROOT / "evidence")
        self.assertEqual(len(authorities), 9)
        records = [sample(m, ref, pid=i, publication=pub) for i, m, pub, ref, *_ in study.CASES]
        self.assertEqual(list(study.build(records, authorities)), rows)
        records[-1]["museum_no"] = "Ist L 11004"
        with self.assertRaises(ValueError):
            list(study.build(records, authorities))


class SuterSeals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_suter.jsonl.gz")}

    def test_composite_scope(self):
        rows = list(self.rows.values())
        self.assertEqual(len(rows), 35)
        self.assertEqual(list(self.rows), sorted(self.rows))
        self.assertEqual(sum(len(x["publications"]) for x in rows), 48)
        self.assertEqual(Counter(x["status"] for x in rows), {"confirmed": 21, "asserted": 13, "candidate": 1})
        carriers = [x for x in rows if x["details"]["scope"] == "seal_impression"]
        self.assertEqual(sorted(r["publications"][0]["number"] for r in carriers), list(range(1, 21)))
        links = [rel for x in carriers for rel in x["relations"]]
        self.assertEqual(Counter(y["status"] for y in links), {"asserted": 7, "candidate": 14})
        self.assertEqual(sum("cdli_impression_link" in y for y in links), 20)
        self.assertTrue(all(not y["identity_merge"] for y in links))
        self.assertEqual({y["target"] for y in links}, {"P455786", "P455787", "P455790"})
        self.assertNotIn("P274437", self.rows)
        self.assertEqual(self.rows["P331062"]["relations"][0]["target"], "P455786")
        self.assertTrue(all("resources" not in x and "object" not in x for x in rows))

    def test_alternatives_and_mentions(self):
        primary, alternative = self.rows["P133068"]["relations"]
        self.assertEqual((primary["target"], alternative["target"]), ("P455786", "P455787"))
        self.assertEqual((primary["status"], alternative["status"]), ("candidate", "candidate"))
        self.assertTrue(primary["cdli_impression_present"])
        self.assertFalse(alternative["cdli_impression_present"])
        self.assertNotIn("cdli_impression_link", alternative)
        self.assertEqual(self.rows["P340536"]["details"]["scope"], "seal_mention")
        self.assertNotIn("relations", self.rows["P340536"])
        self.assertEqual(self.rows["P133076"]["status"], "candidate")
        self.assertEqual(self.rows["P355941"]["details"]["attribution_status"], "candidate")
        self.assertIn("098144A", self.rows["P355941"]["details"]["supporting"]["designation"])
        self.assertEqual(self.rows["P107348"]["publications"][-1]["reference"], "p. 313 n. 12")
        self.assertEqual(self.rows["P274411"]["publications"][-1]["reference"], "p. 315 n. 18")
        self.assertEqual(self.rows["P455790"]["publications"][1]["figure"], 1)

    def test_disagreeing_reverse_link(self):
        from enrichment.acquire import istanbul_suter as study
        carrier = dict(id=131122, seals=[dict(id=100, seal_no="S003080", seal={"id": 455790})])
        target = dict(impressions=[dict(id=101, artifact_id=131122)])
        with self.assertRaises(ValueError):
            list(study.carrier_relations(carrier, 1, "S1", {455790: target}))
        with self.assertRaises(ValueError):
            study.check_inputs([dict(id=274437, museum_no="Ist L 09935")])


class ComparativeCitations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {x["source_id"]: x for x in read(ROOT / "evidence/istanbul_citations.jsonl.gz")}

    def test_published_comparisons(self):
        self.assertEqual(len(self.rows), 22)
        self.assertEqual(list(self.rows), sorted(self.rows))
        citations = [p for r in self.rows.values() for p in r["publications"]]
        self.assertEqual(Counter(p["key"] for p in citations),
                         {"anabasis:12297": 12, "doi:10.1163/15692124-12341306": 12})
        self.assertEqual(sum(p.get("footnote") == 29 and p["page"] == 13 for p in citations), 11)
        self.assertTrue(all("object" not in r and "relations" not in r for r in self.rows.values()))
        same = self.rows["P108972"]
        self.assertEqual([p["cited"] for p in same["publications"]], ["DAS 234", "RA 62 p. 7 no. 9"])
        self.assertEqual(same["issues"][0]["kind"], "edition_overlap")
        self.assertEqual(self.rows["P109374"]["details"]["cdli_museum_no"], "AO 12993")
        self.assertIn("AO 12933", self.rows["P109374"]["publications"][0]["cited"])
        self.assertEqual(self.rows["P200447"]["issues"][0]["kind"], "commodity_difference")
        self.assertIn("#page=5", self.rows["P111714"]["url"])

    def test_seal_and_line_distinctions(self):
        from enrichment.acquire import istanbul_citations as study
        r = self.rows["P378170"]
        self.assertEqual(r["publications"][0]["cited_bdtns"], "064346")
        self.assertIn("father", r["publications"][0]["annotation"])
        self.assertIn("envelope", self.rows["P355936"]["details"]["checked_cdli_lines"])
        self.assertEqual(len(self.rows["P131395"]["publications"]), 2)
        self.assertEqual(self.rows["P145891"]["issues"][0]["kind"], "page_difference")
        self.assertEqual(study.aliases(ROOT / "evidence")[145891]["source"], "oracc")
        row = sample("Ist L 08215", 8215, pid=111714, publication=18567)
        row["inscription"] = {"atf": "different text"}
        with self.assertRaisesRegex(ValueError, "Line anchors"):
            study.crosscheck(row, row["museum_no"], 18567, "8215", None)
