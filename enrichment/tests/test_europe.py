"""Small, offline checks of the historical catalogues and master data links."""
import gzip
import hashlib
import io
import json
import unittest
from unittest.mock import patch

from enrichment.acquire import europe_bohl as bohl
from enrichment.acquire import europe_birmingham as birmingham
from enrichment.acquire import europe_budapest as budapest
from enrichment.acquire import europe_cambridge as cambridge
from enrichment.acquire import europe_checks as checks
from enrichment.acquire import europe_copenhagen as copenhagen
from enrichment.acquire import europe_cripps as cripps
from enrichment.acquire import europe_durham as durham
from enrichment.acquire import europe_fitzwilliam as fitzwilliam
from enrichment.acquire import europe_goskatalog as gos
from enrichment.acquire import europe_geneva as gen
from enrichment.acquire import europe_greco as greco
from enrichment.acquire import europe_groningen as groningen
from enrichment.acquire import europe_judge as judge
from enrichment.acquire import europe_leiden as leiden
from enrichment.acquire import europe_leipzig as leipzig
from enrichment.acquire import europe_lithuania as lithuania
from enrichment.acquire import europe_montserrat as montserrat
from enrichment.acquire import europe_molina as molina
from enrichment.acquire import europe_moscow as moscow
from enrichment.acquire import europe_notizia as notizia
from enrichment.acquire import europe_poland as poland
from enrichment.acquire import europe_rouen as rouen
from enrichment.acquire import europe_rylands as rylands
from enrichment.acquire import europe_scheil as scheil
from enrichment.acquire import europe_schoyen as schoyen
from enrichment.acquire import europe_studies as studies
from enrichment.acquire import europe_truro as truro
from enrichment.acquire import europe_yoshida as yoshida
from enrichment.common import ROOT, read


def rows(name):
    return list(read(ROOT / f"evidence/europe_{name}.jsonl.gz"))


class Goskatalog(unittest.TestCase):
    def test_institution_and_inventory_required(self):
        def inv(owner, token):
            return gos.inventory(dict(museum=dict(id=owner[0], code=owner[1]), invNumber=token))

        self.assertEqual(inv(gos.PUSHKIN, "I.2.б 1327"), (gos.PUSHKIN, 1327))
        self.assertEqual(inv(gos.HERMITAGE, "ДВ-4098"), (gos.HERMITAGE, 4098))
        self.assertIsNone(inv(gos.PUSHKIN, "I.2.а 1327"))
        self.assertIsNone(inv(gos.HERMITAGE, "I.2.б 1327"))
        self.assertIsNone(inv(gos.PUSHKIN, "ДВ-4098"))
        self.assertIsNone(inv((95, "110111"), "ДВ-4098"))
        self.assertIsNone(inv(gos.HERMITAGE, "ДВ-4098а"))

    def test_compounds_and_ambiguity(self):
        record = dict(id=212336, museum_no="Erm 19606 + Erm 19607", collections=[dict(collection_id=302)])
        targets = gos.targets([record])
        self.assertEqual(targets[gos.HERMITAGE, 19607], ("P212336", "Erm 19607", record["museum_no"]))
        self.assertEqual(gos.targets([dict(record, museum_no="Erm 19606 ?")]), {})
        self.assertEqual(gos.targets([dict(record, collections=[dict(collection_id=284)])]), {})
        with self.assertRaises(ValueError):
            gos.targets([record, dict(record, id=1, museum_no="Erm 019607")])

    def test_archive_digest_and_selection(self):
        record = dict(museum=dict(id=95, code="110287"), invNumber="ДВ-4098")
        raw = gzip.compress((json.dumps(record) + "\n").encode())
        archive = hashlib.sha256(raw).hexdigest(), len(raw), 1
        with patch.dict(gos.ARCHIVES, {6: archive}):
            self.assertEqual(gos.selected(io.BytesIO(raw), 6, {(gos.HERMITAGE, 4098)}), [record])
            self.assertEqual(gos.selected(io.BytesIO(raw), 6, {(gos.PUSHKIN, 4098)}), [])
        with self.assertRaises(ValueError):
            gos.selected(io.BytesIO(raw), 6, {})

    def test_checked_export(self):
        export = rows("goskatalog")
        gos.verify(export)
        self.assertEqual(export, sorted(export, key=lambda x: (x["source_id"], x["object"]["museum_no"])))
        self.assertTrue(all(x["object"].get("dimensions") and x["resources"][0]["status"] == "asserted"
                            for x in export))
        self.assertEqual(sum(r["object"].get("preservation") == "fragment" for r in export), 4)
        self.assertTrue(all("description" not in x["details"] for x in export))
        with self.assertRaises(ValueError):
            gos.verify(export[:-1] + export[:1])
        pair = [r for r in export if r["source_id"] == "P212336"]
        self.assertEqual([x["object"]["artifact_type"] for x in pair], ["tablet", "envelope"])
        self.assertTrue(all(x["details"]["scope"] == "component" for x in pair))
        by_id = {row["source_id"]: row for row in export}
        self.assertEqual(by_id["P121373"]["details"]["scope"], "component")
        self.assertEqual(by_id["P121373"]["details"]["cdli_inventory"], "Erm 04119")
        self.assertNotIn("relations", by_id["P121373"])
        self.assertEqual(by_id["P499361"]["object"]["preservation"], "Obverse damaged")
        self.assertEqual(by_id["P211867"]["details"]["columns"]["reverse_lines"], 4)
        self.assertEqual(by_id["P212267"]["details"]["catalogue_document_type"], "legal document")
        self.assertIn("1930", by_id["P143136"]["object"]["acquisition"])
        self.assertNotIn(by_id["P143136"]["details"]["gik_date"][:4], by_id["P143136"]["object"]["acquisition"])
        self.assertNotIn("provenience", by_id["P143136"]["object"])
        self.assertTrue(by_id["P212212"]["details"]["production_place"].endswith("(?)"))


