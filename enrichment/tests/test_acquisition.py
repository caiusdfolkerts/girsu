"""Focused regressions for bulk sources and a sample from the supplied data."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from enrichment.common import ROOT, read
from enrichment.acquire import cdli, cdli_assets, cdli_inputs, cdli_media, cdli_works, corpus
from enrichment.acquire.zenodo_more import concordance
from enrichment.reconcile import Cautions, locator_map


class TestSources(unittest.TestCase):
    def test_scoped_bdt_numbers(self):
        for raw, number, status in (
            ("028614", "028614", "asserted"), ("28614", "028614", "candidate"),
            ("028614 dup?", "028614", "candidate"), ("missing", "missing", "unresolved")
        ):
            issues = []
            result = cdli.identifier({"id":1, "external_resource_key":raw,
                                      "external_resource":{"abbrev":"BDTNS", "id":1}}, issues)
            self.assertEqual((result["value"], result["status"]), (number, status))
            if status == "unresolved":
                self.assertNotIn("url", result)
            else:
                self.assertTrue(result["url"].endswith("="+number))
            self.assertEqual(bool(issues), status != "asserted")

    def test_asset_search_inclusive_boundary(self):
        pages = {1:[1, 2], 2:[2, 3], 3:[8, 8], 4:[9,10], 5:[10,11]}
        requests = []
        def page(number):
            requests.append(number)
            return pages[number]
        observed, missing = cdli_assets.visit({2,10}, page, 5, priority={10})
        self.assertEqual(missing, [])
        self.assertEqual(set(observed), set(pages))
        self.assertEqual(requests[:2], [3,4])
        with self.assertRaises(ValueError):
            cdli_assets.visit({1}, lambda n:[2,1], 1)

    def test_media_binding(self):
        source = "https://cdli.mpiwg-berlin.mpg.de/dl/photo/P109033.jpg"
        self.assertEqual(cdli_media.media_url(source,"P109033"),
                         ("https://cdli.earth/dl/photo/P109033.jpg", "photo"))
        for bad in (source.replace("9033","9034"), source.replace("9033","90331"),
                    source.replace("/photo/","/photo/../"), source.replace("cdli.", "untrusted.")):
            with self.assertRaises(ValueError):
                cdli_media.media_url(bad,"P109033")

    def test_suspect_measurement_is_never_rewritten(self):
        issues = []
        obj = cdli.physical({"museum_no":"LB 5175","height":"223416.0","thickness":"55143.0"},issues)
        self.assertEqual(obj["dimensions"]["height"], "223416.0")
        self.assertEqual(obj["dimensions_status"], "candidate")
        self.assertIn("cdli_dimension_outlier", {i["kind"] for i in issues})

    def test_incomplete_or_wrong_text_does_not_make_an_edition(self):
        for text, expected in (("", None), ("&P000002 = other\n1. foo",None),
                               ("&P000001 = test\n@tablet","atf_metadata"),
                               ("&P000001 = test\n@obverse\n1. test","transliteration")):
            row = cdli_inputs.project({"id":1, "inscription":{"id":2,"artifact_id":1,"atf":text}})
            self.assertNotIn("atf", row["inscription"])
            res, _ = cdli.text_links(row, [])
            self.assertEqual(res[0]["kind"] if res else None, expected)

    def test_comment_pointers_vs_joins(self):
        text = "&P000001\n# see P000003\n$ fragments join to P000002\n1. P000004\n# P000001"
        self.assertEqual([(i["kind"],i["target"]) for i in corpus.atf_references("P000001",text)],
                         [("atf_cross_reference","P000003"), ("fragment_join","P000002")])

    def test_disputed_identifiers_and_component_status(self):
        row = dict(source="bm", source_id="P000001", status="confirmed", issues=[
            {"kind":"bm_link_inventory_conflict","value":"W_a"},
            {"kind":"bm_link_inventory_conflict","value":"W_b","component_registration_confirmed":True},
            {"kind":"source_inventory_conflict","value":"MLC 00234 = BC 000567"}])
        c = Cautions()
        c.register(row)
        self.assertEqual(c.identifier(row, {"scheme":"bm","value":"W_a"})[1], "candidate")
        self.assertEqual(c.identifier(row, {"scheme":"bm","value":"W_b"})[1:],("confirmed","component"))
        self.assertEqual(c.identifier(row, {"scheme":"ebl","value":"MLC.234"})[1], "candidate")
        self.assertEqual(c.inventory(row, "museum_no","BC 567"), "candidate")

    def test_edition_keys(self):
        self.assertFalse(cdli_works.valid_isbn("2-86538-144-0"))
        self.assertTrue(cdli_works.valid_isbn("978-0-306-40615-7"))
        self.assertFalse(locator_map([{"source":"cdli", "publications":[
            {"key":"cdli:1","designation":"Test 1","reference":"3"},
            {"key":"cdli:2","designation":"Test 1","reference":"03"}]}]))

    def test_publication_registry_with_no_number_is_not_a_work_link(self):
        publication = dict(id=1776687, external_resources=[
            dict(id=462394, external_resource=dict(abbrev="JSTOR", base_url="https://www.jstor.org/stable/"))])
        doc = cdli_works.normalize(publication, {})
        self.assertNotIn("identifiers", doc)
        self.assertEqual(doc["issues"], [dict(kind="incomplete_publication_identifier",
                                             scheme="jstor", link_id=462394)])

    def test_concordance_requires_both_column_values(self):
        pages = [""]*18 + ["Amherst 64 001598 P100902\n19",
                            "BDTNS 196758 196758 —\n20","21","22"]
        self.assertEqual(list(concordance(pages)), [("P100902","001598","Amherst 64",19)])


class TestPackagedCase(unittest.TestCase):
    @staticmethod
    def records(name, pid):
        return [r for r in read(ROOT / "evidence" / f"{name}.jsonl.gz") if r["source_id"] == pid]

    def test_p109033(self):
        pid = "P109033"
        local, = self.records("girsu", pid)
        self.assertEqual(local["details"]["atf"]["numbered_lines"], 10)
        catalog, = self.records("cdli", pid)
        self.assertIn(("bdtns","028614"), {(i["scheme"],i["value"]) for i in catalog["identifiers"]})
        self.assertIn(("cdli:16269","311"), {(p["key"],p["reference"]) for p in catalog["publications"]})
        museum, = self.records("louvre", pid)
        self.assertEqual(museum["object"]["museum_no"],"AO 27506")
        self.assertIn("cl010151815", museum["url"])
        self.assertTrue(any(x.get("credit") for x in museum["resources"] if x["kind"] == "photo"))
        self.assertTrue(any(r["status"]=="confirmed" and "028614" in r["url"]
                            for r in self.records("bdtns",pid)))
        digital, = self.records("cdli_media", pid)
        self.assertTrue({"photo","hand_copy"}.issubset({r["kind"] for r in digital["resources"]}))

    def test_dummy_seal_is_not_a_neighbour(self):
        seen = 0
        for row in read(ROOT / "evidence/cdli.jsonl.gz"):
            for rel in row.get("relations", ()):
                self.assertNotIn(rel["target"], ("P533185","S999999"))
                seen += 1
        self.assertGreater(seen, 0)
