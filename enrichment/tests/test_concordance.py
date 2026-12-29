"""Independent checks for disputed keys, parts, publication receipts and media."""
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from enrichment import Catalogue
from enrichment.access import resource_access
from enrichment.acquire import cdli_media, cdli_works, concordance, ebl_supplement, publication_review, reviewed
from enrichment.build import build
from enrichment.catalogue import reference_matches, reference_term, split_reference
from enrichment.common import normalize, read, write
from enrichment.reconcile import Cautions, citation_scope
from enrichment.tests import test_catalogue as fixtures
from enrichment.verify import verify_backlinks, verify_identifier_urls
from enrichment.work_credits import parse_citation


class SecondaryNumbers(TestCase):
    def setUp(self):
        self.row = dict(source="bdtns", source_id="P000001", status="asserted",
                        object=dict(museum_no="BM 00123 + A", accession_no="1900,0101.4"),
                        identifiers=[dict(scheme="bdtns", value="000004"),
                                     dict(scheme="bm", value="W_1900-0101-4")])
        self.key = "BM.123.A"
        self.fragment = dict(museumNumber=dict(prefix="BM", number="123", suffix="A"),
                             externalNumbers=dict(bmIdNumber="W_1900-0101-4"),
                             accession="1900,0101.4")

    def assess(self, known=None):
        return ebl_supplement.assessment("P000001", self.key, [self.row], self.fragment, known or {})

    def test_part_needs_positive_evidence(self):
        self.assertEqual(self.assess()[:2], ("asserted", "component"))
        self.fragment["externalNumbers"].clear()
        self.assertEqual(self.assess()[:2], ("candidate", "component"))
        self.row["object"]["museum_no"] = "BM 00123"
        self.assertEqual(self.assess()[:2], ("candidate", "record"))
        for mark in ("BM 123a", "BM 123 + B", "BM 123 + A?", "BM 123 + AB", "LB 123 + A"):
            self.assertFalse(ebl_supplement.component_key(mark, self.key), mark)

    def test_confirmed_component_follows_only_the_same_foreign_identifier(self):
        key = dict(scheme="ebl", value="BM.123")
        checks = Cautions()
        checks.register(dict(source_id="P000001", source="ebl_search", status="confirmed",
                             details={"scope":"component"}, identifiers=[key, self.row["identifiers"][0]]))
        self.assertEqual(checks.identifier(self.row, key), ("ebl", "asserted", "component"))
        self.assertEqual(checks.identifier(self.row, dict(key,value="BM.123.A"))[2], "record")
        self.assertEqual(checks.identifier(self.row, self.row["identifiers"][0])[2], "record")
        self.assertEqual(checks.identifier(dict(self.row,scope="historical"), key)[2], "historical")
        self.assertEqual(checks.identifier(dict(self.row,source_id="P000002"), key)[2], "record")

    def test_different_p_is_negative_evidence(self):
        self.fragment["externalNumbers"].update(cdliNumber="P000002", bdtnsNumber="000003")
        v = ebl_supplement.observation("P000001", self.key, [self.row],
            {"status":200, "fragment":self.fragment}, {self.key}, {}, {})
        self.assertEqual(v["status"], "candidate")
        self.assertEqual({i["kind"] for i in v["issues"]}, {"cdli_mismatch", "ebl_bdtns_conflict"})
        self.assertEqual(v["details"][self.key]["reported_cdli"], "P000002")
        self.assertFalse({"object", "publications", "resources"} & v.keys())

    def test_other_registration_vetoes_even_a_direct_key(self):
        self.fragment["externalNumbers"]["cdliNumber"] = "P000001"
        key = (self.key, "1900,0101.4")
        self.assertEqual(self.assess({key: {("P000001", True)}})[:2], ("confirmed", "component"))
        result = self.assess({key: {("P000002", True)}})
        self.assertEqual((result[0], result[-1][0]["kind"]), ("candidate", "ebl_registration_conflict"))

    def test_unlisted_and_http_404_are_separate(self):
        def inspect(snapshot):
            return ebl_supplement.observation("P000001", "BM.123", [self.row], snapshot,
                                             {self.key}, {}, {self.key: {"P000001"}})
        v = inspect(None)
        self.assertEqual(v["details"]["BM.123"]["separately_listed_key"], self.key)
        self.assertEqual([x["kind"] for x in v["issues"]], ["absent_public_inventory"])
        self.assertEqual(inspect({"status":404})["issues"][1]["kind"], "api_not_found")

    def test_secondary_key_does_not_invalidate_primary_number(self):
        reg = concordance.registration("1900,0101.0004.a")
        self.assertEqual(reg, "W_1900-0101-4-a")
        self.assertIsNone(concordance.registration("1900,0101.4?"))
        registrations = {("P000001", normalize("BM 123 + A")): {reg}}
        (pid, issue), = concordance.secondary_keys([self.row], {}, registrations)
        checks = Cautions()
        checks.register(dict(source="concordance", source_id=pid, issues=[issue]))
        primary, museum = self.row["identifiers"]
        self.assertEqual(checks.identifier(self.row, primary)[1], "asserted")
        self.assertEqual(checks.identifier(self.row, museum)[1], "candidate")
        self.assertEqual(checks.identifier(dict(self.row, source="cdli"), museum)[1], "asserted")
        self.row["identifiers"].append(dict(scheme="bm", value=reg))
        self.assertEqual(list(concordance.secondary_keys([self.row], {}, registrations)), [])

    def test_review_expires_with_its_source(self):
        self.row.update(url="https://example.org/1", details={"sha256":"old"})
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            write(d/"bdtns_remarks.jsonl.gz", [])
            write(d/"bdtns.jsonl.gz", [self.row])
            for digest in ("old", "new"):
                write(d/"cases.jsonl.gz", [dict(source_id="P000001", bdtns="000004", remark=0,
                      sha256=digest, detail="Inventory disputed", marks=["BM 123"])])
                result, = reviewed.qualifications(d, d/"cases.jsonl.gz")
                checks = Cautions()
                checks.register(result)
                self.assertEqual(bool(checks.bad_inventory), digest == "old")
                if digest != "old":
                    self.assertEqual(result["issues"][0]["kind"], "review_evidence_changed")

    def test_exact_page_review_requires_both_witnesses(self):
        wrong = dict(key="cdli:44", designation="RA 4", reference="13", link_id=55)
        printed = dict(key="bdtns:B000015", designation="RA 4", reference="p. 13–15")
        case = dict(source_id="P000001", detail="Article mismatch.",
                    claim=dict(dataset="cdli", citation=wrong, status="asserted"),
                    witness=dict(dataset="bdtns", citation=printed, status="confirmed"))
        with TemporaryDirectory() as tmp:
            d = Path(tmp)
            write(d/"cases.gz", [case])
            row = dict(source_id="P000001", source="cdli", status="asserted", publications=[wrong])
            write(d/"cdli.jsonl.gz", [row])
            for pages in ([printed], [dict(printed, reference="p. 13")], [printed, printed], []):
                write(d/"bdtns.jsonl.gz", [dict(self.row, status="confirmed", publications=pages)])
                result, = publication_review.comparisons(d, d/"cases.gz")
                checks = Cautions()
                checks.register(result)
                expected = "candidate" if pages == [printed] else "asserted"
                self.assertEqual(checks.locator(row, wrong, "asserted"), expected)
                self.assertEqual(checks.label_status("P000001", "RA 04, 13", "asserted"), expected)
                self.assertEqual(checks.locator(row, printed, "confirmed"), "confirmed")
                self.assertEqual(checks.label_status("P000002", "RA 04, 13", "asserted"), "asserted")

    def test_yrbc_requires_the_same_early_number_and_a_different_later_reference(self):
        with TemporaryDirectory() as tmp:
            d, pid = Path(tmp), "P000001"
            for name, fields in (
                    ("history", dict(series="YRBC", reference="42")),
                    ("cdli", dict(key="cdli:220475", designation="YRBC", reference="042")),
                    ("bdtns", dict(key="bdtns:B006886", type="edition", reference="41"))):
                row = dict(source_id=pid, details=dict(csv_record=9), status="asserted",
                           publications=[fields])
                write(d / f"{name}.jsonl.gz", [row])
            review, = publication_review.rosen(d)
            self.assertEqual(review["details"]["yrbc"], 42)
            self.assertEqual(review["details"]["nisaba_34"], [{"number":41, "reported_by":["bdtns"]}])
            for ref, status in (("0042","asserted"), ("41","candidate"), ("p. 41","confirmed")):
                row["publications"][0].update(reference=ref, status=status)
                write(d / "bdtns.jsonl.gz", [row])
                self.assertEqual(list(publication_review.rosen(d)), [])

    def test_bdtns_cross_references_do_not_assign_comparison_objects(self):
        row = dict(source_id="P133112", source="bdtns_remarks")
        ref = dict(type="comparison", key="bdtns:B000143", reference="06866")
        self.assertEqual(citation_scope(row, ref), "comparative_reference")
        self.assertEqual(citation_scope(row, dict(ref, type="collection_reference")), "collection")
        self.assertNotEqual(citation_scope(row, dict(ref, reference="p. 65")), "comparative_reference")
        self.assertNotEqual(citation_scope(dict(row, source_id="P111574"), ref), "comparative_reference")

    def test_work_qualification_without_a_printed_locator(self):
        checks = Cautions()
        key = "ebl:figulla1961catalogue"
        checks.register(dict(source_id="P000001", source="reviewed",
                             details=dict(qualifications=dict(works=[key]))))
        pub = dict(key=key, designation="CBT")
        self.assertEqual(checks.locator(self.row, pub, "confirmed"), "candidate")
        self.assertEqual(checks.locator(self.row, dict(pub, key="other"), "asserted",
                                        navigation_key=key), "candidate")
        self.assertEqual(checks.locator(self.row, dict(pub, key="other"), "confirmed"), "confirmed")
        self.assertEqual(checks.locator(dict(self.row, source_id="P000002"), pub, "asserted"), "asserted")
        self.assertEqual(checks.locator(self.row, pub, "unresolved"), "unresolved")

    def test_cross_catalogue_label_and_occurrence_key(self):
        checks = Cautions()
        checks.register(dict(source_id="P000001", source="reviewed",
            issues=[dict(kind="disputed_publication", key="cdli:52942", reference="200")],
            details=dict(qualifications=dict(references=[["citation:example", "T. 117"]]))))
        checks.qualify_labels([dict(self.row, source="cdli", publications=[
            dict(key="cdli:52942", designation="NG 2", reference="200")])])
        self.assertEqual(checks.label_status("P000001", "NG 2, 200", "confirmed"), "candidate")
        self.assertEqual(checks.label_status("P000001", "NG 2, 20", "confirmed"), "confirmed")
        pub = dict(key="louvre:example:bibliography:0", reference="T. 117")
        self.assertEqual(checks.locator(self.row, pub, "confirmed", navigation_key="citation:example"),
                         "candidate")
        self.assertEqual(checks.locator(self.row, pub, "confirmed", navigation_key="citation:other"),
                         "confirmed")