class Leiden(unittest.TestCase):
    def test_reviewed_editions(self):
        editions = [leiden.edition_row(entry) for entry in leiden.ENTRIES]
        self.assertEqual(editions, rows("omro"))
        self.assertEqual(len(editions), 17)
        resources = [resource for row in editions for resource in row["resources"]]
        self.assertEqual(sum(len(x.get("figures", [])) for x in resources), 92)
        self.assertEqual(sum(x["kind"] == "translation" for x in resources), 17)
        self.assertEqual(sum(x["kind"] == "transliteration" for x in resources), 21)
        by_id = {r["source_id"]: r for r in editions}
        self.assertIn("+ ..", by_id["P124371"]["object"]["dimensions"])
        self.assertNotIn("provenience", by_id["P124370"]["object"])
        self.assertIn("ca.", by_id["P124380"]["object"]["dimensions"])
        self.assertIn("envelope", by_id["P124381"]["object"]["dimensions"])
        texts = [r for r in by_id["P124382"]["resources"] if r["kind"] == "transliteration"]
        self.assertEqual([r["scope"] for r in texts], ["envelope", "tablet"])
        self.assertTrue(texts[0]["url"].endswith("#page=12"))
        self.assertTrue(texts[1]["url"].endswith("#page=2"))
        self.assertEqual(by_id["P124393"]["issues"][0]["kind"], "caption_review")

    def test_article_id_and_reference_both_required(self):
        entry = leiden.ENTRIES[0]
        pub = dict(entity_id=entry.pid, publication_id=31750, publication=dict(id=31750, volume="56", year="1975"),
                   exact_reference="p. 8-9 7")
        row = dict(id=entry.pid, designation="OMRO 56, 07", museum_no="NMA —",
                   collections=[dict(collection_id=1004)], publications=[pub])
        leiden.check_target(entry, row)
        for changed in [dict(row, id=1), dict(row, designation="OMRO 56, 08"),
                        dict(row, publications=[dict(pub, exact_reference="p. 8 7")]),
                        dict(row, publications=[dict(pub, publication_id=31756)])]:
            with self.assertRaises(ValueError):
                leiden.check_target(entry, changed)

    def test_modern_catalogue_conflicts(self):
        museum = [leiden.museum_row(entry) for entry in leiden.ENTRIES]
        self.assertEqual(museum, rows("rmo"))
        self.assertEqual(len({r["object"]["museum_no"] for r in museum}), 17)
        images = [image for r in museum for image in r["resources"]]
        self.assertEqual((len(images), len({r["url"] for r in images})), (57, 55))
        self.assertEqual(sum(x["status"] == "candidate" for x in images), 4)
        self.assertTrue(any(x["url"].endswith("208016.TIFF") for x in images))
        self.assertEqual(sum(x["kind"] == "bibliography_review" for r in museum for x in r.get("issues", [])), 8)
        row = next(r for r in museum if r["source_id"] == "P124376")
        self.assertTrue(any(x["kind"] == "dimensions_review" for x in row["issues"]))
        self.assertIn("5,5", row["object"]["dimensions"])
        self.assertEqual(row["identifiers"][0]["value"], "37853")


class RussianStudies(unittest.TestCase):
    def test_citations_without_identifications(self):
        citations = rows("sologubova")
        self.assertEqual(len(citations), len(set(studies.CITED)))
        self.assertEqual(set(studies.CITED), {r["identifiers"][0]["value"] for r in citations})
        self.assertTrue(all(not {"object", "relations", "resources"}.intersection(r) for r in citations))
        self.assertTrue(all(r["publications"][0]["type"] == "discussion" for r in citations))

    def test_moscow_year_and_measurement_review(self):
        row, = rows("perlov")
        self.assertEqual(row["publications"][0]["year"], "1980")
        self.assertEqual(row["details"]["lines_per_side"], 15)
        self.assertEqual({i["kind"] for i in row["issues"]}, {"bibliography_review", "dimensions_review"})
        self.assertEqual({r["kind"] for r in row["resources"]}, {"transliteration", "translation"})


