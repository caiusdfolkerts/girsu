"""Small offline end-to-end checks for the catalogue and its lookup policies."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from enrichment import Catalogue
from enrichment.access import citation_class, resource_access
from enrichment.acquire.factgrid_aliases import compare
from enrichment.build import build
from enrichment.common import LOOKUP_TABLES, ROOT, normalize, read, sha, write
from enrichment.report import Coverage, observations
from enrichment.verify import check_id, valid_http_url, verify_issues


class TestCatalogue(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "sample.sqlite3"
        self.src = self.root / "evidence"
        self.src.mkdir()
        (self.src / "girsu.json").write_text('{"catalogue_size": 3}')
        (self.src / "collections.json").write_text('{"base":{"1":{"collection":"Example"}}}')
        pids = ["P000001", "P000002", "P000003"]
        # The second source has an ATF entry without numbered lines. The third
        # has no registered text. Neither can disappear in a publication join.
        self.put("girsu", [{"source_id": p, "details": {
            "partition": "sources" if i < 2 else "catalogue",
            **({"atf":{"numbered_lines":1-i}} if i < 2 else {})}} for i,p in enumerate(pids)])
        self.put("cdli", [
            {"source_id":pids[0], "object":{"museum_no":"X 000123", "collection_ids":[1]},
             "details":{"snapshot":"base"}, "designation":"Test 1, 020",
             "identifiers":[{"scheme":"bdtns", "value":"000023", "status":"asserted"}],
             "publications":[{"key":"cdli:1", "designation":"Test 1", "reference":"20"}],
             "relations":[{"kind":"compared_with","target":pids[2]}]},
            {"source_id":pids[1], "details":{"snapshot":"base"}, "object":{"museum_no":"X 123a"},
             "publications":[{"key":"cdli:2", "designation":"Test 2", "reference":"01"}]},
            {"source_id":pids[2], "details":{"snapshot":"base"}, "object":{"museum_no":"X 00123"},
             "publications":[{"key":"cdli:3", "designation":"Test 3", "reference":"10",
                              "status":"candidate"}]}])
        self.put("work_links", [
            {"key":"cdli:1", "target":"bdtns:B000001", "relation":"same_work"},
            {"key":"cdli:1", "target":"cdli:2", "relation":"part_of"},
            {"key":"cdli:1", "target":"cdli:3", "relation":"same_work", "status":"candidate"}])
        self.put("oracc", [{"source_id":pids[0],
            "publications":[{"key":"oracc:occurrence1", "designation":"TEST 01 020"},
                            {"key":"oracc:occurrence2", "designation":"Test 2, 1"}]}])
        self.put("bdtns", [{"source_id":pids[0], "status":"candidate",
                            "issues":[{"kind":"empty_catalogue_record","value":"000023"}]}])
        build(self.db, self.src)

    def put(self, source, entries):
        defaults = {"source":source, "status":"confirmed", "basis":"fixture"}
        if source == "work_links":
            defaults["method"] = "fixture"
        write(self.src / f"{source}.jsonl.gz", ({**defaults, **r} for r in entries))

    def test_an_extra_issue_on_another_witness_cannot_hide_a_missing_one(self):
        with Catalogue(self.db) as c:
            eid, = c.db.execute("SELECT evidence_id FROM issue WHERE kind='empty_catalogue_record'").fetchone()
            verify_issues(c.db, Counter({(eid, "empty_catalogue_record"): 1}), {})
            with self.assertRaisesRegex(ValueError, "Issue discrepancies"):
                verify_issues(c.db, Counter({(eid-1, "empty_catalogue_record"): 1}), {})

    def test_unregistered_component_is_qualified_across_the_import_boundary(self):
        cdli = list(read(self.src / "cdli.jsonl.gz"))
        pointer = "W_-13073-a"
        cdli[0]["identifiers"].append(dict(scheme="bm", value=pointer))
        self.put("cdli", cdli)
        self.put("british_review", [dict(source_id="P000001", details=dict(cdli_link=pointer),
            identifiers=[dict(scheme="bm_rdf", value="WCT66141", status="candidate",
                              scope="component", unregistered=True)])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for value in (pointer, "WCT66141"):
                hit, = c.find(value)
                self.assertEqual(hit["source_id"], "P000001")
                self.assertEqual({(m["scope"],m["status"]) for m in hit["matches"]},
                                 {("component","candidate")})
                self.assertFalse(c.find(value, include_candidates=False))
                with self.assertRaises(ValueError):
                    c.resolve(value)

    def test_old_mark_shared_with_an_outside_edition_is_searchable_but_ambiguous(self):
        self.put("ebl", [dict(source_id="P000001", object=dict(accession_no="Berens.8"))])
        self.put("inventory_review", [dict(source_id="P000001", issues=[
            dict(kind="reused_number", value="Berens.8", role="eBL accession",
                 other_records=["P212598"], detail="Different publication number.")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for value in ("Berens 8", "Berens.8", "Berens 008"):
                hit, = c.find(value)
                self.assertEqual(hit["source_id"], "P000001")
                with self.assertRaisesRegex(ValueError, "ambiguous"):
                    c.resolve(value)
            self.assertEqual(c.resolve("P000001"), "P000001")

    def test_section_and_paragraph_do_not_match_text_or_work_numbers(self):
        self.put("bdtns_works", [dict(key="bdtns:B005859", abbreviation="Nisaba 22")])
        self.put("relations_expenses", [dict(source_id="P000001", publications=[
            dict(key="bdtns:B005859", designation="Nisaba 22", reference="§6 p. 121")])])
        self.put("american_notizia", [dict(source_id="P000002", publications=[
            dict(key="bdtns:B005859", designation="Nisaba 22", reference="006")])])
        self.put("factgrid", [dict(source_id="P000002",
                                   identifiers=[dict(scheme="factgrid_alias", value="Nisaba 22, 006")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual([x["source_id"] for x in c.find("Nisaba 22 §6")], ["P000001"])
            self.assertEqual([x["source_id"] for x in c.find("Nisaba 22, 006")], ["P000002"])
            self.assertFalse(c.find("Nisaba 22 ¶6"))
            self.assertFalse(c.find_work("Nisaba §22"))
            self.assertFalse(c.find("X §123"))

    def test_population_and_read_only(self):
        with Catalogue(self.db) as c:
            self.assertEqual(len(c), 3)
            self.assertEqual([c.tablet(f"P{i:06}")["atf_state"] for i in [1,2,3]],
                             ["numbered", "no_numbered_lines", "no_atf"])
            with self.assertRaises(KeyError):
                c.get("P999999")
            with self.assertRaises(sqlite3.OperationalError):
                c.db.execute("DELETE FROM tablet")
            self.assertEqual(c.related("P000003")[0]["direction"], "in")
            self.assertEqual(c.related("P000001")[0]["target"], "P000003")
            self.assertEqual(c.get("P000001")["collections"][0]["data"]["collection"], "Example")

    def test_alias_collision_not_identity(self):
        with Catalogue(self.db) as c:
            self.assertEqual([r["source_id"] for r in c.find("x123")], ["P000001","P000003"])
            self.assertEqual([r["source_id"] for r in c.find("X 0123A")], ["P000002"])
            self.assertFalse(c.find("X 123?"))
            self.assertFalse(c.find(" "))
            self.assertEqual(c.find("test 1, 020")[0]["source_id"], "P000001")
            self.assertEqual(c.find("x 123", field="bdtns"), [])

    def test_qualified_museum_search_keeps_fields_and_carrier_scope(self):
        self.put("bm", [dict(source_id="P000001", object=dict(museum_no="17844,a"))])
        self.put("louvre", [dict(source_id="P000002", details=dict(numbers=[dict(value="AO 3547b")]))])
        self.put("yale_delaporte", [dict(source_id="P000003",
                                       details=dict(role="seal record", entry_inventory="AO 3547b"))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            q = "British Museum B.M. 017844 A"
            self.assertEqual(c.resolve(q), "P000001")
            self.assertFalse(c.find(q, field="museum_no"))
            self.assertEqual(c.find(q, field="bm_inventory")[0]["source_id"], "P000001")
            self.assertFalse(c.find("British Museum BM 17844"))
            self.assertFalse(c.find("British Museum BM 17844+A"))
            q = "Musée du Louvre, AO 03547.B"
            self.assertEqual(c.resolve(q), "P000002")
            self.assertEqual([x["source_id"] for x in c.find(q)], ["P000002", "P000003"])
            self.assertEqual(c.find(q, field="printed_inventory")[0]["matches"][0]["scope"], "seal_carrier")
            self.assertEqual(c.find(q, field="louvre_inventory")[0]["source_id"], "P000002")

    def test_effective_confidence_and_raw_assertion(self):
        with Catalogue(self.db) as c:
            hit, = c.identifiers("P000001")
            self.assertEqual(hit["data"]["status"], "asserted")
            self.assertEqual(hit["status"], "candidate")
            self.assertFalse(c.find("BDTNS 23", include_candidates=False))
            self.assertEqual(c.find("BDTNS 000023")[0]["source_id"], "P000001")
            self.assertEqual(c.review(kind="empty_catalogue_record")[0]["source_id"], "P000001")

    def test_photo_destination_is_scoped_and_counted(self):
        primary = "https://www.britishmuseum.org/collection/object/"
        self.put("bm", [{"source_id":"P000001", "issues":[
            {"kind":"bm_link_inventory_conflict", "value":"W_1"},
            {"kind":"bm_link_inventory_conflict", "value":"W_2", "component_registration_confirmed":True}]}])
        self.put("bdtns", [{"source_id":"P000001",
            "identifiers":[{"scheme":"bm", "value":v, "url":primary+v} for v in ("W_1", "W_2")],
            "resources":[{"kind":"photo","url":url} for url in
                         (primary+"W_1", primary+"W_2", "https://example.org/a.jpg")]}])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            bad, part, direct = c.resources("P000001")
            self.assertEqual((bad["status"], bad["access"]), ("candidate", "record"))
            self.assertEqual((part["status"], part["scope"]), ("confirmed", "component"))
            self.assertEqual((direct["access"], direct["scope"]), ("file", "record"))
            stats = Coverage(c.db.execute("SELECT source_id,atf_state FROM tablet"))
            observations(c.db, stats)
            self.assertEqual(stats.rows["resource","photo"], 3)
            self.assertEqual(stats.rows["direct","photo"], 1)

    def test_exact_urls_find_item_resources_without_resolving_a_shared_asset(self):
        ed = "http://oracc.museum.upenn.edu/epsd2/P000001"
        atf = "https://cdli.earth/inscriptions/1234/atf"
        image = "https://example.org/a.jpg?size=large"
        shared = "https://example.org/plate.jpg"
        bulk = "https://media.githubusercontent.com/media/example/data/files.atf"
        museum = "https://collections.louvre.fr/ark:/53355/cl010151815"
        self.put("louvre", [dict(source_id="P000001",url=museum,details=dict(metadata_url=museum+".json"))])
        self.put("pictures", [
            dict(source_id="P000001", resources=[
                dict(kind="transliteration", url=ed), dict(kind="transliteration",url=atf),
                dict(kind="photo",url=image), dict(kind="hand_copy",url=shared),
                dict(kind="transliteration",url=bulk)]),
            dict(source_id="P000002",resources=[dict(kind="hand_copy",url=shared,status="candidate")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for url in (atf, ed, image, museum+".json"):
                self.assertEqual(c.resolve(url), "P000001")
            for url in (image.upper(), image.split("?")[0], bulk, atf+"0"):
                self.assertEqual(c.find(url), [])
            self.assertEqual(len(c.find(shared)), 2)
            self.assertEqual(len(c.find(shared, include_candidates=False)), 1)
            with self.assertRaises(ValueError):
                c.resolve(shared)

    def test_secondary_links_inherit_scope_and_do_not_override_candidates(self):
        primary = "https://example.org/a.jpg"
        reader = "https://cdli.earth/artifacts/1/reader/0042"
        second = "https://example.org/disPlay?fragment=BM.46"
        more = "https://example.org/light-04.jpg"
        canvas = "https://example.org/canvas/1"
        base = "https://example.org/iiif/2/a"
        crop = base + "/pct:10,20,40,40/full/0/default.jpg"
        self.put("yale", [
            dict(source_id="P000001", details=dict(ink_detail_url=crop, caption_canvas=canvas),
                 resources=[dict(kind="photo",url=base+"/full/full/0/default.jpg",canvas=canvas),
                            dict(kind="photo",url=primary,reader=reader,display=dict(url=second),
                                 alternate_lighting=[dict(light="04",url=more)])]),
            dict(source_id="P000002", details=dict(ink_detail_url=crop,caption_canvas=canvas),
                 resources=[dict(kind="photo",url=base+"/full/full/0/default.jpg",canvas=canvas+"2"),
                            dict(kind="photo",url=reader,status="candidate")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for url, role in [(primary,"url"), (second,"display_url"), (more,"alternate_lighting"),
                              (crop,"ink_detail_url")]:
                self.assertEqual(c.resolve(url), "P000001")
                match, = c.find(url,field="resource_url")
                self.assertEqual(match["matches"][0]["role"],role)
            self.assertFalse(c.find(second.lower()))
            self.assertFalse(c.find(second.split("?")[0]))
            self.assertEqual(len(c.find(reader)),2)
            match, = c.find(reader,include_candidates=False)
            self.assertEqual(match["matches"][0]["role"],"reader")
            self.assertTrue(match["matches"][0]["shared"])
            with self.assertRaises(ValueError):
                c.resolve(reader)

    def test_composite_claim_without_alias_retains_its_own_status(self):
        symbol = "Q009241"
        self.put("oracc", [dict(source_id="P000001", relations=[
            dict(kind="composite_id", target=symbol, status="candidate")])])
        self.put("history", [dict(source_id="P000002", relations=[
            dict(kind="composite_reference", target=symbol, status="unresolved")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for q in (symbol, "q009241", "CDLI " + symbol):
                a, b = [v["matches"][0] for v in c.find(q)]
                self.assertEqual((a["field"], a["status"]), ("composite_association", "candidate"))
                self.assertEqual((b["scope"], b["status"]), ("historical", "unresolved"))
                self.assertFalse(c.find(q, include_candidates=False))
            for field in ("cdli_composite", "composite_witness", "factgrid"):
                self.assertFalse(c.find(symbol, field=field))
            self.assertEqual(len(c.find(symbol, field="composite_association")), 2)

    def test_joint_edition_is_not_an_individual_tablet(self):
        symbol = "Q004283"
        url = "https://oracc.museum.upenn.edu/etcsri/" + symbol
        self.put("ebl", [dict(source_id="P000001", identifiers=[dict(scheme="etcsri", value=symbol)])])
        self.put("oracc", [dict(source_id=pid, relations=[dict(kind="listed_exemplar", target=symbol)])
                           for pid in ("P000001", "P000002")])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for q in (symbol, "CDLI " + symbol, url):
                with self.assertRaises(ValueError):
                    c.resolve(q)
            self.assertEqual([x["source_id"] for x in c.find(symbol)], ["P000001", "P000002"])
            self.assertEqual(len(c.find(symbol, field="etcsri")), 1)
            self.assertEqual(len(c.find(symbol, field="composite_witness")), 2)
            self.assertEqual(c.find(symbol, field="factgrid"), [])
        self.put("armep", [dict(source_id="P000003", identifiers=[dict(scheme="armep", value=symbol)])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve(symbol), "P000003")
            self.assertEqual(len(c.find(symbol)), 3)

    def test_resolved_targets_require_one_confirmed_record(self):
        self.put("bdtns", [{"source_id":"P000002", "identifiers":[
            {"scheme":"bdtns", "value":"000023"}, {"scheme":"bdtns", "value":"000024"}]}])
        self.put("remarks", [{"source_id":"P000003", "relations":[
            {"kind":"text_parallel", "target":"bdtns:000024"},
            {"kind":"text_parallel", "target":"bdtns:000023"},
            {"kind":"impression_of", "target":"S001876.2", "symbol":"S001876.2",
             "status":"unresolved"}]}])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            hit, = c.related("P000002")
            self.assertEqual((hit["target"], hit["target_p"]), ("bdtns:000024","P000002"))
            self.assertEqual(hit["direction"], "in")
            self.assertIsNotNone(hit["resolution_evidence_id"])
            ambiguous, = c.related("bdtns:000023")
            self.assertFalse(ambiguous["in_corpus"])
            seal, = c.related("S001876.2")
            self.assertEqual(seal["status"], "unresolved")
            self.assertEqual(c.related("S001876"), [])

    def test_crossed_references_keep_correct_pairs_and_original_aliases(self):
        aliases = ["DAS, 222", "DAS, 311", "RTC, 222", "RTC, 311"]
        crossed, _ = compare(aliases, [("RTC","311"), ("DAS","222")])
        self.assertEqual(crossed, ["DAS, 311","RTC, 222"])
        self.assertEqual(compare(["Journal, pp. 1–9, p. 5"], [("Journal, pp. 1–9","p. 5")])[0], [])
        row = dict(source_id="P000001", url="https://example.org/Q2025233")
        self.put("factgrid", [dict(row, details={"aliases":aliases})])
        self.put("factgrid_aliases", [dict(row, issues=[
            {"kind":"factgrid_crossed_aliases","values":crossed}])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertFalse(c.find("DAS 311", include_candidates=False))
            self.assertEqual(c.find("DAS 311")[0]["matches"][0]["value"], "DAS, 311")
            self.assertEqual(c.find("DAS 222", include_candidates=False)[0]["source_id"], "P000001")

    def test_publication_scope_and_inference(self):
        with Catalogue(self.db) as c:
            doc = c.work("bdtns:B000001")
            self.assertEqual(doc["tablets"], ["P000001"])
            self.assertEqual(len(doc["references"]), 2)
            self.assertEqual(c.work("cdli:2")["tablets"], ["P000002"])
            self.assertEqual(c.work("cdli:2", include_parts=True)["tablets"], ["P000001","P000002"])
            self.assertEqual(c.work("cdli:3")["tablets"], [])
            self.assertEqual(c.work("cdli:3", include_candidates=True)["tablets"], ["P000003"])
            self.assertNotIn("cdli:3", doc["keys"])
            with self.assertRaises(KeyError):
                c.work("oracc:occurrence1")
            self.assertEqual(sum(r["work_key"] is None for r in c.get("P000001")["publications"]), 1)

    def test_build_records_publication_lookups(self):
        with Catalogue(self.db) as c:
            actual = dict(c.db.execute("SELECT filename, sha256 FROM input_file WHERE filename LIKE 'acquire/%'"))
            self.assertEqual(actual, {key: sha(ROOT / key) for key in LOOKUP_TABLES})
            self.assertIn("acquire/work_scans.tsv", actual)

    def test_bad_replace_retains_good_database(self):
        before = sha(self.db)
        with self.assertRaises(FileExistsError):
            build(self.db, self.src)
        for bad in ({"source_id":"P000004"},
                    {"source_id":"P000001", "relations":[{"kind":"impression_of","target":"P533185"}]}):
            self.put("other", [bad])
            with self.assertRaises(ValueError):
                build(self.db, self.src, replace=True)
            self.assertEqual(sha(self.db), before)

    def test_deterministic_evidence_and_no_partial_writes(self):
        path = self.src / "cdli.jsonl.gz"
        rows, old = list(read(path)), sha(path)
        write(path, reversed(list(reversed(rows))))
        self.assertEqual(sha(path), old)
        with self.assertRaises(ValueError):
            write(path, [rows[0], {"not_json":float("nan")}])
        self.assertEqual(sha(path), old)


class TestLiterals(unittest.TestCase):
    def test_separate_record_pages_files_and_printed_locators(self):
        for url, access in [
                ("http://collections.louvre.fr/recherche?q=AO", "search"),
                ("https://archive.org/details/edition/page/n15/mode/1up", "publication_page"),
                ("https://cdli.earth/artifacts/109033/reader/14630", "viewer"),
                ("https://example.org/cat.pdf#page=14", "publication_page"),
                ("https://example.org/P109033.JPG?v=2", "file"),
                ("https://www.ebl.lmu.de/api/media/example", "image_service")]:
            self.assertEqual(resource_access({"url":url, "kind":"photo"}), access)
        self.assertEqual(citation_class(None, "CDLI Seals 004314"), "catalogue_label")
        self.assertEqual(citation_class(None, "CDLI P111183", role="collation"), "catalogue_label")
        self.assertEqual(citation_class(None, "CDLI P380657 :: http://cdli.ucla.edu/P380657"),
                         "catalogue_label")
        self.assertEqual(citation_class(None, "CDLI P380657 :: http://cdli.ucla.edu/P380655"),
                         "reference")
        self.assertEqual(citation_class("cdli:1", "CDLI P111183"), "reference")
        self.assertEqual(citation_class("cdli:223528", "TCTI 3"), "unpublished")
        self.assertEqual(citation_class("cdli:16269", "DAS"), "reference")

    def test_terms_keep_letter_suffixes_and_compounds(self):
        self.assertEqual(normalize("TCTI 01, 00941"), normalize("tcti 1 941"))
        self.assertNotEqual(normalize("BM 123a"), normalize("BM 123"))
        self.assertNotEqual(normalize("4+5"), normalize("4 5"))
        self.assertNotEqual(normalize("DAS 192"), normalize("DAS 182"))

    def test_url_and_identifier(self):
        self.assertTrue(valid_http_url("https://cdli.earth/artifacts/109033"))
        for bad in ("http:///path", "https://a/%XX", "http://localhost", "https://u@server/",
                    "javascript:alert(1)", "https://a/b c", "https://bad:65539"):
            self.assertFalse(valid_http_url(bad), bad)
        with self.assertRaises(ValueError):
            check_id("P109033","cdli","P109033","https://cdli.earth/artifacts/109032","asserted")
        with self.assertRaises(ValueError):
            check_id("P109033","bdtns","28614",None,"confirmed")
        check_id("P109033","bdtns","028614",
                 "https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=028614","confirmed")
