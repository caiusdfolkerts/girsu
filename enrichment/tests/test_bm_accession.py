"""British Museum registrations where the CDLI inventory and URL agree."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from enrichment.acquire import bm


class RegistrationTest(unittest.TestCase):
    def setUp(self):
        self.row = ("P317653", "BM 017240", ["17240"], ["W_1892-0709-356"],
                    "envelope", "1892-07-09, 0356a")
        self.tables = {
            "WCT56056": {"bigno": ["17240"], "regno": ["1892,0709.356"],
                         "Production Period / Culture": ["Old Babylonian"]},
            "WCT56057": {"bigno": ["17240,a"], "regno": ["1892,0709.356.a"],
                         "Production Period / Culture": ["Third Dynasty of Ur"]},
        }
        self.witness = {
            "source": "bdtns", "source_id": self.row[0], "status": "confirmed",
            "details": {"linked_p_ids": [self.row[0]], "cdli_external_key": "039528"},
            "object": {"museum_no": "BM 017240.A", "accession_no": "1892,0709.356.a"},
            "identifiers": [{"scheme": "bdtns", "value": "039528"},
                            {"scheme": "bm", "value": "W_1892-0709-356-a"}],
            "url": "https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=039528",
        }

    def check_pair(self, *witnesses):
        labels = [(key, field, value) for key, fields in self.tables.items()
                  for field in ("bigno", "regno") for value in fields[field]]
        numbers, routes = bm.indexes([self.row], labels)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bdtns.jsonl.gz"
            path.write_bytes(gzip.compress(b"\n".join(json.dumps(w).encode() for w in witnesses)))
            source = bm.registration_witnesses(path, [self.row])
        conflict = bm.registration_conflict(self.row, numbers, routes, self.tables, source[self.row[0]])
        return conflict, list(bm.reconcile(self.row, numbers, routes, self.tables, conflict))

    def test_registration_corroborated_by_independent_inventory_and_link(self):
        for mark in ("BM 017240.A", "BM 017240A"):
            self.witness["object"]["museum_no"] = mark
            conflict, (bare, letter) = self.check_pair(self.witness, dict(self.witness, status="candidate"))
            self.assertEqual((bare["status"], letter["status"]), ("candidate", "confirmed"))
            self.assertIn(conflict, bare["issues"])
            self.assertEqual(conflict["kind"], "bm_accession_inventory_conflict")
            self.assertEqual(conflict["inventory_match"]["id"], "WCT56056")
            self.assertEqual(conflict["accession_match"]["id"], "WCT56057")
            self.assertEqual(letter["details"]["bdtns"], "039528")
            self.assertEqual(letter["url"], bm.CURRENT + "W_1892-0709-356-a")
            self.assertEqual(bm.citation_numbers(self.row, conflict), ["17240a"])

    def test_partial_or_ambiguous_evidence_cannot_promote_the_suffixed_object(self):
        w = self.witness
        for witnesses in (
            (), (w, w), (dict(w, status="candidate"),),
            (dict(w, object=dict(w["object"], museum_no="BM 017240")),),
            (dict(w, object=dict(w["object"], accession_no="1892,0709.356")),),
            (dict(w, details=dict(w["details"], linked_p_ids=["P317654"])),),
            (dict(w, details=dict(w["details"], cdli_external_key="039529")),),
            (dict(w, identifiers=[w["identifiers"][0], dict(w["identifiers"][1], status="candidate")]),),
        ):
            with self.subTest(witnesses=witnesses):
                conflict, (bare, letter) = self.check_pair(*witnesses)
                self.assertEqual((bare["status"], letter["status"]), ("candidate", "candidate"))
                self.assertNotIn("bdtns", conflict)
                self.assertIn("derived_locator", letter["details"])
                self.assertEqual(bm.citation_numbers(self.row, conflict), [])

    def test_tablet_and_envelope_remain_separate_component_work(self):
        w = self.witness
        self.assertIsNone(self.check_pair(dict(w, details=dict(w["details"],
                                                              object_type="Tablet and Envelope")))[0])
        self.row = (*self.row[:4], "tablet & envelope", self.row[5])
        self.assertIsNone(self.check_pair(w)[0])

    def test_exact_pair_required(self):
        row = self.row
        for accession in ("", "1892-07-09, 0356", "1892-07-09, 0356a ?", "1892-07-09, 0356b"):
            self.row = (*row[:5], accession)
            self.assertIsNone(self.check_pair(self.witness)[0])
        self.row = row
        self.tables["other"] = {"bigno": ["17249"], "regno": ["1892,0709.356.a"]}
        self.assertIsNone(self.check_pair(self.witness)[0])
        del self.tables["other"]
        self.tables["WCT56056"]["Production Period / Culture"] = ["Third Dynasty of Ur"]
        self.assertIsNone(self.check_pair(self.witness)[0])

    def test_replay_checks_receipts_and_never_promotes_a_derived_locator(self):
        url = bm.CURRENT + "W_1892-0709-356"
        row = {"source_id": "P317653", "url": "urn:object",
               "details": {"derived_locator": {"url": url, "status": "candidate"}}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bm.jsonl.gz"
            def replay():
                path.write_bytes(gzip.compress(json.dumps(row).encode()))
                return bm.prior_locators(path)
            self.assertEqual(replay(), {})
            bm.add_archive(row, {url: "20230101010101"})
            self.assertEqual(replay(), {url: "20230101010101"})
            self.assertEqual(row["details"]["derived_locator"]["status"], "candidate")
            bm.add_archive(row, {url: "20270101010101"})
            self.assertRaises(ValueError, replay)
            bm.add_archive(row, {url: "20230101010101"})
            row["details"]["derived_locator"]["url"] = url + "-a"
            self.assertRaises(ValueError, replay)