class OxfordEdition(unittest.TestCase):
    def test_partial_translation_and_uncertain_site(self):
        row, = rows("reid")
        self.assertEqual(row, studies.reid(dict(id=550474, museum_no="Ashm 2010-0050")))
        self.assertTrue(row["object"]["is_provenience_uncertain"])
        self.assertIn("only", row["resources"][1]["coverage"])
        with self.assertRaises(ValueError):
            studies.reid(dict(id=550474, museum_no="Ashm 2010-0051"))


class Veldhuis(unittest.TestCase):
    def test_inventory_and_photographs(self):
        holdings = {r["source_id"]: r for r in rows("groningen")}
        self.assertEqual(len(holdings), 6)
        self.assertEqual(holdings["P141935"]["object"]["dimensions"], "16.5 × 12.4 × 4 cm")
        self.assertEqual(holdings["P135693"]["identifiers"][1]["value"], "2267")
        self.assertEqual(holdings["P135693"]["details"]["berlin_exchange"], "24 June 1920")
        self.assertNotIn("P543774", holdings)
        self.assertNotIn("P543401", holdings)
        self.assertEqual(holdings["P141939"]["issues"][1]["kind"], "shared_inventory_review")
        self.assertEqual(holdings["P141939"], groningen.record(14, groningen.TABLETS[14]))
        photos = [p for h in holdings.values() for p in h.get("resources", []) if p["kind"] == "photo"]
        self.assertEqual(len(photos), 6)
        self.assertEqual(sum(r["scope"] == "envelope" for r in photos), 4)
        self.assertTrue(all(r["credit"] == groningen.CREDIT for r in photos))


class Bohl(unittest.TestCase):
    def test_historical_identifiers_are_distinct(self):
        x, z, y = rows("weidner")
        self.assertEqual((x["source_id"], x["identifiers"][0]["value"]), ("P100193", "P 351"))
        self.assertEqual((y["source_id"], y["identifiers"][0]["value"]), ("P134289", "P 310"))
        self.assertEqual(y["details"]["cdli_reference"], "78 P 31O")
        self.assertTrue(x["url"].endswith("#page=91"))
        self.assertTrue(y["url"].endswith("#page=90"))
        self.assertEqual(y["details"]["seal_labels_in_drawing"], ["obverse", "reverse"])
        self.assertEqual([r["face"] for r in x["resources"]], ["obverse", "reverse"])
        self.assertEqual(y, bohl.weidner_row(134289, bohl.PLATES[134289]))
        self.assertEqual(z["identifiers"][0]["value"], "P. 284")
        self.assertNotIn("museum_no", z["object"])
        self.assertEqual(z["resources"][-1]["language"], "de")
        self.assertTrue(z["resources"][-1]["url"].endswith("#page=5"))

    def test_custody_is_historical(self):
        row, = rows("melcom")
        self.assertEqual(row, bohl.leiden_row())
        self.assertEqual(row["issues"][0]["kind"], "custody_review")
        self.assertNotIn("collection", row["object"])
        self.assertEqual(row["details"]["location_source_date"], "2024-05")


class Notizia(unittest.TestCase):
    def test_bm_component_registration(self):
        resource = dict(external_resource_key="W_1895-1017-1034-a", external_resource_id=92,
                        external_resource=dict(abbrev="BM"), artifact_id=202317)
        pub = dict(entity_id=202317, publication_id=53560, publication=dict(id=53560),
                   exact_reference="263 no. 02\xa0", publication_type="primary")
        row = dict(id=202317, designation="SEL 34-36, 263 no. 02\xa0", museum_no="BM 020994",
                   collections=[dict(collection_id=868)], publications=[pub], external_resources=[resource])
        notizia.check_edition(row, 2, notizia.EDITIONS[2])
        for changed in [dict(row, external_resources=[dict(resource, external_resource_key="W_1895-1017-1034")]),
                        dict(row, publications=[dict(pub, exact_reference="263 no. 01")]),
                        dict(row, museum_no="BM 020994B")]:
            with self.assertRaises(ValueError):
                notizia.check_edition(changed, 2, notizia.EDITIONS[2])

    def test_table_and_edition_separate(self):
        editions = {r["source_id"]: r for r in rows("notizia")}
        cited = {r["source_id"]: r for r in rows("notizia_citations")}
        self.assertEqual((len(editions), len(cited), len(set(editions) & set(cited))), (11, 38, 0))
        self.assertEqual(editions["P381311"]["object"]["museum_no"], "BM 85421A")
        self.assertEqual(editions["P202317"]["object"]["dimensions"],
                         "49*×33*×18* mm (outer), 39×34×14* mm (tablet)")
        self.assertEqual(editions["P202317"]["details"]["ruling"], {"tablet": "ruled", "envelope": "unruled"})
        self.assertTrue(all(row["resources"][1]["language"] == "it" for row in editions.values()))
        self.assertTrue(all("resources" not in row for row in cited.values()))
        self.assertEqual(sum("asterisk" in row["details"] for row in cited.values()), 3)
        self.assertEqual(cited["P112405"]["details"]["seal_impression"], "envelope")
        self.assertEqual(cited["P114521"]["details"]["cdli_publication_role"], "history")
        self.assertEqual(cited["P101913"]["object"]["material"], "clay")


