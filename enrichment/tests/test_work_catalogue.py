"""Work identity, authority scope and locator-level evidence."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from enrichment import Catalogue
from enrichment.access import manuscript
from enrichment.build import build
from enrichment.common import ROOT, read, write
from enrichment.publications import extra_citations, work_key
from enrichment.references import ReferenceIndex, parts
from enrichment.work_catalogue import (WorkCatalogue, author_labels, label_scope, label_values,
                                        reviewed_extent, work_families)
from enrichment.work_credits import parse_citation


class WorkTest(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript((ROOT / "schema.sql").read_text())
        for key in ("cdli:1", "bdtns:B000002", "ebl:X", "cdli:4", "cdli:5"):
            db.execute("INSERT INTO work VALUES (?)", (key,))
            dataset = "bdtns_works" if key.startswith("bdtns:") else "cdli_works"
            data = {"citation": "Author, A., Notes, unpubl. ms."} if key.startswith("bdtns:") else {}
            db.execute("INSERT INTO work_record VALUES (?,?,?,'work','asserted',?)",
                       (key, dataset, "test", json.dumps(data)))
        db.executemany("INSERT INTO work_link VALUES (?,?,?,?,'test','test')", [
            ("cdli:1", "bdtns:B000002", "same_work_year_conflict", "confirmed"),
            ("ebl:X", "bdtns:B000002", "same_work", "asserted"),
            ("cdli:1", "cdli:4", "same_work", "candidate"),
            ("cdli:1", "cdli:5", "part_of", "confirmed")])

    def test_graph(self):
        works = WorkCatalogue(self.db)
        self.assertEqual(works.canonical("ebl:X"), "cdli:1")
        self.assertTrue(works.is_unpublished("ebl:X"))
        self.assertFalse(works.is_unpublished("cdli:5"))
        a, b, c = works.records()
        self.assertEqual(a["keys"], ["cdli:1", "bdtns:B000002", "ebl:X"])
        self.assertEqual(a["publication_status"], "unpublished")
        self.assertEqual(len(a["links"]), 4)
        self.assertEqual(b["keys"], ["cdli:4"])
        self.assertEqual(c["keys"], ["cdli:5"])
        self.assertEqual(list(works.records()), [a, b, c])
        self.assertEqual(works.record("ebl:X"), a)
        with self.assertRaises(KeyError):
            works.record("cdli:404")

    def test_scoped_metadata(self):
        nested = dict(details=dict(records=[
            dict(registry="series", ref="123", scope="host", title="Host title", year="1905"),
            dict(registry="book", ref="456", scope="work", title="Chapter", names=["Editor"])]))
        self.db.execute("""INSERT INTO work_record VALUES
            ('cdli:1','bibliography','test','work','confirmed',?)""", (json.dumps(nested),))
        self.db.execute("""INSERT INTO work_label VALUES
            ('cdli:1','isbn','999','999','asserted','host')""")
        item = next(WorkCatalogue(self.db).records())
        self.assertEqual(item["title"], "Chapter")
        self.assertNotIn("year", item)
        self.assertEqual(item["authors"], ["Author, A."])
        self.assertIn(("host", "Host title"), [(t["scope"], t["value"]) for t in item["labels"]])
        self.assertIn(("host", "isbn"), [(t["scope"], t["scheme"]) for t in item["identifiers"]])

    def test_reviewed_print_extents(self):
        keys = {"bdtns:B" + k for k in "006553 001101 000498 007251 000078 005737 006582 007554 001019".split()}
        for dataset in ("work_links", "cdli_matches"):
            for edge in read(ROOT / f"evidence/{dataset}.jsonl.gz"):
                pair = {edge["key"], edge["target"]}
                if keys.isdisjoint(pair) or not edge["relation"].startswith("same_work"):
                    continue
                keys.update(pair)
                self.db.executemany("INSERT OR IGNORE INTO work VALUES (?)", [(key,) for key in pair])
                self.db.execute("INSERT INTO work_link VALUES (:key,:target,:relation,:status,:method,:basis)", edge)
        for dataset in ("cdli_works", "bdtns_works", "bibliography", "cdli_bibliography"):
            for r in read(ROOT / f"evidence/{dataset}.jsonl.gz"):
                if r["key"] in keys:
                    self.db.execute("INSERT INTO work_record VALUES (?,?,?,?,?,?)",
                        (r["key"], dataset, r["source"], r.get("scope", "work"), r["status"], json.dumps(r)))
        works = WorkCatalogue(self.db)
        for key, old, pages in (("cdli:216171", "189-192", "189-203"), ("cdli:31756", "31-58", "31-76"),
                                ("cdli:9102", "439-450", "435-450"), ("cdli:1644419", "1-35", "81-115")):
            w = works.record(key)
            self.assertEqual(w["pages"], pages)
            self.assertIn(pages, w["designation"])
            self.assertTrue(any(s.get("pages") == old for s in w["sources"]))
            self.assertGreaterEqual(len(w["pages_basis"]["via"]), 2)
        self.assertEqual((w["volume"], w["issue"], w["year"]), ("3", "2", "2016"))
        olz = works.record("cdli:31748")
        self.assertEqual((olz["issue"], olz["pages"], olz["columns"]), ("9", "196-197", "392-393"))
        for key, extent in (("cdli:1652279", "411-419"), ("bdtns:B006582", "558-565")):
            self.assertEqual(works.record(key)["columns"], extent)
            self.assertNotIn("pages", works.record(key))
        # Without the actual copy only the catalogue range can be reported.
        delft = works.record("bdtns:B007554")
        self.assertNotIn("columns", delft)
        url = "https://repository.tudelft.nl/file/File_26c5bc24-6909-4b0d-9b5b-6ff254ef372f"
        scan = dict(scope="work", dataset="work_scans", status="asserted", key="doi:10.2143/bior.75.3.3285888",
                    links=[dict(url=url, status="asserted", scope="work")])
        display = dict(pages=delft["pages"])
        reviewed_extent(display, delft["sources"] + [scan], delft["links"])
        self.assertEqual((display["columns"], display["issue"]), ("283-286", "3-4"))
        gomi = works.record("cdli:1652451")
        self.assertEqual(gomi["pages"], "139-140")
        self.assertIn(("source_variant", "[Ergänzungen, OrSP 47/49]"),
                      [(s["scope"], s["value"]) for s in gomi["labels"]])

    def test_extent_requires_a_work_scoped_witness(self):
        key = "bdtns:B006553"
        credit = dict(dataset="bdtns_works", key=key, citation="Iraq 76 (2014) 189-203", status="asserted",
                      scope="work")
        ref = dict(credit, dataset="bibliography", ref="crossref:10.1017/irq.2014.7", pages="189-203")
        link = dict(key="cdli:216171", target=key, relation="same_work_pages_conflict", status="confirmed")
        for witness, edge in ((dict(ref, scope="host"), link), (dict(ref, status="candidate"), link),
                              (dict(ref, pages="189-201"), link), (ref, dict(link, status="candidate"))):
            display = dict(pages="189-192")
            reviewed_extent(display, [credit, witness], [edge])
            self.assertEqual(display, dict(pages="189-192"))

    def test_scoped_labels(self):
        examples = {
            "work": ["TUT", "Berens", "CBT 3", "DAS", "Nisaba 18", "MVN 15", "TCTI 3",
                     "RA 19 (pp. 1-44)", "CDLB 2021/5", "NABU 2003/1", "MLVS I"],
            "series": ["CBT", "AAICAB", "TCTI"],
            "journal": ["Iraq 62", "ZA NF I", "CDLB 2021", "NABU 2003", "AfO 42/43",
                        "RA", "AuOr", "AHDO 3", "AHDO III", "BGDL Waseda University 37", "DAA 1",
                        "Rend. Acc. Linc. VIII/32/1-2", "RMNW 26", "Rocznik Toruniu 9", "UMMAAB 15",
                        "Syria 49/3–4"],
            "host": ["CUSAS 17", "AuOr Suppl. 22", "Fs Sigrist", "CRRAI 45/2",
                     "IFAO Bibliothèque d'Étude 159", "SJMRC 8", "AOAT 401"],
            "surname": ["Mercer", "Mendelsohn", "Such-Gutiérrez", "Owen", "Jagersma"],
            "description": ["BDTNS", "Japanese catalogue "],
            "locator": ["NSGU III pl. 1 no. 9", "pages 29", "Sefarad 64, 405"],
        }
        for scope, labels in examples.items():
            for value in labels:
                with self.subTest(value):
                    self.assertEqual(label_scope("designation", value, "work"), scope)
        self.assertEqual(label_scope("ebl", "SAT", "work"), "series")
        self.assertEqual(label_scope("designation","HLC","work","bdtns:B005779"), "series")
        for fascicle in ("ITT II/1", "ITT II/2", "ITT 2/1"):
            self.assertEqual(label_scope("designation",fascicle,"work","cdli:17906"), "fascicle")
        for title in ("Die Umma-Texte aus den Archäologischen Museen zu Istanbul",
                      "Inventaire des Tablettes de Tello conservées au Musée Impérial Ottoman"):
            self.assertEqual(label_scope("title",title,"work"), "series")
        self.assertEqual(label_scope("title", "Review", "work"), "description")
        self.assertEqual(label_scope("title", "Review", "host"), "host")
        self.assertEqual(label_scope("publication_page", "https://collections.louvre.fr/ark:/53355/cl010151704",
                                     "work"), "object_bibliography")
        self.assertEqual(label_scope("abbreviation", "Nisaba 18", "work", "bdtns:B006172"), "host")
        self.assertEqual(label_scope("abbreviation", "MVN 15", "work", "bdtns:B005842"), "locator")

    def test_series_designation(self):
        source = dict(key="ebl:X", source="ebl", scope="work", status="confirmed",
                      designation="CBT", series_number="3")
        self.assertEqual(list(label_values(source, {})), [
            ("designation", "CBT", "series", "confirmed"),
            ("designation", "CBT 3", "work", "asserted")])
        for book in ("TUT", "Berens"):
            record = dict(source, designation=book, series_number="16")
            self.assertEqual(list(label_values(record, {})), [("designation", book, "work", "confirmed")])
        self.assertEqual(list(label_values(dict(source, scope="host"), {})),
                         [("designation", "CBT", "host", "confirmed")])

    def test_quoted_heading(self):
        for key, heading, title, scope in (
                ("bdtns:B007711", "Tablet Fragments", "277Tablet Fragments", "source_variant"),
                ("bdtns:B006317", "[Review of] A. Author, Texts", "Texts", "reviewed_work")):
            self.db.execute("INSERT INTO work VALUES (?)", (key,))
            citation = dict(citation=f'Author, A., "{heading}", Journal 1')
            nested = dict(details=dict(records=[
                dict(registry="index", ref="123", scope="work", title=title)]))
            for dataset, data in [("bdtns_works", citation), ("bibliography", nested)]:
                self.db.execute("INSERT INTO work_record VALUES (?,?,?,'work','asserted',?)",
                                (key, dataset, "test", json.dumps(data)))
            item = WorkCatalogue(self.db).record(key)
            self.assertEqual(item["title"], heading)
            self.assertIn(title, [source.get("title") for source in item["sources"]])
            self.assertEqual({(t["value"], t["scope"]) for t in item["labels"] if t["field"] == "title"},
                             {(title, scope), (heading, "work")})

    def test_author_year(self):
        cdli = dict(source="cdli", key="cdli:1", scope="work", dataset="cdli_works",
                    authors=["Civil, Miguel"], year="2011", status="confirmed")
        bdt = dict(key="bdtns:B007629", scope="work", status="asserted")
        source = dict(dataset="bibliography", names=["Witzig, Sophia", "Editor, Eve"],
                      year="2023", **bdt)
        family = dict(sources=[
            cdli, dict(cdli, scope="host", authors=["George, Andrew"]),
            dict(cdli, status="candidate", year="2012"),
            dict(cdli, year="TBD"), dict(cdli, authors=["Miguel Civil"]),
            dict(dataset="bdtns_works", citation="Witzig. S., Dissertation, Lyon 2023", **bdt),
            source, dict(source, year="2024"), dict(source, key="bdtns:B123456", year="2000")])
        self.assertEqual(list(author_labels(family)),
                         [("Civil 2011", "asserted"), ("Witzig 2023", "asserted")])

    def test_byline_years_are_scoped_to_the_supplied_credit(self):
        source = dict(key="cdli:34642", scope="work", dataset="cdli_works",
                      authors=["Ozaki Tohru"], year="2002", status="confirmed")
        # The publisher explains both names on SANTAG 7. A name from
        # another work or a different edition cannot supply the year.
        family = dict(year="2002", sources=[
            source, dict(source, dataset="literature", authors=["Tōru Gomi"]),
            dict(source, scope="host", authors=["Manuel Molina"]),
            dict(source, year="2020", authors=["Tohru Ozaki"]),
            dict(source, status="candidate", authors=["J. Nicholas Reid"]),
            dict(source, authors=["Unknown Person"])])
        self.assertEqual(list(author_labels(family)), [("Gomi 2002", "asserted"), ("Ozaki 2002", "asserted")])
        self.assertFalse(list(author_labels(dict(family, publication_status="unpublished"))))
        family["sources"] = [dict(source, authors=["Agnès Garcia Ventura"]),
                             dict(source, authors=["Palmiro Notizia, Francesco Pomponio"])]
        self.assertEqual({name for name, _ in author_labels(family)},
                         {"Garcia Ventura 2002", "Notizia 2002", "Pomponio 2002"})
        self.assertFalse(list(author_labels(dict(family, year="2001"))))

    def test_credited_review(self):
        citation = 'Gomi, T., "[Review of] M. Sigrist, Texts, 1993", Archiv 42-43 (1995-96) 230-231'
        self.db.execute("""INSERT INTO work_record VALUES
            ('cdli:4','bdtns_works','bdtns','work','asserted',?)""",
                        (json.dumps(dict(citation=citation)),))
        nested = dict(details=dict(records=[
            dict(registry="index", ref="123", scope="work", names=["Gomi, T.", "Sigrist, M."]),
            dict(registry="book", ref="456", scope="host", responsibility="ed. by T. Gomi")]))
        self.db.execute("""INSERT INTO work_record VALUES
            ('cdli:4','bibliography','test','work','confirmed',?)""", (json.dumps(nested),))
        record = WorkCatalogue(self.db).record("cdli:4")
        self.assertEqual(record["citation"], citation)
        self.assertEqual(record["year"], "1995-96")
        self.assertEqual(record["authors"], ["Gomi, T."])
        self.assertNotIn("editors", record)
        parsed, = [s["parsed"] for s in record["sources"] if "parsed" in s]
        self.assertEqual(parsed["status"], "asserted")
        self.assertEqual(list(author_labels(record)), [])

    def test_explicit_credits(self):
        def credit(citation, key="bdtns:B000002", unpublished=False, authorities=()):
            source = dict(dataset="bdtns_works", key=key, citation=citation)
            return parse_citation(source, authorities, unpublished)

        self.assertEqual(credit('Otsu, T., and Fujimoto, M., "Title 1910", Journal 2 (1994) 1-3'),
                         dict(authors=["Otsu, T.", "Fujimoto, M."], title="Title 1910", year="1994"))
        self.assertEqual(credit('Focke, K., "Archive (1910) 12", forthcoming'),
                         dict(authors=["Focke, K."], title="Archive (1910) 12"))
        self.assertEqual(credit('Ishida, K. (ed.), Seals, Tokyo 1991'), dict(editors=["Ishida, K."]))
        self.assertEqual(credit('Sauren, H. [edited by T. Ozaki], Plates, Messina 2020'),
                         dict(authors=["Sauren, H."], editors=["T. Ozaki"]))
        self.assertEqual(credit("Barton, G.A., Documents", authorities=[
            dict(key="bdtns:B000002", responsibility="ed. by George Aaron Barton")]),
            dict(editors=["Barton, G.A."]))
        self.assertEqual(credit("Krausz, J. (with the collaboration of F. Hommel), Title"),
                         dict(authors=["Krausz, J."], contributors=["F. Hommel"]))
        self.assertNotIn("authors", credit("Bauer, T., Review", key="bdtns:B006702"))
        self.assertEqual(credit("Anonymous, Title"), {})
        self.assertNotIn("year", credit('Sigrist, M., "Notes", Journal 1 (2005) 1, unpubl. ms.',
                                        unpublished=True))

    def test_manuscript_dates_are_not_imprints(self):
        def credit(tail):
            source = dict(dataset="bdtns_works", key="bdtns:B007159",
                          citation="Lafont, B., Yıldız, F., and Maekawa, K., " + tail)
            return parse_citation(source, [], True)
        actual = credit("Tablettes, III, unpubl. ms. 2018")
        self.assertEqual(actual["title"], "Tablettes, III")
        self.assertEqual(actual["manuscript_date"], "2018")
        self.assertNotIn("year", actual)
        self.assertEqual(credit("Tablets, 2004-09, unpubl. ms.")["manuscript_date"], "2004-09")
        self.assertEqual(credit("Tablets, unpubl. ms., 4 vols., 1996-2015")["title"], "Tablets")
        for ambiguous in ("Tablets, unpubl. photos, 2017, unpubl. ms.",
                          "Tablets, unpubl. ms. (received 2012.08.29)",
                          "Tablets, 2011--, unpubl. ms.", "Tablets, 2005 [unpublished]"):
            self.assertNotIn("manuscript_date", credit(ambiguous))

    def test_louvre_credit(self):
        source = dict(dataset="louvre", scope="work", status="confirmed", key="citation:x", year="1910",
                      citation="Cros, Gaston ; Heuzey, Léon, « Inscription », dans Fouilles, Paris, 1910")
        parsed = parse_citation(source, [], False)
        self.assertEqual(parsed, dict(authors=["Cros, Gaston", "Heuzey, Léon"], title="Inscription"))
        record = dict(sources=[dict(source, parsed=parsed)], year="1910")
        self.assertEqual(list(author_labels(record)), [("Cros 1910", "asserted"), ("Heuzey 1910", "asserted")])
        self.assertEqual(list(author_labels(dict(record, year="1911"))), [])
        self.assertEqual(list(author_labels(dict(record, publication_status="unpublished"))), [])
        editors = dict(source, citation="Janowski, Bernd ; Wilhelm, Gernot (dir.), Texte, 2004")
        self.assertEqual(parse_citation(editors, [], False),
                         dict(editors=["Janowski, Bernd", "Wilhelm, Gernot"]))

    def test_reverse_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            (src / "girsu.json").write_text('{"catalogue_size": 1}')
            (src / "collections.json").write_text('{"base": {}}')
            common = dict(source_id="P000001", status="confirmed", basis="fixture")
            write(src / "girsu.jsonl.gz", [dict(common, source="girsu", details=dict(partition="catalogue"))])
            write(src / "cdli.jsonl.gz", [dict(common, source="cdli", details=dict(snapshot="base"),
                publications=[dict(key="cdli:1", designation="DAS", reference="123")])])
            write(src / "cdli_works.jsonl.gz", [
                dict(key="cdli:1", source="cdli", status="confirmed", designation="DAS",
                     authors=["Lafont, Bertrand"], year="1985"),
                dict(key="cdli:2", source="cdli", status="confirmed", designation="MCS 1")])
            path = src / "fixture.sqlite3"
            build(path, src)
            with Catalogue(path) as catalogue:
                hit, = catalogue.find_work("Lafont 1985")
                work = catalogue.works.record(hit["key"])
                self.assertIn("author_year", {item["field"] for item in work["labels"]})
                self.assertEqual(catalogue.work(work["key"])["tablets"], ["P000001"])
                self.assertEqual(catalogue.works.record("cdli:2")["designation_scope"], "journal")
                self.assertTrue(catalogue.find_work("MCS 1"))
                with self.assertRaises(ValueError):
                    catalogue.resolve_work("MCS 1")

    def test_occurrence_ids_and_reporters(self):
        self.assertIsNone(work_key(dict(key="oracc:P000001:primary")))
        self.assertIsNone(work_key(dict(key="bm:bibliography:10121")))
        self.assertEqual(work_key(dict(key="carmentis:KMKG&lang=fr",
            url="https://example.org/?docid=alma123&lang=fr")), "carmentis:alma123")
        entry, = extra_citations(dict(source="relations_keibi", status="asserted",
            url="https://example.org/", details=dict(credit="Register", key="keibi:38:287",
                                                      reference="Summary, BM 123")))
        self.assertEqual(entry["type"], "register_entry")
        self.assertEqual(entry["key"], "keibi:38:287")

    def test_explicit_manuscript(self):
        self.assertTrue(manuscript(dict(citation="Corrigenda, 2005 [unpubl. ms. included in PTST 2]")))
        self.assertFalse(manuscript(dict(citation='"Unpublished Lagash Texts", MCS 5 (1955) 27-32')))


class ReferencesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        write(Path(tmp.name) / "cdli_works.jsonl.gz", [
            dict(key="cdli:1", designation="RA 19 (pp. 1-44)", authors=["Jean"], year="1922"),
            dict(key="cdli:2", designation="CDLB 2021/5"),
            dict(key="cdli:131988", designation="DoCu"),
            dict(key="cdli:63638", designation="DCS"),
            dict(key="cdli:220595", designation="CTPSM 1"),
            dict(key="cdli:231444", designation="NFT", authors=["Cros", "Thureau-Dangin"]),
            dict(key="cdli:19883", designation="Michalowski Letters", authors=["Michalowski"]),
            dict(key="cdli:223528", designation="TCTI 3", year="TBD",
                 authors=["Lafont, Bertrand", "Yıldız, Fatma", "Maekawa, Kazuya"]),
            dict(key="cdli:1645537", designation="RIME 3/2")])
        write(Path(tmp.name) / "bdtns_works.jsonl.gz", [
            dict(key="bdtns:B007159", citation="Lafont, B., Yıldız, F., and Maekawa, K., "
                                                 "Tablettes cunéiformes, III, unpubl. ms. 2018")])
        self.index = ReferenceIndex(Path(tmp.name))
        self.index.catalogue(dict(source_id="P1", source="cdli", publications=[
            dict(key="cdli:1", designation="RA 019 (pp. 1-44)"),
            dict(key="cdli:2", designation="Ozaki CDLB 2021/5")]))
        self.index.catalogue(dict(source_id="P2", source="cdli", status="candidate",
            publications=[dict(key="cdli:1", designation="RA 019 (pp. 1-44)")]))

    def test_attested_suffix_and_work_identity(self):
        cdli, bdt = "cdli:1", "bdtns:B007159"
        def complete(relation):
            pid = "P" + relation
            self.index.families = work_families(self.index.works, [
                dict(key=cdli, target=bdt, relation=relation, status="confirmed")])
            self.index.catalogue(dict(source_id=pid, source="cdli", publications=[
                dict(key=cdli, designation="Collected Studies", reference="16 3")]))
            self.index.catalogue(dict(source_id=pid, source="bdtns", publications=[
                dict(key=bdt, designation="Collected Studies, p. 16 no. 3", reference="p. 16 no. 3")]))
            return self.index.resolve(pid, dict(designation="Collected Studies, p. 016 no. 03"))

        key, details = complete("same_work")
        self.assertEqual(key, cdli)
        self.assertEqual(details["reference"], "p. 016 no. 03")
        self.assertIsNone(complete("part_of"))
        self.assertIsNone(complete("has_part"))
        self.assertIsNone(self.index.resolve("Psame_work", dict(designation="Collected Studies 16 4")))

    def test_pushkin_volume_precedes_text_number(self):
        key, details = self.index.resolve("P1", dict(designation="CTPSM 1, 065 & 066",
                                                   series="CTPSM", reference="1, 065 & 066"))
        self.assertEqual((key, details["series"], details["reference"]),
                         ("cdli:220595", "CTPSM 1", "065 & 066"))

    def test_siglum_requires_same_plate_and_item(self):
        self.index.catalogue(dict(source_id="P3", source="bdtns", publications=[
            dict(key="bdtns:B007159", designation="Babyloniaca 3, pl. 2 no. 7", reference="pl. 2 no. 7")]))
        for label in ("Babyl. 3, pl. 2 no. 8", "Babyl. 3, p. 2 no. 7", "Babyl. 3, pl. 3 no. 7"):
            self.assertIsNone(self.index.resolve("P3", dict(designation=label)))
        good = dict(designation="Babyl. 3, pl. 2 no. 7")
        self.assertEqual(self.index.resolve("P3", good)[1]["reference"], "pl. 2 no. 7")
        self.assertIsNone(self.index.resolve("P1", good))

    def test_article(self):
        self.assertEqual(self.index.resolve("P1", dict(designation="RA 19, 044"))[0], "cdli:1")
        self.assertIsNone(self.index.resolve("P1", dict(designation="RA 19, 44-45")))
        self.assertIsNone(self.index.resolve("P2", dict(designation="RA 19, 44")))
        _, conflict = self.index.resolve("P1", dict(designation="RA 19, 44", year="1911"))
        self.assertEqual(conflict["key_status"], "candidate")
        self.assertEqual(conflict["key_conflict"], ["year"])
        self.assertEqual(self.index.resolve("P1", dict(designation="CDLB 2021/005 5"))[0], "cdli:2")
        self.assertIsNone(self.index.resolve("P1", dict(designation="CDLJ 2021/005 5")))

    def test_compound(self):
        pub = dict(designation="P. Michalowski, Letters 110:220; Jean, RA 19, 44")
        self.assertIsNone(self.index.resolve("P1", pub))
        a, b = parts(dict(source="history"), pub, 2)
        self.assertEqual(a["parent_position"], 2)
        self.assertEqual(a["reference"], "110:220")
        self.assertEqual(b["designation"], pub["designation"][b["start"]:b["end"]])
        self.assertEqual(self.index.resolve("P1", a)[0], "cdli:19883")
        self.assertEqual(self.index.resolve("P1", b)[0], "cdli:1")
        self.assertIsNone(self.index.resolve("P1", dict(designation="Letters 12")))
        _, rime = self.index.resolve("P1", dict(designation="RIME 3/2.01.02.013, ex. add06"))
        self.assertEqual(rime["reference"], ".01.02.013, ex. add06")
        joined = dict(designation="ITT 2, 00902 + ITT 5, 06850")
        self.assertIsNone(self.index.resolve("P1", joined))
        children = list(parts(dict(source="history"), joined, 0))
        self.assertEqual([x["reference"] for x in children], ["00902", "06850"])

    def test_qualified_sigla_are_not_item_numbers(self):
        for label, key, reference in (("DoCu Strasbourg 48", "cdli:63638", "48"),
                                      ("DoCu EPHE 343", "cdli:131988", "343"),
                                      ("DoCu 343", "cdli:131988", "343"),
                                      ("Thureau-Dangin, NFT p. 056-057", "cdli:231444", "p. 056-057")):
            found, details = self.index.resolve("P1", dict(designation=label))
            self.assertEqual((found, details["reference"]), (key, reference))
        self.assertIsNone(self.index.resolve("P1", dict(designation="DoCu Unknown 48")))

    def test_projected_volume(self):
        primary = dict(designation="TCTI 3, 05493", year="2018",
                       authors="Lafont, Bertrand, Yıldız, Fatma & Maekawa Kazuya")
        key, match = self.index.resolve("P1", primary)
        self.assertEqual(key, "cdli:223528")
        self.assertEqual(match["key_status"], "asserted")
        self.assertIn("B007159", match["key_basis"])
        for variant in (dict(year="1912"), dict(authors="Lafont, Bertrand")):
            _, result = self.index.resolve("P1", {**primary, **variant})
            self.assertEqual(result["key_status"], "candidate")
