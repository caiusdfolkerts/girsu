"""Tests for catalogue lookups independent of page retrieval and text similarity."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import requests

from enrichment.common import read
from enrichment.acquire import afo, bdtns, bdtns_crosswalk, ebl, ebl_index, ebl_media


class ReaderStub:
    def __init__(self):
        self.positions = []

    def request(self, route, params, **kwargs):
        self.positions.append((params["offset"], params["limit"]))
        response = requests.Response()
        span = range(params["offset"], min(15, params["offset"] + params["limit"]))
        response.url = "https://www.ebl.lmu.de/api/" + route
        if 5 in span:
            response.status_code = 500
            response.raise_for_status()
        response.status_code = 200
        response._content = b"fixture"
        response.json = lambda: {"items":[{"museumNumber":{"prefix":"BM","number":str(i+1)}}
                                           for i in span], "totalDocuments":15}
        return response


class TestIndexes(unittest.TestCase):
    def test_partial_server_failure_isolated_and_resumable(self):
        reader = ReaderStub()
        with TemporaryDirectory() as tmp, patch.object(ebl_index, "Reader", return_value=reader), \
                patch.object(ebl_index, "SIZE", 8), patch("builtins.print"):
            cache = Path(tmp)
            ebl_index.harvest(cache, {})
            files = cache / "search" / "ur3"
            self.assertTrue((files / "000005.gap.json").exists())
            observed = []
            for page in sorted(files.glob("*.jsonl.gz")):
                rec = next(read(page))
                observed.extend(range(rec["offset"], rec["offset"] + rec["length"]))
            self.assertEqual(observed, [i for i in range(15) if i != 5])
            reader.positions.clear()
            ebl_index.harvest(cache, {})
            self.assertEqual(reader.positions, [])
            ebl_index.harvest(cache, {}, retry_gaps=True)
            self.assertEqual(reader.positions, [(5, 1)])

    def test_inventory_leads(self):
        items = {"OIM A0123a":"ISACM-A.123.A", "BM 0123a":"BM.123.A",
                 "Ashm. 1911-00123":"Ashm-1911.123", "LB 0123":"LB.123"}
        for label, key in items.items():
            self.assertEqual(ebl.museum_key(label), key)
        self.assertIsNone(ebl.museum_key("OIM A00123 + A0124"))
        links = {}
        ebl.add_candidates(links, {"P000001":{"museum_no":"LB 0123"},
                                    "P000002":{"museum_no":"LB 123"}}, {"LB.123"})
        self.assertEqual(links, {})

    def test_public_photo_is_bound_to_fragment(self):
        item = {"url":"/media/a/file?fragment=BM.15030", "mimeType":"image/jpeg","width":2956}
        value = ebl_media.representation(item, "a", "BM.15030")
        self.assertEqual(value["width"], 2956)
        self.assertEqual(value["url"], ebl_index.PREFIX + item["url"].lstrip("/"))
        for mid, key in [("b", "BM.15030"), ("a", "BM.1503")]:
            with self.assertRaises(ValueError):
                ebl_media.representation(item, mid, key)

    def test_image_terms_stay_distinct_from_museum_terms_and_grant_credits(self):
        notice = "Copyright: Funded by a grant. Published under a CC BY NC 4.0 license."
        original = {"url": "/media/a/file?fragment=BM.26832", "mimeType": "image/jpeg"}
        item = dict(id="a", representations=dict(original=original), type="PHOTO", attribution=notice)
        image = ebl_media.resource("BM.26832", item)
        self.assertEqual(image["credit"], notice)
        self.assertEqual(image["rights_source"], "eBL image attribution")
        self.assertEqual(image["rights"], "CC BY NC 4.0")
        self.assertEqual(image["museum_rights"], "CC BY-NC-SA 4.0")
        funding = "Copyright: Funding provided by a grant"
        self.assertIsNone(ebl_media.image_notice(funding))
        museum = ebl_media.resource("BM.26832", dict(item, attribution=funding))
        self.assertEqual(museum["rights_source"], "eBL museum terms")
        self.assertNotIn("museum_rights", museum)
        yale = "Copyright: Yale Babylonian Collection (Peabody Museum)"
        self.assertEqual(ebl_media.image_notice(yale), yale)
        jena = "Copyright: Friedrich-Schiller-Universität Jena, CC-BY-NC-SA 4.0"
        self.assertEqual(ebl_media.image_notice("Artist: N. Gu\n" + jena), "CC-BY-NC-SA 4.0")
        self.assertIsNone(ebl_media.image_notice("Artist: N. Gu"))

    def test_page_and_number_are_different(self):
        self.assertEqual(list(afo.numbers("DAS", "0311")), ["DAS 311"])
        self.assertEqual(list(afo.numbers("DAS", "p. 311")), [])
        self.assertEqual(list(afo.numbers("MVN 3", "pl. 12")), [])
        self.assertIn("ITT II 761", afo.numbers("ITT 2", "761"))

    def test_discussion_cannot_be_promoted_on_a_journal_number(self):
        def find(citation, text="ITT 3, 5335"):
            record = {"discussedBy":citation, "page":"453", "afoNumber":"AfO 27"}
            return afo.discussion(record, text, "https://example.org", afo.headings(), [])
        self.assertNotIn("key", find("Yoshikawa, ASJ 9, 303."))
        self.assertNotIn("key", find("Yoshikawa, ASJ 9, 302f."))
        self.assertEqual(find("Yoshikawa, ASJ 9, 299.")["reference"], "p. 299")
        self.assertNotIn("key", find("Bauer, WZKM 810, 275"))
        self.assertNotIn("key", find("Notizia, Or 75, 315."))
        self.assertEqual(find("Notizia, Or 75, 328.")["key"], "hdl:11585/796320")
        entry = find("Steinkeller, ZA 75, 43")
        self.assertEqual((entry["key"], entry["reference"], entry["cited_as"]),
                         ("cdli:1642597", "p. 43", "43"))
        self.assertEqual(find("Radner, AION Suppl. 80 Nr. 32.", "AAS 171")["key_status"], "candidate")

    def test_register_volume_and_page_are_not_a_tablet_number(self):
        registers = {"afo:register:AfO 29": {"abbreviation":"AfO 29/30", "pages":"336-448"}}
        issues = []
        entry = dict(afoNumber="AfO 29", page="433")
        result = afo.register_entry(entry, "example", "https://example.org", registers, issues)
        self.assertEqual((result["designation"], result["series"]), ("AfO 29", "AfO 29/30"))
        self.assertEqual((result["cited_as"], result["reference"]), ("433", "p. 433"))
        self.assertFalse(issues)
        bad = afo.register_entry(dict(entry, page="449"), "example", "https://example.org", registers, issues)
        self.assertEqual(bad["reference_status"], "candidate")
        self.assertEqual(issues[0]["kind"], "register_page_outside_range")

    def test_disputed_publication_extent_does_not_change_the_locator(self):
        entry = dict(discussedBy="Fransos, OrAn 16, 137ff.", page="453", afoNumber="AfO 27")
        result = afo.discussion(entry, "MVN 6, 157", "https://example.org", afo.headings(), [])
        self.assertEqual(result["reference"], "137ff.")
        article, = [a for a in afo.articles() if a["key"] == result["key"]]
        self.assertTrue(result["key"].startswith("citation:"))
        self.assertNotIn("pages", article)
        self.assertEqual(len(article["details"]["sources"]), 2)

    def test_index_observation_is_separate_from_cdli(self):
        from collections import defaultdict
        c = dict(P000001="X 123")
        data = {"123456":{(("P000001",),"X 00123"):{"index":1}}}
        row, = bdtns_crosswalk.crosswalk(c, {"P000001":{"654321"}}, defaultdict(set), data, {})
        self.assertEqual(row["status"],"confirmed")
        self.assertEqual(row["identifiers"][0]["value"], "123456")
        self.assertEqual(row["issues"][0]["kind"], "bdtns_index_alternative")
        data = {"123456":{((),"X 00123"):{"index":1}}}
        row, = bdtns_crosswalk.crosswalk(c, defaultdict(set), defaultdict(set), data, {})
        self.assertEqual(row["status"],"candidate")

    def test_external_lead_may_point_to_a_combined_record(self):
        holdings = {"P134298": "LB 0270 & 0414", "P543834": "LB 0414"}
        page = {"object": {"museum_no":"LB 270 & LB 0414"},
                "details":{"linked_p_ids":["P134298"]},
                "identifiers":[{"scheme":"bdtns","value":"014503"}]}
        a, b = bdtns.assignments(page, holdings, {"P134298":"014503"},
                                 bdtns.museum_index(holdings), additional={"P543834":{"ebl"}})
        self.assertEqual(a["status"], "confirmed")
        self.assertEqual(b["status"], "candidate")
        self.assertEqual(b["details"]["additional_sources"], ["ebl"])
        self.assertEqual(b["issues"][0]["kind"], "cross_reference_conflict")