class Copenhagen(unittest.TestCase):
    def test_collection_and_item_different(self):
        context = rows("copenhagen_catalogue")
        self.assertEqual(len(context), 6)
        self.assertTrue(all(r["details"]["scope"] == "collection" and "object" not in r for r in context))
        self.assertEqual(sum("historical_holding" in r["details"] for r in context), 5)
        entry, = rows("copenhagen")
        self.assertEqual(entry, copenhagen.edition_row())
        self.assertEqual(entry["source_id"], "P332568")
        self.assertEqual(entry["object"]["dimensions"], "35 × 31 × 23 mm")
        self.assertIn("1981", entry["object"]["acquisition"])
        self.assertEqual(entry["details"]["inventory_range"], "15351–15375")
        self.assertTrue(entry["object"]["provenience"].endswith("(?)"))
        citations = rows("copenhagen_citations")
        self.assertEqual(len(citations), 8)
        seal, = [r for r in citations if r["details"]["comparison"] == "seal"]
        self.assertEqual(seal["source_id"], entry["relations"][0]["target"])
        self.assertFalse(any("object" in r or "resources" in r for r in citations))

    def test_cited_seal_check(self):
        ref = dict(publication_id=39298, publication=dict(id=39298), entity_id=133371,
                   exact_reference="4209", publication_type="primary")
        row = dict(id=133371, publications=[ref], seals=[dict(seal_no="S005009")])
        copenhagen.check_publication(row, 39298, "4209")
        with self.assertRaises(ValueError):
            copenhagen.check_publication(dict(row, seals=[]), 39298, "4209")


class Cambridge(unittest.TestCase):
    def test_axes_and_restoration(self):
        complete, broken = rows("cambridge")
        self.assertEqual(complete, cambridge.edition_row(480085))
        self.assertEqual(complete["details"]["measurement_order"], ["width", "height", "thickness"])
        self.assertEqual(complete["details"]["measurement_values"], ["30", "32", "13"])
        self.assertNotIn("relations", complete)
        self.assertEqual(broken["details"]["measurement_values"], ["88*", "52*", "23*"])
        self.assertIn("Reverse lost", broken["object"]["preservation"])
        self.assertEqual(broken["relations"][0]["target"], "P109950")
        self.assertEqual(sum(r["kind"] == "hand_copy" for r in broken["resources"]), 1)
        citations = rows("cambridge_citations")
        self.assertEqual(len(citations), 8)
        self.assertEqual(sum(r["details"]["compared_with"] == "P480086" for r in citations), 1)
        self.assertNotIn("P108822", {r["source_id"] for r in citations})


class Leipzig(unittest.TestCase):
    def test_inventory_and_catalogue(self):
        data = rows("leipzig")
        self.assertEqual(len(data), 12)
        self.assertEqual(data, [leipzig.catalogue(pid, item) for pid, item in leipzig.ITEMS.items()])
        self.assertEqual(sum("inventory_assignment" in r["details"] for r in data), 2)
        self.assertEqual(data[0]["details"]["inventory_assignment"]["year"], 1957)
        self.assertEqual(data[-1]["object"]["museum_no"], "SIL 306")
        self.assertIn("no. 36, SIL 306, pp. 30–31, pl. XIX", data[-1]["publications"][1]["reference"])
        self.assertEqual(len(data[-1]["issues"]), 2)
        self.assertTrue(all("resources" not in r and "preservation" not in r["object"] for r in data))


class Poland(unittest.TestCase):
    def test_inventory_and_deposit(self):
        record, = rows("mnw")
        self.assertEqual(record, poland.warsaw())
        self.assertEqual(record["object"]["museum_no"], "199655 MNW")
        self.assertEqual(record["details"]["prewar_inventory"], "42788")
        self.assertEqual(record["details"]["acquisition_date"], "1921-12-01")
        self.assertEqual(len({r["url"] for r in record["resources"]}), 5)
        self.assertTrue(all("face" not in p for p in record["resources"]))
        deposit, = rows("torun")
        self.assertEqual(deposit, poland.torun())
        self.assertNotIn("museum_no", deposit["object"])
        self.assertNotIn("provenience", deposit["object"])
        self.assertEqual(deposit["details"]["scope"], "collection")
        self.assertEqual(deposit["details"]["society_reported_gift_year"], 1931)
        self.assertEqual(deposit["issues"][1]["kind"], "provenience_review")


