"""Offline crosswalk regression checks and pinned evidence spot checks."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from enrichment.acquire import american as a
from enrichment.acquire import american_hollis as h


EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


def rows(name):
    with gzip.open(EVIDENCE / ("american_" + name + ".jsonl.gz")) as stream:
        return {r["source_id"]: r for r in map(json.loads, stream)}


class TestAmerican(unittest.TestCase):
    def test_public_get_checks_wildcard_exclusions(self):
        with patch.dict(a.RULES, clear=True), patch.object(a.requests, "get") as get:
            get.return_value.status_code = 200
            get.return_value.content = b"User-agent: *\nDisallow: /item/*private$\n"
            with self.assertRaisesRegex(ValueError, "Disallowed"):
                a.public_get("https://example.org/item/123private")
            self.assertEqual(get.call_count, 1)

    def test_isac_crosscheck(self):
        record = {"museum_no": "OIM A00123", "height": 57, "width": 44, "thickness": 18}
        doc = {"AdmGUIDValue": ["abc"], "irn": 1234, "RegistrationNumber": ["A123"],
               "DimDimensions": ["44 x 57 x 18 mm"], "ProSiteLevel1": ["Telloh"],
               "old_register": {"Provenience": "Umma"}}
        result = a.isac_row(record, "abc", doc)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual([x["kind"] for x in result["issues"]], ["legacy_provenience_difference"])
        doc["DimDimensions"] = ["15 X 98 X 31 MM"]
        result = a.isac_row(record, "abc", doc)
        self.assertIn("dimensions_difference", {x["kind"] for x in result["issues"]})
        self.assertEqual(result["object"]["dimensions"], "15 X 98 X 31 MM")
        doc["RegistrationNumber"] = ["A123B"]
        self.assertEqual(a.isac_row(record, "abc", doc)["status"], "candidate")
        with self.assertRaises(ValueError):
            a.isac_row(record, "wrong", doc)

    def test_shared_identifier_and_components(self):
        d = rows("isac")
        for p in ["P110021", "P110050"]:
            self.assertIn("shared_isac_uuid", {i["kind"] for i in d[p]["issues"]})
        self.assertEqual(len(d["P110021"]["details"]["components"]), 2)
        self.assertNotIn("object", d["P110021"])
        self.assertEqual(d["P109956"]["status"], "unresolved")
        self.assertEqual(d["P109405"]["object"]["museum_no"], "A5469")

    def test_met(self):
        self.assertEqual(rows("met")["P108696"]["object"]["museum_no"], "41.160.236")
        with self.assertRaises(ValueError):
            a.met_row("11.217.20", {"accessionNumber": "11.217.19"})

    def test_harvard(self):
        data = rows("harvard")
        ids = data["P405852"]["identifiers"]
        self.assertEqual([x["value"] for x in ids], ["01442", "0391", "01439", "0388"])
        self.assertEqual(data["P405861"]["identifiers"][1]["status"], "candidate")
        self.assertNotIn("P110336", data)
        self.assertEqual(data["P429758"]["identifiers"],
                         [{"scheme": "sm_catalogue", "value": "1357", "status": "candidate"}])
        self.assertIn("P429759", data["P429758"]["issues"][0]["detail"])

    def test_harvard_lot_scope(self):
        data = rows("harvard_lot")
        self.assertEqual(len(data), 606)
        named = [p for p, r in data.items() if r["details"]["source_names_this_item"]]
        self.assertEqual(named, ["P429759"])
        self.assertEqual(data["P429759"]["object"]["dimensions"], "11.70 × 7.66 × 3.10 cm")
        for p, row in data.items():
            if p not in named:
                self.assertEqual(row["details"]["scope"], "lot")
                self.assertNotIn("object", row)
                self.assertNotIn("publications", row)

    def test_saporetti(self):
        data = rows("saporetti")
        rel, = data["P429759"]["relations"]
        self.assertEqual(rel["target"], "P102684")
        self.assertEqual(rel["status"], "candidate")
        self.assertFalse(rel["identity_merge"])
        self.assertEqual(data["P406430"]["publications"][0]["key"], "cdli:167408")
        self.assertEqual(data["P406424"]["issues"][0]["kind"], "dimensions_difference")
        self.assertEqual(data["P116096"]["publications"][0]["type"], "discussion")
        self.assertNotIn("resources", data["P116096"])
        self.assertEqual(sum(r["kind"] == "photo" for row in data.values()
                             for r in row.get("resources", [])), 6)

    def test_hoffman(self):
        data = rows("hoffman")
        self.assertEqual(len(data), 139)
        self.assertEqual(data["P115730"]["object"]["dimensions"], "280 × 270 × 45 mm")
        self.assertEqual(data["P115730"]["details"]["date_table"]["item"], "1")
        self.assertEqual(len(data["P115780"]["details"]["month_table"]), 2)
        self.assertEqual(data["P115703"]["resources"][0]["part"], "seal impression")
        self.assertIn("/n278/", data["P115703"]["resources"][0]["url"])
        self.assertIn("/n409/", data["P115754"]["resources"][0]["url"])
        self.assertEqual(data["P115754"]["resources"][3]["face"], "reverse")
        self.assertEqual(data["P115755"]["issues"][0]["kind"], "inventory_difference")
        self.assertEqual({k for k, r in data.items() if r["status"] == "candidate"},
                         {"P115726", "P115754", "P115755", "P512826"})
        with self.assertRaises(ValueError):
            a.ebh_url(299)

    def test_edition_conflicts(self):
        data = rows("nisaba")
        self.assertEqual(data["P361861"]["details"]["article_link"], "PP361861")
        for p in ["P361847", "P361861", "P362379"]:
            self.assertEqual(data[p]["status"], "candidate")
        self.assertEqual(data["P362379"]["details"]["nisaba_33"], "585")
        disputed = data["P362379"]["details"]
        self.assertEqual(disputed["inventory_as_printed"], "PUL Ex 930")
        self.assertEqual(disputed["article_link"], "P362380")
        self.assertEqual(disputed["alternative_entry"]["article_link"], "P362379")
        self.assertEqual(disputed["alternative_entry"]["inventory_as_printed"], "PUL Ex 929")
        self.assertEqual(rows("newark")["P332024"]["issues"][0]["kind"], "provenience_unknown")
        kvm = rows("kalamazoo")["P361762"]["object"]
        self.assertEqual(kvm["dimensions"], ["tablet 4.3 × 5.0 cm", "envelope 5.0 × 5.56 cm"])

    def test_library_identifier(self):
        with self.assertRaises(ValueError):
            h.entry("19", {"recordInfo": {"recordIdentifier": {"@source": "MH:ALMA", "#text": "18"}}})

    def test_nisaba_volume_and_crossed_inventories(self):
        data = rows("nisaba")
        headings = {p: r["details"]["cdli_atf_check"] for p, r in data.items()
                    if "cdli_atf_check" in r["details"]}
        self.assertEqual(len(headings), 64)
        for p, check in headings.items():
            self.assertEqual(check["publication_in_header"],
                             "Nisaba 31, " + data[p]["details"]["nisaba_33"].zfill(4))
            self.assertEqual(len(check["sha256"]), 64)
            self.assertIn("atf_volume_difference", {e["kind"] for e in data[p]["issues"]})
        self.assertEqual(headings["P518000"]["inscription_id"], 2336989)
        record = {"inscription": {"id": 2336989, "atf": "&P518000 = Nisaba 31, 0825"}}
        with self.assertRaises(ValueError):
            a.nisaba_heading("P518000", record, "825", {}, [])
        c = data["P361847"]["details"]["competing_records"]
        self.assertEqual(c, data["P518000"]["details"]["competing_records"])
        self.assertEqual(c["cdli_rdf"]["id"], "P361857")
        self.assertEqual(c["cdli_rdf"]["museum_no"], "PUL Ex 0262")
        self.assertEqual(c["oracc_catalogue"][1]["museum_no"], "PUL Ex 0252")
        self.assertEqual(data["P518000"]["status"], "confirmed")

    def test_deterministic_write(self):
        with tempfile.TemporaryDirectory() as directory:
            files = [Path(directory) / s for s in ("a.gz", "b.gz")]
            for file in files:
                a.write(file, {"P100001": {"status": "asserted"}})
            self.assertEqual(files[0].read_bytes(), files[1].read_bytes())

    def test_princeton_sizes(self):
        data = rows("princeton")
        by_no = {x["object"]["museum_no"]: x for x in data.values() if "object" in x}
        self.assertEqual(len(data), 374)
        self.assertEqual(len(by_no), 373)
        self.assertIn("case 55 × 47 × 28 mm", by_no["Ex266"]["object"]["dimensions"])
        self.assertIn("127 mm", by_no["Ex188"]["object"]["dimensions"])
        self.assertEqual(by_no["Ex320"]["issues"][0]["kind"], "scan_clipping")
        self.assertIn("/n31/", by_no["Ex323"]["url"])

    def test_princeton_inventory_conflict(self):
        conflict = rows("princeton")["P362379"]
        self.assertEqual(conflict["status"], "candidate")
        self.assertNotIn("object", conflict)
        review = conflict["details"]["inventory_review"]
        self.assertEqual(review["ex929"]["oracc"]["id"], "P362378")
        self.assertEqual(review["ex930"]["article_link"], "P362380")
        self.assertEqual(review["ex930"]["oracc"]["bdtns"], "204474")
        self.assertEqual(sum(review["ex929"]["lines"].values()), 9)
        self.assertEqual(sum(review["ex930"]["lines"].values()), 19)
        self.assertEqual(sum(conflict["details"]["cdli_atf_check"]["lines"].values()), 19)
        neighbors = conflict["details"]["adjacent_cdli_records"]
        self.assertEqual([x["id"] for x in neighbors], ["P362378", "P362380"])
        self.assertEqual([x["museum_no"] for x in neighbors], ["PUL Ex 0929", "PUL Ex 0931"])
        self.assertEqual(neighbors[1]["article_inventory_for_designation"], "PUL Ex 930")

    def test_princeton_layout_and_seals(self):
        data = rows("princeton")
        by_no = {r["object"]["museum_no"]: r for r in data.values() if "object" in r}
        self.assertEqual(sum("historical_layout" in r["details"] for r in data.values()), 361)
        self.assertEqual(sum("historical_seal" in r["details"] for r in data.values()), 158)
        self.assertEqual(by_no["Ex474"]["details"]["historical_layout"]["reverse_lines"], 8)
        self.assertNotIn("reverse_lines", by_no["Ex370"]["details"]["historical_layout"])
        self.assertEqual(by_no["Ex547"]["details"]["historical_layout"],
                         {"obverse_lines_by_column": [7, 6], "reverse_lines": 0})
        self.assertEqual(by_no["Ex232"]["details"]["historical_layout"]["lower_edge_lines"], 1)
        self.assertIn("pp. 65–66", by_no["Ex828"]["publications"][0]["reference"])
        self.assertIn("Ibbi-Suen", by_no["Ex730"]["issues"][0]["detail"])
        self.assertIn("S002644", by_no["Ex232"]["relations"][0]["evidence"])
        self.assertEqual(by_no["Ex317"]["relations"][0]["status"], "candidate")
        edges = [edge for row in data.values() for edge in row.get("relations", [])]
        self.assertEqual(len(edges), 14)
        self.assertTrue(all(not edge["identity_merge"] for edge in edges))

    def test_princeton_excluded_case(self):
        case = rows("princeton")["P361893"]
        self.assertEqual(case["object"]["dimensions"], "case 45+ × 43 × 25 mm")
        self.assertEqual(case["details"]["unassigned_component"]["dimensions"], "tablet 35+ × 31 × 15 mm")
        link, = rows("nisaba")["P361893"]["relations"]
        self.assertEqual((link["kind"], link["target"]), ("excluded_association", "P518038"))
        self.assertFalse(link["identity_merge"])

    def test_sta_register_conflicts(self):
        data = rows("sta")
        self.assertEqual(len(data), 23)
        self.assertEqual([p for p, r in data.items() if r["status"] == "candidate"], ["P130354"])
        disputed = data["P130354"]
        self.assertNotIn("object", disputed)
        review = disputed["details"]["inventory_review"]
        self.assertEqual(review["ex183"]["cdli_assignment"], "P517929")
        self.assertEqual(review["ex182"]["status"], "candidate")
        self.assertEqual(rows("princeton")["P517929"]["object"]["museum_no"], "Ex183")
        for p in ["P130362", "P130371"]:
            self.assertEqual(data[p]["object"]["provenience"], "Drehem")
        self.assertNotIn("provenience", data["P130370"]["object"])
        self.assertEqual(data["P130374"]["issues"][0]["kind"], "dimensions_difference")
        self.assertIn("72", data["P130374"]["object"]["dimensions"])
        self.assertIn("78", rows("princeton")["P130374"]["object"]["dimensions"])

    def test_jaos(self):
        data = rows("jaos")
        early, late = data["P123183"], data["P123184"]
        self.assertEqual(early["publications"][0]["doi"], "10.2307/592306")
        self.assertEqual(early["object"]["dimensions"], "64 × 101 mm")
        self.assertEqual(rows("columbia")["P123183"]["object"]["dimensions"], "6.4 × 8 cm")
        self.assertNotIn("dimensions", late["object"])
        self.assertIn("/n3/", late["resources"][0]["url"])
        self.assertFalse(late["relations"][0]["identity_merge"])
        self.assertEqual(late["relations"][0]["target"], "P123183")

    def test_jaos_later_editions(self):
        data = rows("jaos")
        for p in ["P111790", "P111791", "P111792"]:
            self.assertEqual(data[p]["publications"][0]["doi"], "10.2307/592814")
            self.assertEqual(data[p]["object"]["dimensions"], "5.25 × 3.5 × 2 cm")
            self.assertEqual({r["kind"] for r in data[p]["resources"]}, {"transliteration", "translation"})
        nies = data["P111804"]
        self.assertEqual(nies["object"]["provenience"], "Drehem (caption)")
        photos = [r for r in nies["resources"] if r["kind"] == "photo"]
        self.assertEqual({r["face"] for r in photos}, {"obverse", "reverse"})
        self.assertTrue(all("/n3/" in r["url"] and "upper panel" in r["locator"] for r in photos))

    def test_arnold_copies_and_cases(self):
        data = rows("arnold")
        self.assertEqual(len(data), 20)
        self.assertEqual(data["P122962"]["object"]["dimensions"], "3.1 × 2.7 cm")
        self.assertEqual(data["P122981"]["details"]["case_tablet_dimensions"], "3.7 × 3.4 cm")
        self.assertNotIn("dimensions", data["P122981"]["object"])
        self.assertIn("scan_uncertain", {i["kind"] for i in data["P100198"]["issues"]})
        copies = data["P100208"]["resources"]
        self.assertEqual([(r["kind"], r["face"]) for r in copies],
                         [("hand_copy", "obverse"), ("transcription", "obverse"),
                          ("hand_copy", "reverse"), ("transcription", "reverse")])
        self.assertIn("/n74/", copies[-1]["url"])

    def test_lutz_register_and_edition_numbering(self):
        data = rows("lutz")
        self.assertEqual(len(data), 19)
        self.assertEqual(len({r["identifiers"][0]["value"] for r in data.values()}), len(data))
        self.assertEqual(data["P136050"]["object"]["museum_no"], "UCBC 646")
        self.assertIn("/n127/", data["P136050"]["resources"][0]["url"])
        self.assertEqual(data["P135962"]["issues"][0]["kind"], "historical_date_difference")
        self.assertEqual(data["P135941"]["details"]["cdli_mark"], "HMA 9-02677")
        self.assertIn("edition 30, tablet 37", data["P135941"]["resources"][1]["locator"])
        self.assertEqual([r["face"] for r in data["P136001"]["resources"]], ["obverse", "reverse"])
        resources = [r for row in data.values() for r in row["resources"]]
        self.assertEqual(sum(r.get("part") == "seal legend" for r in resources), 4)
        self.assertEqual(sum(r["kind"] == "translation" for r in resources), 8)

    def test_hussey_synopsis(self):
        data = rows("hss4")
        self.assertTrue(all(r["details"]["synopsis"]["pages"] for r in data.values()))
        self.assertIn("scan_gap", {i["kind"] for i in data["P110287"]["issues"]})
        grouped = data["P110428"]["details"]["register"]
        self.assertEqual([i["component"] for i in grouped], ["case", "inner tablet"])
        link, = data["P110402"]["relations"]
        self.assertEqual((link["kind"], link["target"]), ("same_seal_owner", "P110431"))
        self.assertIn("S003311", link["evidence"])
        self.assertFalse(link["identity_merge"])
        self.assertGreaterEqual(sum("historical_date" in r["details"]["synopsis"]
                                    for r in data.values()), 91)

    def test_nies_edition_and_seal_drawings(self):
        data = rows("nies")
        self.assertTrue(all(r["resources"][0]["kind"] == "annotated_edition" for r in data.values()))
        self.assertEqual(sum(r["kind"] == "drawing" for row in data.values()
                             for r in row["resources"]), 24)
        self.assertEqual(data["P136297"]["object"]["material"], "unbaked clay")
        self.assertFalse(data["P136219"]["details"]["provenience_basis"]["excavation_verified"])
        self.assertIn("52–54", data["P136191"]["resources"][0]["locator"])
        self.assertIn("188", data["P136192"]["publications"][0]["reference"])
        self.assertEqual(data["P136152"]["relations"][0]["status"], "candidate")
        self.assertIn("historical_date_difference", {i["kind"] for i in data["P136135"]["issues"]})

    def test_comparative_citations(self):
        for name, count, targets in [("nies_refs", 16, rows("nies")), ("hussey_refs", 17, rows("hss4"))]:
            data = rows(name)
            self.assertEqual(len(data), count)
            for row in data.values():
                self.assertEqual(row["publications"][0]["type"], "citation")
                for link in row["relations"]:
                    self.assertIn(link["target"], targets)
                    self.assertFalse(link["identity_merge"])
        payrolls = {p for p, r in rows("nies_refs").items() for link in r["relations"]
                    if link["kind"] == "textual_parallel" and link["target"] == "P136192"}
        self.assertEqual(payrolls, {"P108617", "P108620", "P123183", "P123184", "P135712"})

    def test_columbia_parts(self):
        data = rows("columbia")
        self.assertEqual(len(data), 256)
        numbers = [int(x) for r in data.values() for x in r["details"]["otr_reference"].split(" & ")]
        self.assertEqual(sorted(numbers), list(range(1, 259)))
        for p in ("P122981", "P123158"):
            self.assertEqual(len(data[p]["publications"]), 2)
            self.assertNotIn("dimensions", data[p]["object"])
        self.assertIn("13 pieces", data["P122981"]["details"]["components"][1]["preservation"])
        self.assertEqual(data["P123158"]["issues"][1]["kind"], "line_count_difference")
        self.assertEqual(len(data["P123193"]["resources"]), 2)
        self.assertIn("88–89", data["P123193"]["publications"][0]["reference"])
        self.assertIn("3.2 × 3.2 cm", data["P123193"]["details"]["historical_observation"])
        seal, = data["P123142"]["relations"]
        self.assertEqual((seal["kind"], seal["target"]), ("same_seal_owner", "P123155"))
        self.assertFalse(seal["identity_merge"])

    def test_harvard_register(self):
        data = rows("hss4")
        self.assertEqual(len(data), 158)
        self.assertEqual(data["P110316"]["status"], "candidate")
        self.assertEqual(data["P110336"]["details"]["register"][0]["museum_number"], "1467")
        self.assertEqual(data["P110274"]["object"]["acquisition"]["year"], "1899")
        self.assertNotIn("acquisition", data["P110414"]["object"])
        self.assertEqual(data["P110428"]["details"]["register"][1]["museum_number"], "1733A")

    def test_nies(self):
        data = rows("nies")
        self.assertEqual(len(data), 86)
        self.assertEqual(data["P136129"]["issues"][0]["kind"], "scan_uncertain")
        self.assertIn("case 4.7", data["P136131"]["object"]["dimensions"])
        self.assertEqual(data["P136297"]["object"]["provenience"], "Tello")
        self.assertIn("162A", data["P136297"]["publications"][0]["reference"])

    def test_haverford(self):
        data = rows("haverford")
        self.assertEqual(len(data), 390)
        self.assertNotIn("P109936", data)
        self.assertEqual({p for p, r in data.items() if r["status"] == "candidate"},
                         {"P110002", "P110058", "P110150"})
        self.assertEqual(data["P110027"]["issues"][0]["kind"], "dimensions_difference")
        self.assertNotIn("object", data["P110027"])
        self.assertIn("case 2 1/4 in", data["P109949"]["object"]["dimensions"])
        self.assertNotIn("object", data["P109950"])
        self.assertEqual(data["P109932"]["object"]["preservation"], "fragments, unmeasurable")
        self.assertEqual([x["number"] for x in data["P110170"]["details"]["register"]], ["299+357", "357+299"])

    def test_haverford_register(self):
        data = rows("haverford")
        registers = {p: row["details"]["register"] for p, row in data.items()}
        self.assertEqual(sum(any("historical_subject" in x for x in rr) for rr in registers.values()), 388)
        self.assertEqual(sum(any("historical_date" in x for x in rr) for rr in registers.values()), 325)
        self.assertEqual(registers["P110002"][0]["plates_as_printed"], [97])
        self.assertEqual(registers["P109907"][0]["plates_as_printed"], [23, 24])
        self.assertIn("month 17", registers["P109976"][0]["historical_date"])
        self.assertIn("year after", registers["P109891"][0]["date_correction"]["reading"])
        self.assertIn("Dungi(?)", registers["P110248"][0]["historical_date"])
        self.assertIn("Bur-Sin 9", registers["P110248"][0]["date_correction"]["reading"])
        self.assertIn("two longitudinal", data["P109956"]["object"]["preservation"])
        self.assertIn("third copy", data["P110019"]["details"]["plate_review"]["location"])
        self.assertEqual(data["P110019"]["issues"][0]["kind"], "edition_content_difference")
        self.assertIn("pl. 143", data["P110250"]["details"]["plate_review"]["location"])
        comparisons = [c for r in data.values() for c in r.get("relations", [])]
        self.assertEqual(len(comparisons), 21)
        self.assertTrue(all(c["kind"] == "compared_with" and not c["identity_merge"] for c in comparisons))
        self.assertEqual(data["P110267"]["relations"][0]["target"], "P109907")
        self.assertEqual(sum(i["kind"] == "historical_date_difference" for r in data.values()
                             for i in r.get("issues", [])), 17)

    def test_congress(self):
        data = rows("congress")
        self.assertEqual(data["P272541"]["identifiers"][0]["value"], "2020741383")
        self.assertNotIn("provenience", data["P272556"]["object"])
        self.assertEqual([x["sequence_images"] for x in data["P272556"]["resources"]], [6, 2, 2])

    def test_notizia(self):
        data = rows("notizia")
        self.assertEqual(len(data), 164)
        self.assertEqual([k for k, v in data.items() if v["status"] != "confirmed"], ["P381655"])
        self.assertEqual(data["P381655"]["status"], "asserted")
        self.assertEqual(data["P381655"]["details"]["cdli_bm_registration"], "W_1899-0415-234-a")
        self.assertEqual(data["P381655"]["issues"][0]["kind"], "inventory_suffix_difference")
        self.assertEqual(data["P405816"]["object"]["museum_no"], "HSM 1345")
        self.assertEqual(data["P405816"]["issues"][0]["kind"], "duplicate_text_number")
        self.assertNotIn("P110360", data)

    def test_notizia_suffix_needs_registration(self):
        cdli = dict(museum_no="BM 085427", collections=[dict(collection_id=868)],
                    publications=[dict(publication_id=110576, exact_reference="20")])

        def result(*links):
            cdli["external_resources"] = [dict(external_resource_key=s, external_resource_id=92)
                                          for s in links]
            return a.notizia([("P381655", cdli)], None)["P381655"]["status"]

        self.assertEqual(result(), "candidate")
        self.assertEqual(result("W_1899-0415-234"), "candidate")
        self.assertEqual(result("W_1899-0415-234-a"), "asserted")
        self.assertEqual(result("W_1899-0415-234-a", "W_1899-0415-234"), "candidate")

    def test_kelsey(self):
        data = rows("kelsey")
        self.assertEqual(len(data), 13)
        self.assertEqual(data["P234813"]["issues"][1]["kind"], "missing_object")
        self.assertNotIn("dimensions", data["P235256"]["object"])
        self.assertEqual(data["P234846"]["issues"][0]["kind"], "date_difference")
