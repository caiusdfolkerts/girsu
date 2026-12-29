import gzip
import json
from pathlib import Path
import unittest
from urllib.request import Request
from unittest.mock import patch

from enrichment.acquire.louvre import (BASE, NoRedirect, check_access, fetch, inventory, evidence,
                                        attribution_review, photograph, review_components)
from enrichment.acquire.robots import parse_robots


class LouvreTest(unittest.TestCase):
    def test_metadata_access(self):
        url = BASE + "cl010159102.json"
        policy = "User-agent: *\nDisallow: /search/export\nUser-agent: GPTBot\nDisallow: /*.jpg$\n"
        check_access(parse_robots(policy), url)
        with patch("enrichment.acquire.louvre.download_bytes") as download:
            for deny in ("Disallow: /*.json$", "Disallow: /ark:/*", "Crawl-delay: 5", "Request-rate: 1/5"):
                with self.assertRaises(PermissionError):
                    fetch(url, None, parse_robots(policy + deny))
            with self.assertRaises(ValueError):
                fetch(BASE + "cl010159102.jpg", None, parse_robots(policy))
            download.assert_not_called()
        with self.assertRaises(PermissionError):
            NoRedirect().redirect_request(Request(url), None, 302, "", {}, BASE + "cl010159102.jpg")

    def test_inventory(self):
        self.assertEqual(inventory("AO 02422"), "AO 2422")
        self.assertEqual(inventory("AO 13003A"), "AO 13003a")
        self.assertNotEqual(inventory("AO 02436bis ?"), inventory("AO 2436"))
        self.assertNotEqual(inventory("AO 00447+ AO 00448"), inventory("AO 447"))

    def test_photo_requires_face_label(self):
        no_face = photograph({"type": "", "urlImage": "test", "position": 0})
        self.assertNotIn("face", no_face)
        self.assertEqual(no_face["position"], 0)
        self.assertEqual(photograph({"type": "verso", "urlImage": "test"})["face"], "reverse")

    def test_contradiction(self):
        data = {"arkId": "cl010151815", "url": BASE + "cl010151815",
                "collection": "Département des Antiquités orientales",
                "objectNumber": [{"type": "Numéro principal", "value": "AO 27506"}],
                "bibliography": [{"bibliographyDetail": "DAS 311"}]}
        item = {"id": 109033, "museum_no": "AO 27506", "designation": "DAS 312"}
        self.assertEqual(evidence(item, data, "test")["status"], "candidate")
        item["museum_no"] = "AO 27507"
        with self.assertRaises(ValueError):
            evidence(item, data, "test")

    def test_findspot_disputed_but_concordance_checked(self):
        data = {"arkId": "cl010166146", "url": BASE + "cl010166146",
                "collection": "Département des Antiquités orientales", "placeOfDiscovery": "Drehem",
                "title": "tablette", "dateCreated": [{"text": "Ur III : Shulgi"}],
                "objectNumber": [{"type": "Numéro principal", "value": "AO 5497"},
                                 {"type": "Numéro catalogue", "value": "TCL 2,5497"}],
                "bibliography": [{"bibliographyDetail": "TCL 2, pl.10"}]}
        item = {"id": 131587, "museum_no": "AO 05497", "designation": "TCL 02, 5497",
                "dates_referenced": "Šulgi.34.05.00", "artifact_type": {"artifact_type": "tablet"}}
        row = evidence(item, data, "test")
        self.assertEqual(row["status"], "confirmed")
        self.assertEqual(row["object"]["provenience_status"], "candidate")
        self.assertEqual(row["issues"][0]["kind"], "findspot_review")
        for change in (dict(dateCreated=[{"text": "Ur III"}]), dict(placeOfDiscovery="Suse"),
                       dict(objectNumber=data["objectNumber"][:1]),
                       dict(bibliography=[{"bibliographyDetail": "TCL 2, pl.10", "comparison": True}])):
            self.assertEqual(evidence(item, {**data, **change}, "test")["status"], "candidate")

    def test_attribution_difference_preserves_ambiguity(self):
        cdli = dict(dates_referenced="Šulgi.00.00.00", period={"name": "Ur III"})
        self.assertIn("Gudea", attribution_review(cdli, ["Néo-sumérien : Gudea"])["detail"])
        self.assertIn("Šulgi", attribution_review(cdli, ["Dynastique archaïque (?)"])["detail"])
        for labels in ([], ["Néo-sumérien"], ["Akkad", "Ur III (?)"], ["Ur III : Shulgi"]):
            self.assertIsNone(attribution_review(cdli, labels))

    def test_components_require_concordant_labels_and_roles(self):
        item = dict(museum_no="AO 27549", designation="DAS 363", accession_no="AOTc 363")

        def part(mark, title):
            return dict(status="candidate", details=dict(scope="component"),
                        object=dict(museum_no=mark, type=title),
                        issues=[dict(kind="component_scope")],
                        publications=[dict(reference="DAS 363", type="edition"),
                                      dict(reference="T. 198", type="bibliography")])

        a = part("AO 27549 A", "enveloppe de tablette")
        a["object"]["excavation_no"] = "AOTc 363"
        b = part("AO 27549 B", "tablette")
        review_components(item, [a])
        self.assertEqual(a["status"], "candidate")
        b["publications"][1]["type"] = "comparison"
        review_components(item, [b, a])
        self.assertEqual(b["status"], "candidate")
        b["publications"][1]["type"] = "bibliography"
        review_components(item, [b, a])
        self.assertEqual([a["status"], b["status"]], ["confirmed"] * 2)

    def test_component_identities_and_competing_inventories(self):
        path = Path(__file__).parents[1] / "evidence/louvre.jsonl.gz"
        with gzip.open(path, "rt", encoding="utf-8") as file:
            rows = [json.loads(line) for line in file]
        for pid, count in (("P108810", 2), ("P109077", 2), ("P226530", 1), ("P226980", 2)):
            parts = [r for r in rows if r["source_id"] == pid]
            self.assertEqual(len(parts), count)
            self.assertTrue(all(r["status"] == "confirmed" and r["details"]["scope"] == "component"
                                for r in parts))
        for pid in ("P109016", "P226944", "P227480", "P315454", "P315455"):
            self.assertEqual({r["status"] for r in rows if r["source_id"] == pid}, {"candidate"})
        suffix, = [r for r in rows if r["source_id"] == "P109016"]
        self.assertNotIn("scope", suffix["details"])
        self.assertEqual(suffix["issues"][0]["kind"], "inventory_suffix")
        self.assertEqual({r["source_id"] for r in rows if r["object"].get("provenience_status") == "candidate"},
                         {"P127286", "P131587", "P131600"})

    def test_p109033(self):
        path = Path(__file__).parents[1] / "evidence/louvre.jsonl.gz"
        with gzip.open(path, "rt", encoding="utf-8") as file:
            rows = [json.loads(line) for line in file]
        keys = [(x["source_id"], x["url"]) for x in rows]
        self.assertEqual(keys, sorted(set(keys)))
        parts = [x for x in rows if x["source_id"] == "P109131"]
        self.assertEqual([x["object"]["museum_no"] for x in parts], ["AO 27580 A", "AO 27580 B"])
        self.assertTrue(all(x["details"]["scope"] == "component" for x in parts))
        row = next(x for x in rows if x["source_id"] == "P109033")
        self.assertEqual(row["url"], BASE + "cl010151815")
        self.assertEqual(row["object"]["excavation_no"], "AOTc 311")
        self.assertEqual(row["publications"][0]["reference"], "DAS 311")
        self.assertEqual(row["resources"][0]["position"], 0)
        self.assertNotIn("face", row["resources"][0])