class PublicationReceipts(TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_only_the_photo_credited_to_a_disputed_key_is_qualified(self):
        url = "https://collections.peabody.yale.edu/search/Record/YPM-BC-002811"
        image = dict(kind="photo", status="asserted", url="https://example.org/a.jpg", credit_url=url)
        self.put("bdtns", [dict(source_id="P000001", identifiers=[
            dict(scheme="yale_peabody", value="YPM-BC-002811", status="candidate", url=url)],
            resources=[image, dict(image, url="https://example.org/b.jpg", credit_url=url[:-1]+"2")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            actual = c.db.execute("SELECT status FROM resource ORDER BY position")
            self.assertEqual([x[0] for x in actual], ["candidate", "asserted"])

    def test_surname_separator_is_only_normalized_in_the_parsed_field(self):
        source = dict(dataset="bdtns_works", key="bdtns:B007629", citation="Witzig. S., Les gouverneurs")
        self.assertEqual(parse_citation(source, [], False)["authors"], ["Witzig, S."])
        self.assertTrue(source["citation"].startswith("Witzig. S.,"))

    def test_scope_and_unavailable_endpoint_across_both_directions(self):
        url = "https://cdli.earth/publications/3"
        self.put("specialist", [dict(source_id="P000001", publications=[
            dict(key="cdli:3", designation="Legacy", reference="11", type="primary",
                 scope="historical", url=url)])])
        self.put("cdli_works", [dict(source="cdli", key="cdli:3", unavailable_url=url)])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            pub, = [x for x in c.get("P000001")["publications"] if x["work_key"] == "cdli:3"]
            self.assertEqual(pub["scope"], "historical")
            self.assertIsNone(pub["url"])
            self.assertEqual(pub["data"]["url"], url)
            claim, = [x for x in c.entry("P000001")["publications"] if x.get("work_key") == "cdli:3"]
            self.assertEqual(claim["scope"], "historical")
            self.assertNotIn("url", claim)
            self.assertEqual(c.work_tablets("cdli:3", reference="11"), ["P000001"])

    def test_receipt_must_match_body_and_url(self):
        path = self.root / "work-check-1.json"
        info = {"url":"https://cdli.earth/publications/1","status":404}
        path.write_text(json.dumps(info))
        self.assertEqual(list(cdli_works.details(self.root)), [(1, info, None)])
        body = b'{"id":2}'
        path.with_suffix(".gz").write_bytes(gzip.compress(body))
        info.update(status=200, sha256="stale")
        path.write_text(json.dumps(info))
        with self.assertRaisesRegex(ValueError, "Damaged"):
            list(cdli_works.details(self.root))
        info.update(sha256=hashlib.sha256(body).hexdigest())
        path.write_text(json.dumps(info))
        with self.assertRaisesRegex(ValueError, "Wrong CDLI"):
            list(cdli_works.details(self.root))

    def test_independent_publication_direction(self):
        records = list(read(self.src/"cdli.jsonl.gz"))
        records[0]["publications"][0].update(link_id=1234, type="primary")
        self.put("cdli", records)
        def artifact(n):
            return dict(id=n, entities_publication=dict(id=1233+n, entity_id=n, publication_id=1,
                        table_name="artifacts", publication_type="primary", exact_reference="20"))
        pub = dict(id=1, artifacts=[artifact(1),artifact(4)])
        cross = cdli_works.backlinks(pub, {}, {"P000001"})
        self.assertEqual(cross["outside"], ["P000004"])
        path = self.src/"cdli_works.json"
        path.write_text(json.dumps(dict(reverse=[cross])))
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(verify_backlinks(c.db, self.src)["cdli:1"]["links"], 1)
            cross["links"][0]["reference"] = "02"
            path.write_text(json.dumps(dict(reverse=[cross])))
            with self.assertRaisesRegex(ValueError, "Recheck publication"):
                verify_backlinks(c.db, self.src)
        pub["artifacts"][0]["entities_publication"]["entity_id"] = 4
        with self.assertRaisesRegex(ValueError, "Invalid publication link"):
            cdli_works.backlinks(pub, {}, {"P000001"})

    def test_inventory_range_and_item_entry_are_separate(self):
        context = dict(key="cdli:9", reference="p. 1", type="inventory_history")
        entry = dict(key="cdli:9", reference="p. 2, no. 37", type="historical_catalogue")
        self.put("istanbul_itt", [dict(source_id="P000001", scope="catalogue_entry",
                                publications=[context, entry]),
            dict(source_id="P000002", scope="inventory_range", publications=[context])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.work_tablets("cdli:9"), ["P000001"])
            self.assertEqual(c.work("cdli:9", reference="p. 1")["tablets"], [])
            self.assertEqual(c.work("cdli:9", include_candidates=True)["tablets"], ["P000001"])
            both = c.work_tablets("cdli:9", include_context=True, reference="p. 1")
            self.assertEqual(both, ["P000001", "P000002"])
            context, = [x for x in c.entry("P000002")["publications"] if x.get("work_key") == "cdli:9"]
            self.assertTrue(context["context_only"])
            self.assertEqual(c.db.execute("SELECT count(*) FROM work_tablet WHERE canonical_key='cdli:9'"
                                          ).fetchone()[0], 1)

    def test_printed_references_exclude_pdf_pages_and_embedded_comparisons(self):
        for raw, printed, wrong, source in (
                ("p. 232 (PDF p. 233), P100144", "p. 232", "p. 233", "relations_ast_cdli"),
                ("pp. 232–233 (PDF pp. 233–234), P100146", "pp. 232-233", "p. 232", "relations_ast_cdli"),
                ("II p. 56, table 28 (Arnold ABTR 2)", "II, table 28", "table 28", "sallaberger"),
                ("p. 13, p. 16, p. 102 f.", "p. 16", "p. 102", "edition_nsgu"),
                ("p. 41, §3.2.4 (Amherst p. 119)", "p. 41", "p. 119", "jagersma"),
                ("§6 p. 121", "p. 121", "p. 6", "relations_expenses"),
                ("p. 43, hand copy p. 71", "p. 71", "pl. 71", "aula_orientalis_bm"),
                ("Text 1, synopsis p. 1, register p. 18", "p. 18", "pl. 1", "american_hss4")):
            with self.subTest(reference=raw):
                self.assertTrue(reference_matches(raw, reference_term(printed), source=source))
                self.assertFalse(reference_matches(raw, reference_term(wrong), source=source))
        self.assertFalse(reference_matches("P111183", "p. 111183"))
        self.assertFalse(reference_matches("p. 23 - 28, no. 74", "p. 23"))
        self.assertFalse(reference_matches("p. 34, citing p. 5", "p. 5"))
        self.assertEqual(reference_term("pl. 001"), "pl. 1")
        self.assertEqual(split_reference("AST Ur III (CDLI) pp. 232–233"),
                         ("AST Ur III (CDLI)", "pp. 232–233"))

    def test_explicit_citation_queries_stay_typed(self):
        self.assertEqual(split_reference("NG 2, 200"), ("NG 2","200"))
        self.assertIsNone(split_reference("BM 12561"))
        self.assertTrue(reference_matches("381 (pl. 143)", "381", "HLC 3"))
        self.assertFalse(reference_matches("381 (pl. 143)", "143", "HLC 3"))
        self.assertTrue(reference_matches("65 & 66", "65", "CTPSM I"))
        self.assertFalse(reference_matches("65–66", "65", "CTPSM I"))
        self.assertFalse(reference_matches("65 & 66", "65", "Unknown"))
        self.assertEqual(reference_term("vol. II p. 79"), reference_term("II, p. 79"))
        self.assertNotEqual(reference_term("II p. 79"), reference_term("p. 79"))
        self.assertNotEqual(reference_term("II p. 79"), reference_term("II, pl. 79"))
        self.assertNotEqual(reference_term("p. 79"), reference_term("no. 79"))
        self.assertNotEqual(reference_term("p. 79"), reference_term("p. 79?"))
        self.put("cdli_works", [dict(source="cdli", key="cdli:1", designation="TEST",
                                  authors=["D. Scholar"], year="2011", title="Some examples")])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve("TEST, no. 020"), "P000001")
            self.assertEqual(c.resolve("cdli:1 20"), "P000001")
            self.assertEqual(c.work_tablets("cdli:1", reference="nr. 20"), ["P000001"])
            self.assertFalse(c.find("cdli:1 p. 20"))
            self.assertFalse(c.find("TEST, no. 020", field="museum_no"))
            self.assertFalse(c.find("cdli:1 21"))
            self.assertFalse(c.find("TEST, no. 20?"))

    def test_number_volume_title_and_item_with_same_digits(self):
        self.put("cdli_works", [dict(source="cdli", key="cdli:98", designation="SAT 2/3"),
                                dict(source="cdli", key="cdli:99", designation="SAT 2")])
        self.put("oracc", [dict(source_id="P000001", publications=[
                 dict(key="cdli:99", designation="SAT 2, 0003", reference="0003")]),
                 dict(source_id="P000002", publications=[
                 dict(key="cdli:98", designation="SAT 2/3", reference="no. 20")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve("SAT 2, 3"), "P000001")
            self.assertEqual(c.resolve("SAT 2 3"), "P000001")
            self.assertEqual(c.resolve_work("SAT 2/3"), "cdli:98")
            self.assertEqual([x["source_id"] for x in c.find("SAT 2/3")], ["P000002"])

    def test_scan_reference_is_distinct_from_item_and_scan_index(self):
        self.put("cdli_works", [dict(source="cdli", key="cdli:9", designation="Berens")])
        self.put("literature_pages", [dict(source_id=pid, publication_id=9,
            reference=ref, url=f"https://example.org/{ref}",
            details=dict(scan_index=171, section="corrections", **fields)) for pid, ref, fields in (
               ("P000001", "042", {"printed_page":152, "part":"II"}),
               ("P000002", "152", {"printed_plate":"VI"}),
               ("P000003", "078", {"printed_page":"vi"}))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve("Berens p. 152"), "P000001")
            self.assertEqual(c.resolve("Berens no. 152"), "P000002")
            self.assertEqual(c.resolve("Berens pl. VI"), "P000002")
            self.assertEqual(c.resolve("Berens p. vi"), "P000003")
            self.assertFalse(c.find("Berens p. 171"))
            self.assertEqual(c.work_tablets("cdli:9", reference="II, p. 152"), ["P000001"])
            self.assertFalse(c.work_tablets("cdli:9", reference="I, p. 152"))
            self.assertEqual(c.work("cdli:9", reference="p. 152")["tablets"], ["P000001"])

    def test_cdli_publication_and_object_key_collision(self):
        self.put("cdli", [dict(source_id=pid, details=dict(snapshot="base"),
                              identifiers=[dict(scheme="cdli", value=pid)],
                              publications=([dict(key="cdli:000001", designation="S",
                                                  reference="42")] if pid == "P000003" else []))
                          for pid in ("P000001","P000002","P000003")])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve("CDLI 000001"), "P000001")
            self.assertEqual([x["source_id"] for x in c.find("cdli:000001")], ["P000001","P000003"])
            with self.assertRaises(ValueError):
                c.resolve("cdli:000001")
            self.assertEqual(c.work_tablets("cdli:000001"), ["P000003"])

    def test_ebl_locator_cannot_become_a_volume(self):
        entry = dict(key="ebl:MVN_9", type="discussion", designation="MVN",
                     series="Materiali per il Vocabolario Neosumerico", series_number="9")
        self.put("ebl", [dict(source_id="P000001", publications=[dict(entry, reference="19")]),
                         dict(source_id="P000002", publications=[dict(entry, type="copy", reference="no. 19")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertFalse(c.find("MVN 19"))
            self.assertFalse(c.find("MVN no. 19"))
            self.assertEqual(c.resolve("MVN 9 no. 19"), "P000002")
            self.assertEqual(c.resolve("MVN 9, 19"), "P000002")
            self.assertEqual(c.work_tablets("ebl:MVN_9", reference="no. 19"), ["P000002"])
            self.assertEqual(c.work("ebl:MVN_9", reference="no. 19")["tablets"], ["P000002"])
            self.assertEqual(c.work_tablets("ebl:MVN_9", reference="19"), ["P000001","P000002"])
            claims = c.entry("P000001")["publications"]
            self.assertEqual([p["series_designation"] for p in claims if p.get("work_key") == "ebl:MVN_9"],
                             ["MVN 9"])

    def test_literal_title_on_one_tablet_can_conceal_other_citations(self):
        self.put("cdli_works", [dict(source="cdli", key="cdli:9", designation="TEST",
                                     title="Texts in a collection")])
        self.put("cdli", [dict(source_id=pid, details=dict(snapshot="base"), publications=[
            dict(key="cdli:9", type="cataloguing", designation=label, reference=number)])
            for pid, label, number in (("P000001","TEST","1"), ("P000002","Other title","2"))] +
            [dict(source_id="P000003", details=dict(snapshot="base"))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual([x["source_id"] for x in c.find("TEST")], ["P000001","P000002"])
            with self.assertRaises(ValueError):
                c.resolve("TEST")
            self.assertEqual(c.resolve("TEST, no. 2"), "P000002")

    def test_shared_page_returns_short_and_detailed_labels_on_separate_tablets(self):
        self.put("cdli_works", [dict(source="cdli", key="cdli:9", designation="CBT 2",
                                     title="Catalogue of the Babylonian Tablets")])
        def claim(ref):
            return dict(key="cdli:9", type="cataloguing", designation="CBT 2", reference=ref)
        self.put("cdli", [dict(source_id=pid, details=dict(snapshot="base"), publications=pubs)
                           for pid, pubs in (
                               ("P000001", [claim("p. 188"), claim("p. 1881")]),
                               ("P000002", [claim("p. 188, BM 20992,a")]),
                               ("P000003", [claim("188"), claim("pl. 188 no. 2"), claim("p. 188?"),
                                            claim("p. 188–190"), claim("II, p. 188")]))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve_work("CBT II"), "cdli:9")
            page = ["P000001", "P000002"]
            self.assertEqual([x["source_id"] for x in c.find("CBT II, p. 188")], page)
            self.assertEqual(c.work_tablets("cdli:9", reference="p. 188"), page)
            self.assertEqual(c.work("cdli:9", reference="p. 188")["tablets"], page)
            self.assertEqual(c.work_tablets("cdli:9", reference="pl. 188"), ["P000003"])
            self.assertEqual(c.work_tablets("cdli:9", reference="188"), ["P000003"])
            self.assertEqual(c.resolve("CBT II, pl. 188"), "P000003")

    def test_shared_heading_keeps_both_scopes_in_either_order(self):
        item = dict(type="cataloguing", key="cdli:17906", designation="ITT II/1", reference="p. 5, no. 617")
        span = dict(item, type="inventory_history", reference="p. 1")
        self.put("istanbul_itt", [dict(source_id=pid, details={"scope":"catalogue_entry"}, publications=pubs)
                                 for pid, pubs in (("P000001",[item,span]),("P000002",[span,item]))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            hits = c.find("ITT II/1", field="publication")
            self.assertEqual(len(hits), 2)
            for hit in hits:
                self.assertEqual({m["scope"] for m in hit["matches"]}, {"inventory_range","catalogue_entry"})

    def test_inventory_ranges_keep_their_own_scope(self):
        item = dict(type="inventory", key="cdli:9", reference="p. 10, inv. 52")
        span = dict(item, reference="p. 10, inv. 52–59")
        self.put("europe_mah", [
            dict(source_id="P000001", basis="listed_inventory", publications=[item]),
            dict(source_id="P000002", basis="inventory_range", details={"scope":"component"},
                 publications=[span])])
        self.put("europe_rylands", [dict(source_id="P000003", publications=[span])])
        self.put("american_hoffman", [dict(source_id="P000003", publications=[
            dict(span, type="catalogue_range"), dict(item, type="discussion", key="cdli:10")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.work_tablets("cdli:9"), ["P000001"])
            self.assertEqual(c.work_tablets("cdli:10"), ["P000003"])
            self.assertEqual(c.work_tablets("cdli:9", include_context=True),
                             ["P000001", "P000002", "P000003"])
            self.assertTrue(all(x["scope"] == "inventory_range" for x in
                c.work("cdli:9", include_context=True)["references"] if x["context_only"]))

    def test_cdli_empty_locator_preserves_the_original(self):
        self.put("cdli", [dict(source_id=f"P{i:06d}", details={"snapshot":"base"},
                              publications=[dict(key="cdli:9", designation="CBT 3",
                                                 type="history", reference=",")])
                          for i in range(1,4)])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(len(c.work_tablets("cdli:9")), 3)
            self.assertFalse(c.work_tablets("cdli:9", reference=","))
            x, = [x for x in c.entry("P000001")["publications"] if x.get("work_key") == "cdli:9"]
            self.assertNotIn("reference", x)
            self.assertEqual(x["source_reference"], ",")
            self.assertEqual(x["locator_status"], "no locator supplied")

    def test_source_links_and_ranges_do_not_resolve_as_items(self):
        url = "https://example.org/concordance.xlsx"
        self.put("europe_truro", [dict(source_id="P000001",
            identifiers=[dict(scheme="truro", value="01", url=url)])])
        self.put("europe_ctpsm", [dict(source_id="P000002", basis="inventory_range",
            publications=[dict(key="cdli:9", type="inventory", designation="Guide 9",
                               reference="p. 10, inv. 52–59")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for label, pid in [(url, "P000001"), ("Guide 9", "P000002")]:
                self.assertEqual([x["source_id"] for x in c.find(label)], [pid])
                with self.assertRaises(ValueError):
                    c.resolve(label)
            self.assertEqual(verify_identifier_urls(c)["reference_only_urls"], 1)

    def test_title_ending_in_volume_and_explicit_page(self):
        self.put("cdli_works", [dict(source="cdli", key="cdli:9",
                                    designation="Test Register 29/30")])
        self.put("afo", [dict(source_id="P000001", publications=[
            dict(type="register_entry", key="cdli:9", reference="p. 438")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve("Test Register 29/30, p. 438"), "P000001")
            self.assertFalse(c.find("Test Register 29/30 pl. 438"))
            self.assertFalse(c.find("Test Register 29/30 no. 438"))
            self.assertFalse(c.find("Test Register 29/30 p. 438?"))


class Resources(TestCase):
    def test_resource_type_and_access_are_independent(self):
        self.assertEqual(cdli_media.TYPES["3D model"], "model_3d")
        for kind, url, access in [
            ("model_3d","https://example.org/model.ply","file"),
            ("model_3d","https://sketchfab.com/models/abc","viewer"),
            ("photo","https://www.ebl.lmu.de/api/fragments/BM.123/photo","image_service"),
            ("photo","https://commons.wikimedia.org/wiki/File:BM.123.jpg","record"),
            ("hand_copy","https://example.org/book.pdf#page=42","publication_page"),
            ("photo","https://cdli.earth/P123456//P123456","invalid")]:
            self.assertEqual(resource_access(dict(kind=kind, url=url)), access)