class Lithuania(unittest.TestCase):
    def test_inventory_and_images(self):
        first, third = rows("limis")
        self.assertEqual(first["source_id"], "P431427")
        self.assertEqual(first["object"]["accession_no"], "ŠAM GEK 1225/265")
        self.assertEqual(first["object"]["dimensions"], "38,5 × 36 × 22,5 mm")
        self.assertEqual(third["object"]["dimensions"], "25 × 24 × 13,5 mm")
        self.assertEqual(third["object"]["provenience"], "Girsu (?), Puzriš-Dagan (?)")
        self.assertEqual(first["issues"][0]["kind"], "identifier_review")
        self.assertNotIn("P431428", str(first["identifiers"]))
        photos = first["resources"] + third["resources"]
        self.assertEqual(len({p["url"] for p in photos}), 8)
        self.assertTrue(all(p["rights"] == "CC0" for p in photos))
        self.assertEqual(sum("face" in p for p in photos), 4)
        self.assertEqual(first, lithuania.limis(431427, lithuania.ITEMS[431427]))

    def test_publication_conflict(self):
        first, third = rows("liu")
        self.assertEqual(first["object"]["provenience"], "Girsu (?)")
        self.assertEqual(third["object"]["provenience"], "Puzriš-Dagan")
        self.assertEqual(third["details"]["bdtns_number"], "191930")
        self.assertIn("provenience_review", [i["kind"] for i in third["issues"]])
        self.assertTrue(all(r["url"].endswith("#page=5") for r in third["resources"]
                            if r["kind"] == "hand_copy"))
        cited = rows("liu_citations")
        self.assertEqual([r["source_id"] for r in cited], ["P105236", "P111397"])


class Montserrat(unittest.TestCase):
    def test_components_and_seals(self):
        data = rows("montserrat")
        self.assertEqual(len(data), 23)
        self.assertEqual(len({r["details"]["text_number"] for r in data}), 23)
        self.assertEqual(sum("dimensions" in r["object"] for r in data), 19)
        self.assertEqual(sum("envelope_mm" in r["details"] for r in data), 2)
        self.assertEqual(sum("seal" in r["object"] for r in data), 3)
        by_number = {r["details"]["text_number"]: r for r in data}
        self.assertEqual(by_number[608]["details"]["envelope_mm"], [48, 44, 27])
        self.assertEqual(by_number[668]["details"]["tablet_mm"], [31, 28, 14])
        self.assertEqual(by_number[668]["details"]["envelope_mm"], [47, 41, 29])
        self.assertEqual(by_number[668]["details"]["legend_measurement"]["width_mm"], 16.2)
        self.assertNotIn("dimensions", by_number[393]["object"])
        self.assertNotIn("provenience", by_number[751]["object"])
        self.assertEqual(by_number[732]["object"]["provenience"], "Lagaš (?)")
        self.assertTrue(all("acquisition" not in r["object"] for r in data))
        with self.assertRaises(ValueError):
            montserrat.check(dict(id=119969, museum_no="MM 0848", collections=[dict(collection_id=677)],
                                  publications=[]), montserrat.ITEMS[119969])


