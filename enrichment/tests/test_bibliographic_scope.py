"""A cited passage, a work, a host volume and a group of versions are distinct."""
import json
from unittest import TestCase

from enrichment import Catalogue
from enrichment.acquire.work_links import mcs_articles, mcs_evidence
from enrichment.build import build
from enrichment.common import ROOT, read
from enrichment.identifiers import _printed_labels
from enrichment.publications import KYOTO, extra_citations, work_key
from enrichment.reconcile import Cautions, citation_scope, louvre_links
from enrichment.tests import test_catalogue as fixtures
from enrichment.work_catalogue import PASSAGES, label_scope, work_families
from enrichment.work_credits import carmentis_credit, louvre_credit


def evidence(name):
    return read(ROOT / "evidence" / (name + ".jsonl.gz"))


class Boundaries(TestCase):
    def test_book_reviews_leave_both_volumes_distinct(self):
        links = [*evidence("work_links"), *evidence("cdli_matches")]
        keys = {value for r in links for value in (r["key"], r["target"])}
        families = work_families(keys, links)
        pairs = [(r["key"], r["target"]) for r in links if r["relation"] == "reviews"]
        volumes = {b for a, b in pairs if a == "bdtns:B006763"}
        self.assertEqual(volumes, {"bdtns:B000880", "bdtns:B000881"})
        self.assertEqual(len({families[v] for v in volumes}), 2)
        self.assertIn(("bdtns:B006251", "bdtns:B006187"), pairs)
        self.assertTrue(all(families[a] != families[b] for a, b in pairs))
        self.assertEqual(len(pairs), len({(families[a], families[b]) for a, b in pairs}))

    def test_journal_volume_does_not_select_an_article(self):
        field = "designation"
        self.assertEqual(label_scope(field, "MCS 6", "work", "cdli:20146"), "work")
        self.assertEqual(label_scope(field, "MCS 6", "work", "bdtns:B000326"), "journal")
        self.assertEqual(label_scope(field, "Fish, MCS 3 (1953)", "work", "cdli:1776986"), "journal")
        for key, label in PASSAGES.items():
            self.assertEqual(label_scope(field, label, "work", key), "locator", key)

    def test_contextual_note_about_bazi(self):
        pub = {"designation": "cf. Jones's article in as 20 on the office of bazi."}
        self.assertEqual(label_scope("designation", pub["designation"], "work", "cdli:1741546"),
                         "description")
        for source in ("cdli", "history"):
            row = dict(source=source, source_id="P406735")
            self.assertEqual(citation_scope(row, pub), "comparative_reference")
            self.assertEqual(citation_scope(row, dict(pub, reference="p. 7")), "record")

    def test_two_pages_inside_different_articles(self):
        journal = {"B000326": "Fish, T., A, Manchester Cuneiform Studies 6 (1956) 78-84",
                   "B000328": "Fish, T., B, Manchester Cuneiform Studies 6 (1956) 104-113"}
        headings = {"cdli:20146": dict(authors=["Fish, Thomas"], year="1956",
                                       journal="Manchester Cuneiform Studies")}
        pub = dict(key="cdli:20146", designation="MCS 6", reference="79+106", link_id=276480818)
        def resolve(p, code):
            rows = [dict(source_id=code, publications=[p])]
            return [q for r in mcs_evidence(rows, headings, mcs_articles(journal), journal)
                    for q in r["publications"]]
        entries = resolve(pub, "P116038")
        self.assertEqual([(p["key"], p["page"], p["source_reference"]) for p in entries],
                         [("bdtns:B000326", 79, "79+106"), ("bdtns:B000328", 106, "79+106")])
        self.assertFalse(resolve(pub, "P000001"))
        item, = resolve(dict(pub, reference=",107 13 HSM 6323"), "P116080")
        self.assertEqual((item["page"], item["reference"]), (107, "107 13 HSM 6323"))
        journal["B000001"] = "Fish, T., C, Manchester Cuneiform Studies 6 (1956) 104-111"
        self.assertFalse(resolve(dict(pub, reference=",107 13 HSM 6323"), "P116080"))

    def test_kyoto_entry_keeps_the_native_item_key(self):
        pub = dict(abbreviation="Kyoto 2000", authors="Maekawa, K.", year="2000",
                   key_scope="individual entry", key="cdli:49582", key_status="confirmed",
                   reference="02", key_evidence=dict(source_id="P143195"))
        row = dict(source="bdtns", source_id="P143195", publications=[pub],
                   url="https://bdtns.cesga.es/", status="confirmed")
        parent, = extra_citations(row)
        self.assertEqual((work_key(pub), parent["key"], parent["via_key"], parent["reference"]),
                         ("cdli:49582", KYOTO, "cdli:49582", "02"))
        self.assertFalse(list(extra_citations(dict(row, source_id="P000001"))))
        self.assertEqual(work_key(dict(designation="Kyoto 2000 no. 5", authors="Maekawa, K.",
                                       year="2000")), KYOTO)
        self.assertEqual(sum(r.get("method") == "kyoto_entries" for r in evidence("work_links")), 12)

    def test_tp_numbers_retain_the_association_strength(self):
        rows = {r["source_id"]: r for r in evidence("yale_parrot")}
        for pid, tp, level in [("P511465", "TP 668", "asserted"), ("P511430", "TP 331", "candidate")]:
            row = rows[pid]
            self.assertIn(("excavation_no", tp, level, "record"), list(_printed_labels(row, Cautions())))
            copy = dict(row, details=dict(row["details"], role="comparison"))
            self.assertFalse(any(t[0] == "excavation_no" for t in _printed_labels(copy, Cautions())))

    def test_exhibition_and_imprint_dates_have_different_roles(self):
        data = louvre_credit("Breton-Gravereau, Simone ; Thibault, Danièle (dir.), L'Aventure des écritures, "
                             "cat. exp. (Paris, BnF du 4.11.1998 au 16.5.1999), Paris, BNF, 1998")
        self.assertEqual((data["title"], data["publisher"]), ("L'Aventure des écritures", ["BNF"]))
        self.assertEqual(len(data["editors"]), 2)
        self.assertNotIn("year", data)
        self.assertNotIn("contributors", carmentis_credit("A et al. 1995, Example."))
        self.assertEqual(carmentis_credit("A & B 1995, Example.")["contributors"], ["A", "B"])
        url = "https://www.archaeopress.com/Archaeopress/download/9781805830245"
        link, = louvre_links("Chapitre, Disponible sur : &lt;" + url + "&gt; ")
        self.assertEqual((link["url"], link["scope"]), (url, "host"))


