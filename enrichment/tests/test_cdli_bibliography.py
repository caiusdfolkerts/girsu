"""Publication-index reconciliation never supplies a tablet attribution by itself."""
import csv
import json
import unittest

from enrichment import Catalogue
from enrichment.acquire import cdli, relations_casts, work_links
from enrichment.acquire.cdli_bibliography import TABLE, concordance, fingerprint
from enrichment.acquire.cdli_works import normalize
from enrichment.build import build
from enrichment.catalogue import work_query
from enrichment.common import ROOT, read, sha
from enrichment.reconcile import publication_links, work_terms
from enrichment.references import ReferenceIndex
from enrichment.tests import test_catalogue as fixtures
from enrichment.work_catalogue import prefer_corroborated_locator, work_families


class DigitalNotes(unittest.TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_same_author_different_notes(self):
        cooking = "On the “Joys of Cooking in Ur III Babylonia”"
        article = relations_casts.FIRTH_TITLE
        url = relations_casts.FIRTH
        raw = dict(id=1653404, designation="CDLN 2015/010", bibtexkey="Firth2015CDLN10",
                   year="2015", title=cooking, authors=[dict(author=dict(author="Firth, Richard"))])
        doc = normalize(raw, {"Title": [cooking]})
        link = cdli.citation(dict(id=1, publication_id=raw["id"], publication=raw))
        for data in (doc, link):
            self.assertEqual(data["source_title"], cooking)
            self.assertNotIn("title", data)
        self.assertEqual(doc["details"]["rdf"]["Title"], [cooking])
        self.assertEqual(normalize(dict(raw, title=article), {})["title"], article)
        self.assertEqual(normalize(dict(raw, designation="CDLN 2015/014"), {})["title"], cooking)
        ids = sorted(relations_casts.TABLE)
        (self.src / "girsu.json").write_text(json.dumps({"catalogue_size": len(ids)}))
        self.put("girsu", [dict(source_id=p, details=dict(partition="catalogue")) for p in ids])
        self.put("cdli_works", [doc])
        self.put("cdli", [dict(source_id=p, details=dict(snapshot="base"), publications=[link]) for p in ids])
        self.put("history", [dict(source_id=p, publications=[dict(type="citation", authors="Firth, Richard",
            designation="Firth, Richard, CDLN 2015/010", series="CDLN", reference="2015/010")]) for p in ids])
        self.put("oracc", [])
        self.put("bdtns", [])
        self.put("work_links", [edge for edge in work_links.reviewed() if edge["key"] == "cdln:2015:10"])
        rows = [dict(source_id=p, publications=[dict(key="cdln:2015:10", title=article,
                     designation="CDLN 2015/010", url=url, reference="Table 1, " + p)]) for p in ids]
        self.put("relations_firth", rows[:-1])
        with self.assertRaises(ValueError):
            work_links.check_firth(self.src, doc)
        self.put("relations_firth", rows)
        work_links.check_firth(self.src, doc)
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for label in (article, url, "Firth2015CDLN10", "CDLN 2015:10", "CDLN 2015/010",
                          "Cuneiform Digital Library Notes 2015:10"):
                self.assertEqual(c.resolve_work(label), doc["key"])
                self.assertEqual([r["source_id"] for r in c.find(label)], ids)
            self.assertEqual(c.works.record("cdln:2015:10")["title"], article)
            self.assertEqual(len(c.work(doc["key"])["references"]), 3 * len(ids))
            for label in (cooking, "CDLN 2015:14"):
                self.assertFalse(c.find_work(label))
                self.assertFalse(c.find(label))

    def test_durham_journal_requires_two_matching_sections(self):
        self.put("cdli_works", [dict(key="cdli:1777543", designation="Such-Gutiérrez")])
        self.put("bdtns_works", [dict(key="bdtns:B006578")])
        self.put("work_links", [dict(key="cdli:1777543", target="bdtns:B006578", relation="same_work")])
        index = ReferenceIndex(self.src)
        pid = "P361737"
        legacy = dict(designation="CDLN 2015: 3 §2.22", type="primary")
        for source, key, label, ref in (("cdli", "cdli:1777543", "Such-Gutiérrez", "§2.22"),
                                        ("bdtns", "bdtns:B006578", "CDLJ 2015: 3 §2.22", "3 §2.22")):
            self.assertIsNone(index.resolve(pid, legacy))
            index.catalogue(dict(source_id=pid, source=source, status="confirmed",
                                 publications=[dict(key=key, designation=label, reference=ref)]))
        key, data = index.resolve(pid, legacy)
        self.assertEqual((key, data["reference"]), ("cdli:1777543", "§2.22"))
        self.assertIn("CDLN", data["key_issues"][0])
        self.assertIsNone(index.resolve(pid, dict(legacy, designation="CDLN 2015: 3 §2.23")))
        self.assertIsNone(index.resolve("P361738", legacy))


class ReviewedPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        evidence = ROOT / "evidence"
        with TABLE.open(encoding="utf-8", newline="") as src:
            cls.rules = list(csv.DictReader(src, delimiter="\t"))
        cls.edges = list(read(evidence / "cdli_matches.jsonl.gz"))
        cls.docs = {r["key"]: r for r in read(evidence / "cdli_bibliography.jsonl.gz")}
        cls.primary = {r["key"]: r for r in read(evidence / "cdli_works.jsonl.gz")}
        cls.native = {r["key"]: r for r in read(evidence / "bdtns_works.jsonl.gz")}
        cls.report = json.loads((evidence / "cdli_bibliography.json").read_bytes())

    def test_all_reviewed_descriptions_present(self):
        self.assertEqual(self.report["review_sha256"], sha(TABLE))
        self.assertEqual(self.report["review"], [])
        self.assertEqual(len(self.edges), len(self.rules))
        self.assertFalse(self.docs.keys() & self.primary.keys())
        self.assertEqual(set(self.docs), {e["target"] for e in self.edges} - self.primary.keys())
        for rule in self.rules:
            key = "cdli:" + rule["publication_id"]
            self.assertEqual(fingerprint(self.docs.get(key) or self.primary[key]), rule["cdli_sha256"], key)
            if rule["key"] in self.native:
                self.assertEqual(fingerprint(self.native[rule["key"]]), rule["native_sha256"])
        self.assertFalse(any("source_id" in row for row in self.docs.values()))

    def test_siglum_uses_its_verified_imprint_even_with_a_legacy_key(self):
        key = "andersson:2013:kingship"
        rule, = [r for r in self.rules if r["key"] == key]
        rows = [p for e in read(ROOT / "evidence/europe_rouen.jsonl.gz")
                for p in e.get("publications", ()) if p["key"] == key]
        self.assertEqual(len(rows), 3)
        self.assertEqual({fingerprint(p) for p in rows}, {rule["native_sha256"]})
        self.assertEqual({p["year"] for p in rows}, {"2012"})
        self.assertEqual(self.docs["cdli:1788354"]["year"], "2012")
        self.assertTrue(any(e["key"] == key and e["target"] == "cdli:1788354"
                            and e["relation"] == "same_work" for e in self.edges))

    def test_changed_descriptions_reopen_match(self):
        rule = next(row for row in self.rules if row["key"] == "bdtns:B006242")
        key, cdli = rule["key"], "cdli:197"
        anchors = {key: {fingerprint(self.native[key])}}
        target = self.docs[cdli]
        def match(doc, native=anchors):
            return concordance([rule], native, {cdli: doc}, self.primary, set())
        matched, review = match(dict(target, url="https://example.org/197"))
        self.assertFalse(review)
        self.assertEqual(matched[0]["relation"], "same_work")
        for edges, notes in (match(dict(target, year="2011")), match(target, {}), match(None)):
            self.assertFalse(edges)
            self.assertEqual(len(notes), 1)
        with self.assertRaises(ValueError):
            concordance([rule, rule], anchors, self.docs, self.primary, set())
        with self.assertRaises(ValueError):
            concordance([rule], anchors, self.docs, self.primary, {(cdli, key)})

    def test_preserve_work_and_part_boundaries(self):
        keys = {key for e in self.edges for key in (e["key"], e["target"])}
        families = work_families(keys, self.edges)
        self.assertEqual(families["cdli:1776986"], "bdtns:B000292")
        self.assertEqual(families["cdli:197"], "bdtns:B006242")
        self.assertEqual(families["cdli:1789378"], "bdtns:B007252")
        self.assertEqual(families["cdli:71103"], families["cdli:1786035"])
        self.assertNotEqual(families["cdli:1786035"], families["ebl:RN117"])
        self.assertEqual(families["cdli:1767212"], families["ebl:RN117"])
        for edge in self.edges:
            if edge["relation"] == "possible_match":
                self.assertEqual(edge["status"], "candidate")
                self.assertNotEqual(families[edge["key"]], families[edge["target"]])

    def test_native_part_is_bound_to_its_item_heading(self):
        key = "cdli:18263"
        rule, = [r for r in self.rules if r["key"] == key and r["publication_id"] == "223528"]
        row = self.primary[key]
        self.assertEqual(fingerprint(row), rule["native_sha256"])
        self.assertNotEqual(fingerprint(dict(row, designation="TCTI 3, 09608")), rule["native_sha256"])
        edge, = [r for r in self.edges if (r["key"], r["target"]) == (key, "cdli:223528")]
        self.assertEqual((edge["method"], edge["relation"]), ("cdli_pair", "part_of"))
        self.assertNotIn(edge["target"], self.docs)

    def test_description_without_title_and_locator_remains_a_candidate(self):
        edge, = [r for r in self.edges if r["key"] == "cdli:153451"]
        self.assertEqual((edge["target"], edge["relation"], edge["status"]),
                         ("cdli:153366", "possible_match", "candidate"))

    def test_edition_year_range_and_corroborated_journal(self):
        def display(key, field, witness=None):
            edge, = [r for r in self.edges if r["key"] == key and r["relation"].startswith("same_work")]
            example = {field: "1957" if field == "year" else "isolated reading"}
            native = dict(self.native[witness or key], dataset="bdtns_works")
            source = dict(self.docs[edge["target"]], dataset="cdli_bibliography")
            prefer_corroborated_locator(example, [native, source], [edge])
            return example[field]
        self.assertEqual(display("bdtns:B000342", "year"), "1957-1958")
        journal, = [e for e in self.edges if e["relation"] == "same_work_journal_conflict"]
        self.assertEqual(display(journal["key"], "journal", "bdtns:B000768"), "Acta Sumerologica")

    def test_deposit_year_is_not_the_print_year(self):
        key = "bdtns:B007488"
        sources = [dict(self.native[key], dataset="bdtns_works"),
                   dict(self.docs["cdli:1789497"], dataset="cdli_bibliography")]
        display = {"year": "2010"}
        links = [e for e in self.edges if e["key"] == key]
        prefer_corroborated_locator(display, sources[1:], links)
        self.assertEqual(display["year"], "2010")
        prefer_corroborated_locator(display, sources, links)
        self.assertEqual(display["year"], "1996")

    def test_conflicting_doi_in_cdli_free_text(self):
        data = self.primary["cdli:19330"]
        terms = list(work_terms(data, "confirmed", "work"))
        self.assertIn(("doi", "10.2307/3515937", "asserted", "work"), terms)
        disputed = [status for field, term, status, _ in terms if term == "10.2307/1359648"]
        self.assertEqual(disputed, ["candidate"])
        self.assertEqual(next(publication_links(data))["status"], "candidate")

    def test_publication_handle_and_jstor(self):
        terms = list(work_terms(self.docs["cdli:197"], "confirmed", "work"))
        self.assertIn(("handle", "1887/16107", "asserted", "work"), terms)
        for label in ("hdl:1887/16107", "Handle 1887/16107", "https://hdl.handle.net/1887/16107"):
            self.assertEqual(work_query(label), ("1887/16107", "handle"))
        url = "https://www.jstor.org/stable/3632096"
        record = normalize(dict(id=1776952, how_published=url + "?refreqid=example"), {})
        self.assertEqual(record["how_published"], url)
        self.assertEqual(self.docs["cdli:1776952"]["how_published"], url)
        self.assertIn(("jstor", "3632096", "asserted", "work"), list(work_terms(record, "asserted", "work")))
        self.assertEqual(work_query(url), work_query("JSTOR 3632096"))

    def test_observation_does_not_promote_a_lot_or_host(self):
        self.assertFalse(list(publication_links(self.primary["cdli:117809"])))
        data = {"links": [dict(kind="repository", url="https://hdl.handle.net/1887/16107", scope="host")]}
        terms = list(work_terms(data, "confirmed", "work"))
        self.assertIn(("handle", "1887/16107", "asserted", "host"), terms)
        self.assertFalse(any(t[3] == "work" for t in terms))
        terms = list(work_terms(self.docs["cdli:197"], "candidate", "work"))
        self.assertIn(("handle", "1887/16107", "candidate", "work"), terms)


if __name__ == "__main__":
    unittest.main()
