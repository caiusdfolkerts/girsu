"""Integration examples from the supplied data. No network or SQLite file needed."""
from hashlib import sha256
import json
from unittest import TestCase, skipUnless

from enrichment.common import ROOT, read, sha

DATA = ROOT / "data"
SAMPLE = {"P102671","P105787","P109033","P111736","P116456","P128464","P134254",
          "P134572","P218035","P317343","P317345","P502342","P512826",
          "P204857","P380656","P111230","P115266","P116713","P550474",
          "P113310","P207514","P254349","P114055","P113590","P286375","P286387",
          "P100306","P102111","P105706","P112793","P114843","P118619","P127907",
          "P127908","P128318","P135253","P142561","P203822","P274318","P274321",
          "P274322","P319306","P320170","P332248","P362379","P375009","P423472","P458846"}


@skipUnless((DATA/"manifest.json").is_file(), "Requires the exported release")
class Release(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DATA/"manifest.json").read_bytes())
        cls.population = json.loads((ROOT/"evidence/girsu.json").read_bytes())
        cls.works = {x["key"]:x for x in read(DATA/"works.jsonl.gz")}
        cls.entries = {}
        cls.ids = []
        # The population check needs every key. Reading complete entries also
        # exercises the JSON encoding of all the ordinary and difficult cases.
        for item in read(DATA/"catalogue.jsonl.gz"):
            pid = item["source_id"]
            cls.ids.append(pid)
            if pid in SAMPLE:
                cls.entries[pid] = item

    def test_population_and_hashes(self):
        for name in ("works", "catalogue"):
            self.assertEqual(sha(DATA/(name+".jsonl.gz")), self.manifest[name]["sha256"])
        self.assertEqual(self.manifest["works"]["records"], len(self.works))
        self.assertEqual(self.manifest["catalogue"]["records"], len(self.ids))
        self.assertEqual(self.ids, sorted(set(self.ids)))
        self.assertEqual(len(self.ids), self.population["catalogue_size"])
        self.assertEqual(sha256("".join(p+"\n" for p in self.ids).encode()).hexdigest(),
                         self.population["ids_sha256"])

    def test_louvre_identity_and_line_numbers(self):
        x = self.entries["P109033"]
        self.assertEqual(x["designation"], "DAS 311")
        self.assertEqual(x["girsu"]["numbered_lines"], 10)
        numbers = {(i["scheme"],i["value"]) for i in x["identifiers"] if i["status"]=="confirmed"}
        self.assertTrue({("bdtns","028614"), ("louvre","cl010151815"), ("ebl","AO.27506")} <= numbers)
        for field, mark in (("museum_no","AO 27506"), ("excavation_no","AOTc 311"),
                            ("accession_no","AOTc 311")):
            self.assertIn(mark, [i["value"] for i in x["object"][field]])
        counts = next(i["counts"]["text"] for i in x["observations"] if i["kind"]=="display_counts")
        self.assertEqual((counts["numbered_rows"], counts["dash_rows"]), (11,1))
        kinds = {r["kind"] for r in x["resources"] if r.get("url") and r["status"] in ("asserted","confirmed")}
        self.assertTrue({"photo","hand_copy","annotated_edition","transliteration"} <= kinds)
        self.assertGreaterEqual(sum(a["kind"]=="contribution" for a in x["editorial_history"]),3)

    def test_royal_genre_and_seal_legend_on_an_administrative_tablet(self):
        x = self.entries["P113310"]["document"]
        self.assertEqual({i["value"] for i in x["genre"]}, {"Administrative", "Royal Inscription"})
        context, = [i for i in x["genre_note"] if i.get("scope") == "cross_check"]
        self.assertEqual((context["seal_id"], context["composite"]), ("S005787", "Q001747"))
        for pid in ("P207514", "P254349"):
            # The two lists disagree in one case. The other is a royal object.
            self.assertFalse(any(i.get("composite") for i in self.entries[pid]["document"].get("genre_note", ())))

    def test_month_comparisons_keep_date_qualifiers_and_damaged_signs(self):
        def date(pid):
            return next(i["details"] for i in self.entries[pid]["review"]
                        if i["kind"] == "date_label_difference" and i["details"]["provider"] == "cdli")
        x = date("P114055")
        self.assertEqual((x["fields"],x["value"]), (["month"],"Šulgi.24.06.00 (us2 year)"))
        self.assertEqual(x["month_context"]["umma_parallel"], 12)
        mark, = [i for i in self.entries["P113590"]["observations"] if i["kind"]=="month_formula"]
        self.assertEqual(mark["status"], "candidate")
        self.assertTrue(mark["damaged_marker"] and mark["intercalary"])
        for pid in ("P286375","P286387"):
            self.assertEqual(self.entries[pid]["girsu"]["atf_state"], "no_atf")
            self.assertNotIn("month_context", date(pid))
            self.assertEqual(date(pid)["fields"], ["month"])

    def test_cited_studies_and_supplementary_collation(self):
        x = self.entries["P109033"]
        refs = {(r.get("work_key"), r.get("reference")) for r in x["publications"]
                if r["status"] in ("asserted","confirmed") and r["scope"] != "historical"}
        self.assertTrue({("cdli:16269","311"), ("cdli:1749484","p. 280"),
                         ("bdtns:B007629","II, p. 79")} <= refs)
        das = self.works["cdli:16269"]
        self.assertIn("bdtns:B000633", das["keys"])
        self.assertFalse(any(i["scheme"]=="isbn" and i["value"]=="2-86538-144-0"
                             and i["status"] in ("asserted","confirmed") for i in das["identifiers"]))
        self.assertTrue(any(r.get("work_key")=="cdli:16269" and r["type"]=="collation"
                           and r["reference"]=="p. 80" for r in self.entries["P111736"]["publications"]))

    def test_firth_table_and_month_name_are_different_passages(self):
        x = self.entries["P109033"]
        row, = [r for r in x["publications"] if r.get("designation") == "Firth, ATR 54"]
        self.assertEqual((row["reference"], row["registered_lines"]), ("p. 58, Table 1, DAS 311", "obv. 4"))
        self.assertEqual(row["formats"], ["transliteration_excerpt"])
        self.assertTrue(row["url"].endswith("#page=2"))
        self.assertIn("P112793", row["study_notes"][0]["note"])
        self.assertFalse(any(r["target"] == "P112793" for r in x["relationships"]))
        formula, = [i for i in x["observations"] if i["kind"] == "month_formula"]
        self.assertEqual((formula["location"], formula["girsu_month"]), ("tablet rev. 5", 6))

    def test_disputed_object_and_text_do_not_merge_through_editions(self):
        for pid in ("P127907", "P127908", "P317343", "P362379"):
            x = self.entries[pid]
            self.assertEqual(x["designation_status"], "candidate")
            self.assertIn("object_text_conflict", {i["kind"] for i in x["review"]})
            resources = [r for r in x["resources"] if r["kind"] in ("transliteration", "annotated_edition")]
            self.assertTrue(resources)
            self.assertEqual({r["status"] for r in resources}, {"candidate"})
        # A different ePSD2 reading on P320170 has independent support.
        texts = self.entries["P320170"]["resources"]
        self.assertTrue(any(i["kind"] == "annotated_edition" and i["status"] == "asserted" for i in texts))
        self.assertTrue(any(i.get("url") == "https://cdli.earth/inscriptions/2347727/atf"
                            and i["status"] == "candidate" for i in texts))
        dates = self.entries["P375009"]["document"]["date"]
        self.assertEqual({(d["component"], d["value"], d["status"]) for d in dates if d.get("component")},
                         {("BDTNS 067050 · BM 094745", "XXXX - 05 - 00", "asserted"),
                          ("BDTNS 066562 · BM 093745", "IS04 - 00 - 00", "candidate")})
        self.assertEqual({i["scope"] for i in self.entries["P135253"]["identifiers"]
                          if i["scheme"] == "bdtns" and i["value"] == "007046"}, {"parallel edition"})

    def test_registration_scope_and_unregistered_suffixed_inventory(self):
        for pid, scope in (("P100306", "component"), ("P319306", "record")):
            flag, = [r for r in self.entries[pid]["review"] if r["kind"] == "bm_link_inventory_conflict"]
            self.assertEqual(flag["context"]["scope"], scope)
            self.assertEqual(flag["context"]["value"], flag["details"]["value"])
        unregistered = self.entries["P102111"]["identifiers"]
        for key in ("W_-13073-a", "WCT66141"):
            self.assertEqual({(i["status"], i["scope"]) for i in unregistered if i["value"] == key},
                             {("candidate", "component")})
        self.assertTrue(any(i["value"] == "WCT174239" and i["status"] == "confirmed" for i in unregistered))

    def test_competing_places_and_comparative_citations(self):
        x = self.entries["P105706"]
        self.assertTrue(any("FactGrid" in t.get("qualification", "") for t in x["object"]["provenience"]))
        note, = [i for i in x["review"] if i["kind"] == "provenience_difference" and "readings" in i["details"]]
        places = {i["source"]:i for i in note["details"]["readings"]}
        self.assertTrue(places["cdli"]["uncertain"])
        self.assertEqual(places["bdtns"]["value"], "Nippur")
        self.assertNotIn("factgrid", places)
        self.assertNotIn("missing_bdtns_record", {i["kind"] for i in self.entries["P332248"]["review"]})
        for pid, reported in (("P423472","p. 180, no. 104, Sale Documents, Uncertain provenance"),
                              ("P142561","p. 281, n. 54")):
            self.assertTrue(any(x.get("reference") == reported and x["status"] in ("asserted","confirmed")
                                for x in self.entries[pid]["publications"]))
        self.assertTrue(any(x.get("designation") == "Huber 2022" and x["status"] == "asserted"
                            for x in self.entries["P118619"]["publications"]))

    def test_direction_is_distinct_from_the_direction_of_the_citation(self):
        for a,b,kind,status in (("P203822","P128318","copy_comparison","asserted"),
                                ("P114843","P458846","listed_exemplar","candidate")):
            def link(pid, other):
                row, = [r for r in self.entries[pid]["relationships"] if r["kind"] == kind and r["target"] == other]
                return row
            forward, reverse = link(a,b), link(b,a)
            self.assertEqual((forward["direction"],reverse["direction"]), ("out","in"))
            self.assertEqual((forward["status"],reverse["status"]), (status,status))
            if kind == "copy_comparison":
                for r in (forward,reverse):
                    self.assertEqual(r["observations"][0]["orientation"], "unspecified")
        self.assertEqual(self.entries["P274318"]["girsu"]["scope"], "seal legend only")
        for p in ("P274321","P274322"):
            self.assertTrue(self.entries[p]["girsu"]["placeholders_only"])
            self.assertFalse(any(r["status"] in ("asserted","confirmed") and r["kind"] == "transliteration"
                                 for r in self.entries[p]["resources"]))

    def test_coexisting_readings_and_catalogue_only_records(self):
        x,y = self.entries["P317343"],self.entries["P317345"]
        self.assertEqual(y["girsu"]["atf_state"], "no_atf")
        self.assertEqual(self.entries["P105787"]["girsu"]["atf_state"], "no_numbered_lines")
        self.assertEqual(x["designation_status"], "candidate")
        self.assertTrue(any(r.get("work_key")=="cdli:110425" and r["status"]=="confirmed"
                            for r in y["publications"]))
        self.assertFalse(any(r.get("work_key")=="cdli:110425" and r["status"] in ("confirmed","asserted")
                             for r in x["publications"]))
        self.assertEqual(self.entries["P512826"]["designation_status"], "candidate")
        self.assertTrue(any(r["kind"]=="factgrid_crossed_aliases" for r in self.entries["P128464"]["review"]))
        self.assertTrue(any(r["kind"]=="cdli_changed_provenience" for r in self.entries["P134572"]["review"]))
        self.assertTrue(any(r["kind"]=="remark_edition_disagreement" for r in self.entries["P218035"]["review"]))
        self.assertEqual({i["status"] for i in self.entries["P134254"]["identifiers"]
                          if (i["scheme"],i["value"])==("bdtns","187725")}, {"candidate"})

    def test_redirect_envelope_and_parallel(self):
        retired = self.entries["P502342"]
        self.assertEqual(retired["cdli"]["scope"], "historical")
        self.assertTrue(any(r["kind"]=="cdli_redirect" and r["target"]=="P500429"
                            for r in retired["relationships"]))
        self.assertTrue(any(r["direction"]=="within" and r["kind"]=="envelope_of"
                            and r["target"]=="ebl:BM.13052" and r["origin"]=="ebl:BM.13052.A"
                            for r in self.entries["P116456"]["relationships"]))
        kinds = {r["kind"] for r in self.entries["P102671"]["relationships"] if r["target"]=="P333949"}
        self.assertEqual(kinds, {"historical_text_parallel"})

    def test_registration_collision_does_not_create_a_join(self):
        x = self.entries["P204857"]
        self.assertEqual({i["status"] for i in x["identifiers"] if i["value"] == "P380656"}, {"candidate"})
        self.assertFalse(any(i["target"] == "P380656" for i in x["relationships"]))
        self.assertTrue(any("P380656" in str(i.get("designation")) and i["status"] == "candidate"
                            and i["citation_class"] == "catalogue_label" for i in x["publications"]))
        values = {r["value"]:r["status"] for r in self.entries["P380656"]["object"]["accession_no"]}
        self.assertEqual(values["1906,0512.163"], "asserted")
        self.assertEqual(values["1906-05-12, 0133"], "candidate")
        join, = [r for r in self.entries["P116713"]["relationships"] if r["kind"] == "join"]
        self.assertEqual(len(join["evidence"]), 2)

    def test_passage_boundaries_and_corrected_page(self):
        links = {x["url"].split("#")[-1]: x["coverage"] for x in self.entries["P111230"]["resources"]
                 if x["kind"] == "translation" and "Diakonoff" in x.get("reference", "")}
        self.assertEqual(links["page=121"], "obv. 1–4, rev. 1–3")
        self.assertIn("seal impression", links["page=122"])
        self.assertTrue(any(x.get("reference") == "Vermaak, JSem 17, p. 462" and x["coverage"] == "ll. 1–9"
                            for x in self.entries["P115266"]["resources"]))
        self.assertTrue(any(x["kind"] == "afo_page_conflict" for x in self.entries["P115266"]["review"]))
        self.assertTrue(any(x.get("reference") == "CDLB 2024:4, §2.3" and x["kind"] == "translation"
                            and "only" in x["coverage"] for x in self.entries["P550474"]["resources"]))

    def test_scans_require_actual_matching_citations(self):
        import csv
        from enrichment.access import scan_url
        direct = []
        for work in self.works.values():
            for record in work["sources"]:
                if record["dataset"] == "work_scans":
                    link, = record["links"]
                    witness = link["witness"]
                    self.assertEqual(scan_url(witness["url"]), link["url"])
                    self.assertIn(witness["source_id"], self.ids)
                    direct.append((record["key"], link["url"], record["source"], link["scope"]))
        with (ROOT / "acquire/work_scans.tsv").open(encoding="utf-8", newline="") as src:
            wanted = [(r["key"], r["url"], s, r["scope"]) for r in csv.DictReader(src, delimiter="\t")
                      for s in r["sources"].split(",")]
        self.assertCountEqual(direct, wanted)
        self.assertFalse(any(k == "cdli:18567" and "6413.pdf" in u for k,u,s,scope in direct))
        self.assertTrue(any(k == "bdtns:B006102" and "6413.pdf" in u for k,u,s,scope in direct))
        self.assertEqual(sum(k == "bdtns:B001093" and scope == "part" for k,u,s,scope in direct), 2)

    def test_dissertation_and_printed_dates(self):
        thesis = self.works["bdtns:B007629"]
        self.assertEqual(thesis["authors"], ["Witzig, Sophia"])
        self.assertEqual(thesis["school"], "Université Lumière Lyon 2")
        self.assertIn("Girsu/Lagaš", thesis["title"])
        self.assertEqual(thesis["entry_type"], "phdthesis")
        self.assertNotIn("publisher", thesis)
        self.assertIn("Witzig. S.,", thesis["citation"])
        self.assertEqual(self.works["bdtns:B001142"]["year"], "2006")
        self.assertEqual(self.works["cdli:49534"]["year"], "1962")
        self.assertIn("date_basis", self.works["bdtns:B007576"])

    def test_chapter_credits_and_conflicting_pagination(self):
        from enrichment.display import authority
        chapter = self.works["bdtns:B005858"]
        self.assertEqual(chapter["authors"], ["Notizia, P."])
        self.assertIn("Biga, Maria Giovanna", chapter["editors"])
        self.assertEqual(chapter["pages"], "269-291")
        rendered = authority(chapter)
        for variant in ("237-260", "269-291", "269-292"):
            self.assertIn(variant, rendered)
        self.assertEqual(self.works["bdtns:B005766"]["authors"], ["Michalowski, P."])
        self.assertEqual(self.works["bdtns:B007244"]["authors"], ["Steinkeller, P."])

    def test_publisher_place_and_source_credit(self):
        newell = self.works["cdli:103883"]
        self.assertEqual(newell["publisher"], ["University of Chicago Press"])
        self.assertEqual(newell["address"], "Chicago")
        self.assertTrue(any(s.get("publisher") == "Chicago" for s in newell["sources"]))
        self.assertEqual(self.works["cdli:226590"]["publisher"], ["Clearstory Creative Digital Publishers"])
        self.assertNotIn("publisher", self.works["bdtns:B005779"])
        self.assertNotIn("address", self.works["cdli:118272"])
        self.assertNotIn("P[etrovič]", self.works["bdtns:B000039"]["title"])

    def test_sparse_works_have_readable_stable_keys(self):
        from enrichment.display import authority
        headings = {key: authority(w) for key, w in self.works.items()}
        self.assertIn("BibTeX Lafont2010TCTI3", headings["cdli:172513"])
        self.assertIn("Proposed work", headings["arce:59557"])
        self.assertNotIn("title", self.works["arce:59557"])
        self.assertFalse([k for k, s in headings.items() if " ·  · " in s])