class InventoryTables(unittest.TestCase):
    def test_moscow_real_gaps(self):
        table = moscow.lookup()
        self.assertEqual(table[1334][0], moscow.LIKHACHEV)
        self.assertEqual(table[1335][0], moscow.GOLENISHCHEV)
        self.assertEqual(table[1694][0], moscow.ERNSTADT)
        for excluded in (31, 124, 154, 164, 217, 723, 1212, 1376, 1438, 1665, 1679):
            self.assertNotIn(excluded, table)
        self.assertEqual(list(moscow.members("GMII 1.2.b.0038")), [("GMII 1.2.b.0038", 38)])
        self.assertEqual(list(moscow.members("GMII 1.2.a.0038")), [])
        self.assertEqual(list(moscow.members("GMII 1290 & GMII 0175 + GMII 0176")),
                         [("GMII 1290", 1290), ("GMII 0175", 175), ("GMII 0176", 176)])

    def test_moscow_collector_exceptions(self):
        acquisition = rows("ctpsm")
        self.assertEqual(len(acquisition), 255)
        self.assertEqual(len({r["source_id"] for r in acquisition}), 251)
        self.assertEqual(sum(r["details"]["scope"] == "component" for r in acquisition), 6)
        self.assertTrue(all(r["basis"] == r["details"]["field_basis"]["acquisition"] for r in acquisition))
        by_id = {r["source_id"]: r for r in acquisition}
        self.assertNotIn("P121941", by_id)
        history, = rows("nik")
        self.assertEqual(history["source_id"], "P121941")
        self.assertEqual(history["basis"], "published_collection")
        self.assertNotIn("museum_no", history["object"])
        self.assertNotIn("transfer_year", history["details"])
        self.assertEqual(by_id["P200609"]["details"]["transfer_year"], 1924)
        self.assertNotIn("catalogue_section", by_id["P200609"]["details"])
        self.assertEqual(by_id["P499285"]["details"]["transfer_year"], 1911)
        self.assertEqual(by_id["P500376"]["details"]["inventory_range"], "1692–1694")
        self.assertEqual(by_id["P500376"]["details"]["earlier_origin"], "unknown")
        self.assertEqual(by_id["P500376"]["issues"][0]["kind"], "collector_review")
        sample = rows("ctpsm_texts")
        self.assertEqual(len(sample), 8)
        self.assertEqual(next(r for r in sample if r["source_id"] == "P499295")["object"]["dimensions"],
                         "4.0 × 3.65 cm")
        self.assertEqual(next(r for r in sample if r["source_id"] == "P499295")["issues"][0]["kind"],
                         "dimensions_review")

    def test_geneva_coverage_and_qualifications(self):
        acquisitions = rows("mah")
        self.assertEqual(len(acquisitions), 256)
        self.assertEqual(len({r["source_id"] for r in acquisitions}), 251)
        self.assertEqual(len({r["details"]["applies_to"] for r in acquisitions}), 256)
        self.assertEqual(sum(r["basis"] == "listed_inventory" for r in acquisitions), 5)
        self.assertEqual(sum(r["status"] == "candidate" for r in acquisitions), 1)
        by_id = {r["source_id"]: r for r in acquisitions}
        self.assertEqual(by_id["P113534"]["status"], "candidate")
        self.assertNotIn("acquisition_year", by_id["P113368"]["details"])
        self.assertEqual(by_id["P113589"]["details"]["acquisition_year"], 1952)
        self.assertEqual(by_id["P113474"]["details"]["inventory_range"], "19463–19473")
        self.assertNotIn("Tello", str(by_id["P113475"]))
        self.assertEqual(by_id["P145700"]["object"]["museum_no"], "MAH 16278")
        self.assertEqual(by_id["P145700"]["details"]["scope"], "component")
        self.assertEqual(gen.members("MAH 16278 ?"), [])
        self.assertIsNone(gen.acquisition_row(1, 15848, "MAH 15848"))
        self.assertIsNone(gen.acquisition_row(1, 16683, "MAH 16683"))
        self.assertIsNone(gen.acquisition_row(1, 11767, "MAH 11767"))

    def test_geneva_individual_catalogue(self):
        studies = {r["source_id"]: r for r in rows("deonna")}
        self.assertEqual(len(studies), 10)
        self.assertIn("no. 10", studies["P113524"]["publications"][0]["reference"])
        self.assertEqual(studies["P113576"]["issues"][0]["kind"], "object_type_review")
        study, = rows("sollberger")
        self.assertIn("unit unstated", study["object"]["dimensions"])
        self.assertTrue(all("only" in r["scope"] for r in study["resources"]))
        self.assertTrue(study["resources"][1]["url"].endswith("#page=27"))


