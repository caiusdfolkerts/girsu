"""The offline catalogue and export must agree at the occurrence level."""
from collections import Counter
import json
from unittest import TestCase
from unittest.mock import Mock

from enrichment import Catalogue
from enrichment.audit import audit, check_entry, citations
from enrichment.build import build
from enrichment.common import read, sha, write
from enrichment.display import markdown, publication, resource, visual_rows
from enrichment.entry import export
from enrichment.tests import test_catalogue as fixtures


class TestEntries(TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_round_trip(self):
        with Catalogue(self.db) as c:
            directory = self.root / "data"
            manifest = export(c, directory)
            self.assertEqual(export(c, directory), manifest)
            result = audit(c, directory)
            self.assertEqual(result["catalogue"], 3)
            for state in ("numbered", "no_numbered_lines", "no_atf"):
                self.assertEqual(result[state], 1)
            self.assertEqual(result["source_relations"], 1)
            self.assertEqual(result["directional_observations"], 2)
            self.assertEqual(result["citation_occurrences"], 5)
            self.assertEqual(result["work_tablet_pairs"], 2)
            for entry in read(directory / "catalogue.jsonl.gz"):
                self.assertIn(entry["source_id"], markdown(entry, c.works))

    def test_stale_entries(self):
        with Catalogue(self.db) as c:
            directory = self.root / "data"
            manifest = export(c, directory)
            path = directory / "catalogue.jsonl.gz"
            entries = list(read(path))
            entries[0]["designation"] = "Misassigned"
            write(path, entries)
            with self.assertRaisesRegex(ValueError, "Changed catalogue"):
                audit(c, directory)
            manifest["catalogue"]["sha256"] = sha(path)
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "Stale entry on P000001"):
                audit(c, directory)

    def test_incoming_sources_do_not_supply_local_facts(self):
        with Catalogue(self.db) as c:
            last = c.entry("P000003")
            edge, = last["relationships"]
            self.assertEqual(edge["direction"], "in")
            self.assertEqual(edge["target"], "P000001")
            origin, = [e for e in last["evidence"] if e["id"] in edge["evidence"]]
            self.assertEqual((origin["dataset"], origin["line"], origin["source_id"]),
                             ("cdli", 1, "P000001"))
            last["object"]["museum_no"][0]["evidence"] = edge["evidence"]
            with self.assertRaisesRegex(ValueError, "different record"):
                check_entry(last, set(), Counter())

    def test_exact_citation_and_status(self):
        with Catalogue(self.db) as c:
            keys = dict(c.db.execute("SELECT key,canonical_key FROM work_family"))
            entry = c.entry("P000003")
            row, = entry["publications"]
            self.assertEqual(row["status"], "candidate")
            row["status"] = "confirmed"
            with self.assertRaisesRegex(ValueError, "Changed assessment"):
                citations(c.db, entry, keys, Counter())
            row["reference"] = "11"
            with self.assertRaisesRegex(ValueError, "locator"):
                citations(c.db, entry, keys, Counter())

    def test_disputed_reference_stays_out_of_accepted_work(self):
        self.put("specialist", [dict(source_id="P000003", publications=[
            dict(type="rejected_edition", key="cdli:1", designation="Test 1", reference="42")])])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual(c.work_tablets("cdli:1"), ["P000001"])
            self.assertFalse(c.find("Test 1 42", include_candidates=False))
            self.assertEqual(c.work_tablets("cdli:1", include_candidates=True), ["P000001","P000003"])
            export(c, self.root / "data")
            audit(c, self.root / "data")

    def test_graph_join_is_read_only(self):
        with Catalogue(self.db) as c:
            graph = Mock()
            record = {"source_id":"P000003", "note":"catalogue only"}
            graph.source.return_value = record
            data = c.with_source(graph, "P000003", structured=True)
            self.assertIs(data["source"], record)
            self.assertEqual(set(record), {"source_id","note"})
            self.assertEqual(data["enrichment"]["girsu"]["atf_state"], "no_atf")
            with self.assertRaisesRegex(ValueError, "Unexpected canonical"):
                c.with_source(graph, "P000001", structured=True)

    def test_resolution_and_work_scopes(self):
        with Catalogue(self.db) as c:
            self.assertEqual(c.resolve(" p000001 "), "P000001")
            self.assertEqual(c.resolve("X 0123A"), "P000002")
            with self.assertRaisesRegex(ValueError, "2 accepted matches"):
                c.resolve("X 123")
            with self.assertRaisesRegex(ValueError, "0 accepted matches"):
                c.resolve("BDTNS 23")
            for key in ("cdli:1", "cdli:2", "cdli:3", "bdtns:B000001"):
                for parts in (True, False):
                    for disputed in (True, False):
                        opts = dict(include_parts=parts, include_candidates=disputed)
                        self.assertEqual(c.work_tablets(key, **opts), c.work(key, **opts)["tablets"])
            self.assertEqual(c.resolve_work("B000001"), "cdli:1")
            self.assertEqual(c.work_tablets("cdli:2"), ["P000002"])
            self.assertEqual(c.work_tablets("cdli:2", include_parts=True), ["P000001","P000002"])
            self.assertEqual(c.work_tablets("cdli:1", include_parts=True), ["P000001"])


class TestDisplay(TestCase):
    def test_reference_roles_are_not_provenance_or_chronology(self):
        row = dict(status="asserted", designation="DAS 311")
        self.assertIn("Publication history", publication(dict(row, type="history", citation_class="reference")))
        label = publication(dict(row, type="primary", citation_class="unpublished"))
        self.assertIn("Primary reference (unpublished)", label)
        self.assertNotIn("edition", label)

    def test_volume_is_not_a_text_number(self):
        common = dict(type="primary", citation_class="reference", status="asserted")
        self.assertIn("MVN 2, 2", publication(dict(common, designation="MVN 2", reference="2"), {"MVN 2"}))
        self.assertIn("MVN 13, 1", publication(dict(common, designation="MVN 13", reference="1")))
        self.assertTrue(publication(dict(common, designation="DAS 311", reference="311")).endswith("DAS 311"))
        self.assertTrue(publication(dict(common, designation="DAS", reference="DAS 311")).endswith("DAS 311"))

    def test_credit_not_doubled(self):
        label = resource(dict(kind="photo", access="file", url="https://example.org/a.jpg",
                              label="Picture © A.", credits="© A.", rights="© A.", status="asserted"))
        self.assertEqual(label.count("© A."), 1)

    def test_partial_translation_is_labelled(self):
        label = resource(dict(kind="translation", access="publication_page", language="English",
                              coverage="rev. 1 only", status="asserted"))
        self.assertIn("rev. 1 only", label)
        self.assertIn("English", label)

    def test_same_file_keeps_faces_credits_and_witnesses(self):
        common = dict(kind="photo", access="file", url="https://cdli.earth/dl/photo/P109033.jpg",
                      credits=["CDLI"], status="confirmed", scope="record")
        asset = dict(common, evidence=[2], rights="https://cdli.earth/terms-of-use",
                     reader="https://cdli.earth/artifacts/109033/reader/239010")
        mirror = dict(common, evidence=[3], rights="See CDLI terms and individual object credit")
        rows = [mirror, asset, dict(mirror, faces=["reverse"]), dict(mirror, credits=["Trustees"])]
        result = list(visual_rows(rows))
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["evidence"], [2,3])
        self.assertEqual(asset["evidence"], [2])
        self.assertEqual(result[1]["faces"], ["reverse"])
