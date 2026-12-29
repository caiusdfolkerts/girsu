"""A description of a publication, its carrier, and its original imprint."""
import json
from unittest import TestCase

from enrichment.acquire import imprints
from enrichment.common import ROOT, read
from enrichment.display import authority
from enrichment.reconcile import page_roles, work_terms
from enrichment.work_catalogue import display_fields, work_sources
from enrichment.work_credits import cdli_imprint, prefer_print_date


class LibraryDescriptions(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.works = {r["key"]: r for r in read(ROOT / "evidence/bibliography.jsonl.gz")}
        cls.records = [r for t in cls.works.values() for r in t["details"]["records"]]

    def sources(self, key):
        data = self.works[key]
        return list(work_sources(dict(data, data=json.dumps(data), dataset="bibliography")))

    def test_exact_record_and_heading(self):
        collected = {r["ref"]: r for r in read(imprints.FILE)}
        used = set()
        for r in self.records:
            if r["registry"] in ("bnf", "k10plus") and r.get("publisher"):
                used.add(r["ref"])
                source = collected[r["ref"]]
                self.assertEqual(source["imprint"], r["publisher"])
                self.assertEqual(source["fields"], r["imprint"]["fields"])
                self.assertRegex(source["sha256"], "^[0-9a-f]{64}$")
                for k, v in imprints.publication(source).items():
                    self.assertEqual(v, r["imprint"][k])
        self.assertEqual(used, set(collected))

    def test_marc_and_unimarc(self):
        inputs = [
            ("k10plus", 'xmlns="http://www.loc.gov/MARC21/slim"', "264", "b"),
            ("bnf", 'id="cb11111111a"', "214", "c"),
        ]
        for source, attr, tag, subfield in inputs:
            body = f"""<result><recordData><record {attr}>
                <controlfield tag="001">123</controlfield>
                <datafield tag="{tag}" ind2="1"><subfield code="a">Paris</subfield>
                    <subfield code="{subfield}">Firm</subfield></datafield>
                <datafield tag="{tag}" ind2="2"><subfield code="{subfield}">Distributor</subfield></datafield>
                </record></recordData></result>""".encode()
            row, = imprints.parse(source, body, "2026-12-28")
            self.assertEqual(imprints.publication(row), dict(address=["Paris"], publisher=["Firm"]))
            self.assertIn("Distributor", row["imprint"])

    def test_place_alone_never_becomes_a_publisher(self):
        self.assertEqual(cdli_imprint(" Jerusalem"), (["Jerusalem"], []))
        self.assertEqual(cdli_imprint("Chicago, Ill. : University of Chicago"),
                         (["Chicago, Ill."], ["University of Chicago"]))
        self.assertEqual(cdli_imprint("CDL Press: Bethesda, MD"), (["Bethesda, MD"], ["CDL Press"]))
        self.assertEqual(cdli_imprint("Christie, Manson & Woods"), ([], ["Christie, Manson & Woods"]))
        record = dict(source="datacite", publisher=["Heidelberg University Library"], year="2024")
        self.assertEqual(dict(display_fields(record)), {"year": "2024"})

    def test_deposit_vs_original_year(self):
        key = "bdtns:B007576"
        citation = self.works[key]["citation"]
        sources = [dict(key=key, source="bdtns", citation=citation, dataset="bdtns_works", status="asserted")]
        original = dict(year="2024")
        prefer_print_date(original, sources)
        self.assertEqual(original, {"year": "2024"})
        sources.extend(self.sources(key))
        prefer_print_date(original, sources)
        self.assertEqual(original["year"], "2015")
        self.assertIn("k10plus:1619122049", original["date_basis"]["via"])
        sources[0]["citation"] += " (corrected)"
        other = dict(year="2024")
        prefer_print_date(other, sources)
        self.assertEqual(other["year"], "2024")

    def test_each_publication_page_has_been_classified(self):
        pages = {(doc["key"], r["url"]) for doc in self.works.values() for r in doc["details"]["records"]
                 if r["registry"] == "publication_page"}
        self.assertEqual(set(page_roles()), pages)
        for key, url in pages:
            role = page_roles()[key, url]["role"]
            src, = [s for s in self.sources(key) if s["source"] == "publication_page" and s["url"] == url]
            self.assertEqual(src["url_scope"], role if role != "work" else src["scope"])
            self.assertEqual("links" in src, role != "authority")
            terms = list(work_terms(self.works[key], "confirmed", "work"))
            self.assertEqual({scope for field, value, _, scope in terms
                              if field == "publication_page" and value == url}, {src["url_scope"]})

    def test_reader_names_the_carrier(self):
        for key, label in [
            ("bdtns:B000429", "Bibliographic source"),
            ("bdtns:B000857", "Article PDF (incomplete)"),
            ("bdtns:B000717", "Publication scan (reprint 2017)"),
            ("bdtns:B001115", "Book PDF (part)"),
            ("bdtns:B001142", "Article PDF"),
        ]:
            result = authority(dict(key=key, sources=self.sources(key)))
            self.assertIn("[" + label + "]", result, key)
        sources = self.sources("bdtns:B000429")
        self.assertEqual(sources[0]["url_scope"], "authority")
        self.assertIn("Liu_PhD", sources[0]["url"])
        self.assertNotIn("[Catalogue]", authority(dict(key="bdtns:B000429", sources=sources)))

    def test_repeated_short_name_does_not_authorise_a_different_person(self):
        from enrichment.work_credits import credited_names
        witnesses = [dict(scope="work", dataset="bibliography", status="asserted",
                          source=s, ref=s + ":1", names=["Smith, Alice"]) for s in ("a","b")]
        a = dict(authors=["Smith, A."])
        credited_names(a, witnesses[:1])
        self.assertEqual(a["authors"], ["Smith, A."])
        credited_names(a, witnesses + [dict(witnesses[1], names=["Smith, Ann"])])
        self.assertEqual(a["authors"], ["Smith, A."])
        credited_names(a, witnesses)
        self.assertEqual(a["authors"], ["Smith, Alice"])
        b = dict(authors=["Smith, A.R."])
        credited_names(b, witnesses)
        self.assertEqual(b["authors"], ["Smith, A.R."])

    def test_broken_repository_paths_are_only_historical(self):
        bad = [i for k in self.works for s in self.sources(k) for i in s.get("links", ())
               if i.get("check", {}).get("http_status") == 404]
        self.assertTrue(bad)
        self.assertEqual({i["scope"] for i in bad}, {"historical"})
        review = authority(dict(key="bdtns:B001142", sources=self.sources("bdtns:B001142")))
        self.assertIn("id/eprint/6155", review)
        self.assertNotIn("volltexte/2024/6155", review)