class DepositIndex(TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_exact_digitised_leaf_is_a_reference(self):
        url = "https://example.org/issue.pdf#page=5"
        self.put("cdli_works", [dict(key="cdli:1", links=[dict(kind="article_pdf", url=url)])])
        self.put("article", [dict(source_id=pid, publications=[dict(key="cdli:1", url=address,
             reference="p. 31", key_status=level)]) for pid, address, level in [
                ("P000001", url, "confirmed"), ("P000002", url, "candidate"),
                ("P000003", url + "0", "asserted")]])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            self.assertEqual([r["source_id"] for r in c.find(url)], ["P000001", "P000002"])
            self.assertEqual([r["source_id"] for r in c.find(url, include_candidates=False)], ["P000001"])
            self.assertEqual([r["source_id"] for r in c.find(url + "0")], ["P000003"])
            self.assertEqual({r["scope"] for r in c.find_work(url)}, {"locator"})
            with self.assertRaises(ValueError):
                c.resolve(url)
            self.assertFalse(c.find(url.replace("issue", "Issue")))
            self.assertIn("P000003", c.work_tablets("cdli:1"))

    def test_releases_are_searchable_together_without_substituting_a_version(self):
        records = json.loads((ROOT / "evidence" / "zenodo.json").read_bytes())
        concept = "10.5281/zenodo.21459228"
        ids = ["21459229", "23112104"]
        sample = {n: records[n] for n in ids}
        (self.src / "zenodo.json").write_text(json.dumps(sample))
        self.put("zenodo", [dict(source_id=pid, details=dict(deposit=n), publications=[
            dict(key="doi:" + sample[n]["doi"], doi=sample[n]["doi"], reference="o. 1")])
            for n, pid in zip(ids, ("P000001", "P000003"))])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for label in (concept, "doi:" + concept, "https://doi.org/" + concept):
                self.assertEqual([r["source_id"] for r in c.find(label)], ["P000001", "P000003"])
                self.assertEqual({r["scope"] for r in c.find_work(label)}, {"versions"})
                with self.assertRaises(ValueError):
                    c.resolve_work(label)
            self.assertEqual(c.work_tablets(c.resolve_work(sample[ids[0]]["doi"])), ["P000001"])
            self.assertEqual(c.work_tablets(c.resolve_work(sample[ids[1]]["doi"])), ["P000003"])