class SupplementaryCatalogues(unittest.TestCase):
    def test_atf_anchors_and_compact_profiles(self):
        pid = 100918
        compact = dict(id=pid, inscription=dict(profile=dict(sha256=checks.DIGESTS[pid])))
        self.assertTrue(checks.matches(compact, "u4 8(disz)-kam"))
        compact["inscription"]["profile"]["sha256"] = checks.DIGESTS[100919]
        self.assertFalse(checks.matches(compact, "u4 8(disz)-kam"))
        self.assertFalse(checks.matches(dict(id=pid, inscription=dict(atf="u4 8(disz)-kam")), "u4 8(disz)-kam"))

    def test_cripps_observations_and_links(self):
        data = rows("cripps")
        self.assertEqual(len(data), 48)
        self.assertEqual(data, [cripps.record(pid) for pid in sorted(cripps.ITEMS.keys() | cripps.COMPARISONS.keys())])
        observations = [v for r in data for v in r["details"].get("observations", ())]
        self.assertEqual(len(observations), 71)
        self.assertEqual(len({v["appendix_row"] for v in observations}), 71)
        by_pid = {r["source_id"]: r for r in data}
        self.assertNotIn("P374364", by_pid)
        self.assertEqual(by_pid["P374634"]["details"]["cited_edition"], "Nisaba 18, 95")
        self.assertEqual(by_pid["P110144"]["details"]["observations"][0]["appendix_row"], 28)
        self.assertEqual(by_pid["P109917"]["details"]["observations"][0]["appendix_row"], 24)
        self.assertEqual(by_pid["P102770"]["status"], "candidate")
        self.assertEqual(by_pid["P283814"]["details"]["scope"], "comparison")
        self.assertNotIn("observations", by_pid["P283814"]["details"])
        self.assertEqual(len(by_pid["P283811"]["details"]["observations"]), 11)
        self.assertEqual(len([r for r in data if "resources" in r]), 4)

    def test_pasture_archive_membership_and_discrepancies(self):
        data = rows("greco")
        self.assertEqual(len(data), 28)
        self.assertEqual(sum(r["details"].get("numbered_lines", 0) for r in data), 798)
        by_pid = {r["source_id"]: r for r in data}
        self.assertEqual(by_pid["P100286"]["details"]["scope"], "comparison")
        self.assertNotIn("resources", by_pid["P100286"])
        self.assertEqual(by_pid["P114723"]["details"]["date_status"], "candidate")
        self.assertEqual(by_pid["P133343"]["details"]["text_number"], 18)
        self.assertEqual(by_pid["P100858"]["details"]["author_count"]["total"], "2025+")
        self.assertEqual(by_pid["P114423"]["issues"][0]["kind"], "quantity_review")
        self.assertEqual(len([r for r in data if "issues" in r]), 4)
        self.assertEqual(data, [greco.record(pid) for pid in sorted(greco.TARGETS.keys() | {100286})])

    def test_durham_components_and_edition_counts(self):
        data = rows("durham")
        self.assertEqual(data, [durham.record(pid) for pid in sorted(durham.ITEMS)])
        self.assertEqual(len(data), 6)
        self.assertEqual(sum(r["details"]["numbered_text_lines"] for r in data), 1266)
        self.assertEqual(sum(r["details"]["acquisition_year"] == 1950 for r in data), 5)
        by_pid = {r["source_id"]: r for r in data}
        self.assertEqual(by_pid["P114408"]["details"]["envelope_dimensions"], "5.35 × 4.20 × 2.79 cm")
        self.assertEqual(by_pid["P361740"]["details"]["dimensions_scope"], "envelope")
        self.assertEqual(by_pid["P361740"]["details"]["seal"]["cdli_seal"], "S005011")
        self.assertEqual(by_pid["P361737"]["details"]["edition_columns"]["reverse"], 11)
        self.assertEqual(sum("issues" in r for r in data), 5)

    def test_fitzwilliam_accounts(self):
        first, second = rows("fitzwilliam")
        self.assertEqual(first, fitzwilliam.record(127949))
        self.assertEqual(second, fitzwilliam.record(127951))
        self.assertEqual(first["details"]["date_as_printed"], "-/iii/-")
        self.assertEqual(second["details"]["table_quantity"], "19k")
        self.assertEqual(second["issues"][0]["kind"], "reading_review")

    def test_truro_publication_and_collection_history(self):
        study, = rows("truro")
        self.assertEqual(study, truro.record())
        self.assertEqual(study["source_id"], "P100286")
        self.assertEqual(study["details"]["historical_collection"], "W. Harding Smith")
        self.assertEqual(study["issues"][0]["kind"], "acquisition_review")
        self.assertNotIn("resources", study)

    def test_schoyen_bibliography(self):
        study, = rows("schoyen")
        self.assertEqual(study, schoyen.record())
        self.assertEqual(study["source_id"], "P114422")
        self.assertEqual([p["reference"] for p in study["publications"]], ["no. 202", "no. 80"])
        self.assertEqual(study["identifiers"][0]["value"], "1726")

    def test_scheil_munich(self):
        study, = rows("scheil")
        self.assertEqual(study, scheil.record())
        self.assertEqual(study["source_id"], "P332631")
        self.assertEqual(study["details"]["historical_report"]["location_at_publication"], "unknown")
        self.assertEqual(study["details"]["printed_cuneiform_lines"], 7)
        self.assertTrue(study["resources"][0]["url"].endswith("#page=271"))

    def test_molina_collection_scope(self):
        data = rows("molina")
        self.assertEqual(data, [molina.record(pid) for pid in sorted(molina.TARGETS)])
        self.assertEqual(len(data), 44)
        self.assertEqual(sum(r["details"]["scope"] == "item" for r in data), 29)
        groups = [r for r in data if r["details"]["scope"] == "collection"]
        self.assertTrue(all("object" not in r and "reported_collection_2008" not in r["details"] for r in groups))
        self.assertEqual([r["source_id"] for r in data if "issues" in r], ["P100932"])

    def test_yoshida_edition_and_collection_conflicts(self):
        data = rows("yoshida")
        self.assertEqual(data, [yoshida.record(pid) for pid in sorted(yoshida.TARGETS)])
        self.assertEqual(len(data), 20)
        self.assertEqual(sum("object" in r for r in data), 7)
        self.assertEqual(sum("National Postal Museum" in str(r["issues"]) for r in data), 17)
        by_pid = {r["source_id"]: r for r in data}
        left, right = by_pid["P100918"], by_pid["P100919"]
        self.assertEqual([left["details"]["day"], right["details"]["day"]], [8, 10])
        self.assertNotIn("object", left)
        self.assertEqual(right["object"]["dimensions"], "2.7 × 2.0 cm")
        self.assertNotIn("cdli:1643751", [p["key"] for p in left["publications"]])
        self.assertEqual(right["publications"][0]["key"], "cdli:1643751")
        self.assertTrue(right["resources"][0]["url"].endswith("#page=252"))
        self.assertTrue(right["resources"][-1]["url"].endswith("#page=254"))
        self.assertEqual(by_pid["P100889"]["details"]["date_as_printed"], "Šulgi 48 ?")
        self.assertEqual(by_pid["P102422"]["details"]["additional_locator"]["reference"],
                         "ASJ 10, pp. 254–255, text 19")

    def test_amherst_objects_remain_separate(self):
        tablet, parallel = rows("budapest")
        self.assertEqual(tablet, budapest.record(100858))
        self.assertEqual(parallel, budapest.record(114423))
        self.assertEqual(tablet["object"]["museum_no"], "51.2392")
        self.assertEqual(tablet["details"]["registered_year"], 1951)
        self.assertEqual(tablet["details"]["candidate_acquisition"]["status"], "candidate")
        self.assertNotIn("acquisition", tablet["object"])
        self.assertNotIn("museum_no", parallel["object"])
        self.assertEqual(parallel["details"]["comparative_object"], tablet["source_id"])
        self.assertEqual({r["kind"] for r in parallel["resources"]}, {"transliteration", "translation"})

    def test_rouen_group_scope(self):
        data = rows("rouen")
        self.assertEqual(data, [rouen.record(pid) for pid in sorted(rouen.HG.keys() | rouen.MICHEL.keys())])
        self.assertEqual(sum(r["details"].get("transfer_year") == 2017 for r in data), 9)
        self.assertTrue(all(r["details"]["scope"] == "collection" for r in data))
        self.assertTrue(all("object" not in r and r["issues"][0]["kind"] == "transfer_review" for r in data[:3]))
        self.assertNotIn("P507792", {r["source_id"] for r in data})

    def test_rylands_range_and_inventory(self):
        data = rows("rylands")
        self.assertEqual(data, [rylands.record(pid) for pid in sorted(rylands.TARGETS)])
        self.assertEqual(len(data), 15)
        by_pid = {r["source_id"]: r for r in data}
        self.assertEqual(by_pid["P106795"]["details"]["applies_to"], "JRL 0978+1008")
        self.assertEqual(by_pid["P108245"]["details"]["catalogue_range"], "Cuneiform 1019–1102")
        self.assertEqual(by_pid["P108245"]["issues"][0]["kind"], "inventory_review")
        self.assertEqual(by_pid["P145581"]["details"]["suffix"], "c")
        self.assertEqual(by_pid["P374322"]["details"]["scope"], "component")
        self.assertEqual(sum(r.get("issues", [{}])[0].get("kind") == "locator_review" for r in data), 2)

    def test_birmingham_seal_and_comparisons(self):
        data = rows("birmingham")
        self.assertEqual(len(data), 9)
        by_pid = {r["source_id"]: r for r in data}
        self.assertEqual(by_pid["P105441"]["details"]["volume_seal_label"], "S36")
        self.assertEqual(by_pid["P105441"]["details"]["cdli_seal"], "S004948")
        self.assertEqual(by_pid["P105290"]["details"]["review_quantities_litres"], [14740, 1474])
        self.assertEqual(by_pid["P127604"]["details"]["applies_to"], ["Cugnin 042", "Cugnin 043"])
        targets = {v["target"] for v in by_pid["P105290"]["relations"]}
        self.assertEqual(targets, {f"P{pid:06d}" for pid in birmingham.PARALLELS})
        self.assertTrue(all(by_pid[p]["details"]["compared_with"] == "P105290" for p in targets))

    def test_judge_sources_and_dating(self):
        data = rows("judge")
        self.assertEqual(data, [judge.record(pid) for pid in sorted(judge.ITEMS)])
        self.assertEqual(len(data), 18)
        by_pid = {r["source_id"]: r for r in data}
        self.assertEqual(by_pid["P142562"]["details"]["date_status"], "candidate")
        self.assertEqual(by_pid["P116340"]["details"]["cited_seal"], "S002802")
        self.assertEqual(by_pid["P128320"]["details"]["cited_seal"], "S002803")
        self.assertEqual(by_pid["P283834"]["details"]["identity_status"], "candidate")
        self.assertEqual(sum("issues" in r for r in data), 3)
        self.assertTrue(all("object" not in r and "relations" not in r for r in data))


if __name__ == "__main__":
    unittest.main()
