"""Registry and locator checks for publicly linked bibliographic evidence."""
import gzip
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "acquire"))
from literature_match import isbn, normalize
from literature_pages import ct_plate, locators
from literature_access import PublicAccess


def evidence(name):
    with gzip.open(ROOT / "evidence" / f"{name}.jsonl.gz") as src:
        return [json.loads(line) for line in src]


class LiteratureTests(unittest.TestCase):
    def test_scan_policies_include_query_and_redirect(self):
        client = Mock(headers={})
        policy = Mock(status_code=200, content=b"User-agent: *\nDisallow: /*?restricted=*\nCrawl-delay: 9")
        # A query disallowed by wildcard must never be sent.
        client.get.return_value = policy
        access = PublicAccess(5, client)
        with self.assertRaises(SystemExit):
            access.get("https://archive.org/download/item", params={"restricted": "1"})
        self.assertEqual(client.get.call_count, 1)
        redirect = Mock(status_code=302, is_redirect=True,
                        headers={"Location": "https://images.archive.org/photo/secret.jp2"})
        blocked = Mock(status_code=200, content=b"User-agent: *\nDisallow: /*.jp2$")
        client.get.side_effect = [redirect, blocked]
        with patch("literature_access.time.sleep") as delay, self.assertRaises(SystemExit):
            access.get("https://archive.org/download/item")
        delay.assert_called_once_with(9)
        self.assertEqual(client.get.call_count, 3)
        self.assertEqual(client.get.call_args.args[0], "https://images.archive.org/robots.txt")

    def test_isbn(self):
        self.assertEqual(isbn("0-7141-1139-2"), "0714111392")
        self.assertEqual(isbn("978-90-6258-065-1"), "9789062580651")
        self.assertEqual(isbn("0-8049-1958-X"), None)
        self.assertIsNone(isbn("2-86538-144-0"))
        self.assertIsNone(isbn("88-00-08428-4"))

    def test_diacritics(self):
        self.assertEqual(normalize("Ĝirsu–Lagaš"), normalize("Ĝirsu/Lagaš"))
        self.assertNotEqual(normalize("TCTI 1"), normalize("TCTI 2"))

    def test_plate_offsets(self):
        self.assertEqual(ct_plate(15969, "pl. 05-06, BM 012934")[1]["pdf_page"], 9)
        self.assertEqual(ct_plate(15906, "pl. 11, BM 013882")[1]["pdf_page"], 14)
        self.assertIsNone(ct_plate(15906, "pl. 51, BM 013882"))
        self.assertEqual(list(locators(17906, "1021 + 1022")), [("II/1", 66, "entry", 57, "asserted")])
        self.assertEqual(list(locators(17906, "893"))[0][1], 48)
        self.assertEqual(list(locators(42566, "193"))[0][1], 356)
        self.assertEqual(list(locators(42566, "164-22"))[0][1], 350)
        self.assertEqual(list(locators(42566, "043"))[0][1], 154)
        self.assertEqual(list(locators(42566, "044"))[0][1], 160)
        self.assertEqual(list(locators(42566, "164")), [])

    def test_publications(self):
        rows = evidence("literature")
        ids = [row["publication_id"] for row in rows]
        self.assertEqual(ids, sorted(set(ids)))
        indexed = {r["publication_id"]: r for r in rows}
        self.assertEqual(indexed[16269]["url"], "https://catalogue.bnf.fr/ark:/12148/cb366198464")
        self.assertNotIn("isbn", indexed[16269])
        self.assertEqual(indexed[110425]["isbn"], ["8400084276"])
        self.assertNotIn("isbn", indexed[123683])
        self.assertEqual(indexed[1648545]["isbn"][0], "9789062580651")
        self.assertEqual(indexed[39298]["isbn"][0], "9789062580774")
        self.assertNotIn(223528, indexed)
        self.assertEqual(indexed[19330]["doi"], "10.2307/3515937")
        self.assertEqual(indexed[19330]["issues"][0]["kind"], "doi_conflict")
        self.assertEqual(indexed[99]["details"]["volume"], "I")
        self.assertEqual(indexed[1776220]["year"], "1908")
        self.assertEqual(indexed[1776220]["details"]["editor"], "Lady Helena Carnegie")
        self.assertEqual(indexed[1775173]["url"], "https://archive.org/details/tellovingtcampag00parr")
        for number in (1653846, 285):
            self.assertEqual([link["dpla_id"] for link in indexed[number]["links"] if "dpla_id" in link],
                             ["32fb2ac0ece703de517888ef595c443f"])
        for record in rows:
            self.assertTrue(record["url"].startswith("https://"))
            for code in record.get("isbn", []):
                self.assertEqual(isbn(code), code)
            if record.get("scope") == "journal":
                self.assertEqual(record["status"], "asserted")
                self.assertNotIn("doi", record)

    def test_resources(self):
        rows = evidence("literature_pages")
        self.assertEqual([r["source_id"] for r in rows], sorted(r["source_id"] for r in rows))
        keys = [(r["source_id"], r["publication_id"], r["reference"], r["url"]) for r in rows]
        self.assertEqual(len(keys), len(set(keys)))
        publications = {r["publication_id"] for r in evidence("literature")}
        for record in rows:
            self.assertIn(record["publication_id"], publications)
            self.assertRegex(record["source_id"], r"^P\d{6}$")
            self.assertEqual(record["resources"][0]["url"], record["url"])
            self.assertEqual(record["resources"][0]["reference"], record["reference"])
            self.assertEqual(record["resources"][0]["status"], record["status"])


if __name__ == "__main__":
    unittest.main()
