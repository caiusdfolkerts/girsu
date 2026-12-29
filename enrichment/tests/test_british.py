"""Printed batch boundaries, disciplinary distinctions and corpus regression checks."""
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
import json
from pathlib import Path
import unittest

from enrichment.acquire import bm, bm_catalogues, british, british_review, inventory_review
from enrichment.reconcile import Cautions


EVIDENCE = Path(__file__).resolve().parents[1] / "evidence"


def rows(name):
    with gzip.open(EVIDENCE / (name + ".jsonl.gz")) as stream:
        return [json.loads(line) for line in stream]


class AcquisitionTest(unittest.TestCase):
    def test_suffixed_inventory_is_only_a_lead_without_a_registration(self):
        alt = dict(id="WCT66141", museum_no="13073,a", status="candidate",
                   url="http://collection.britishmuseum.org/id/object/WCT66141")
        key = "W_-13073-a"
        case = dict(museum_no="13073", accession_no="1896,0328.164", case_evidence="case unopened")
        data = dict(cdli_link=key, cdli_type="tablet & envelope", prior_bm_inventory="13073",
                    prior_bm_registration=case["accession_no"], printed_record=case, unregistered_alternative=alt)
        graph = ({"13073a": {alt["id"]}}, {}, {alt["id"]: dict(bigno=[alt["museum_no"]])})
        row = dict(source="british_review", status="confirmed", source_id="P102111", details=data)
        for change in (dict(cdli_link="W_-13074-a"), dict(cdli_type="tablet"), dict(printed_record={}),
                       dict(prior_bm_registration="1896,0328.165")):
            trial = dict(row, details={**data, **change})
            british_review.possible_component(trial, graph)
            self.assertNotIn("identifiers", trial)
        british_review.possible_component(row, graph)
        item, = row["identifiers"]
        self.assertIsNone(british_review.object_id(row))
        self.assertNotIn("object", row)
        self.assertNotIn("relations", row)
        rules = Cautions()
        rules.register(row)
        self.assertEqual(rules.identifier(row, item), ("bm_rdf", "candidate", "component"))
        pointer = dict(source="cdli", source_id="P102111", status="asserted")
        self.assertEqual(rules.identifier(pointer, dict(scheme="bm", value=key))[1:], ("candidate", "component"))
        main = dict(scheme="bm", value="W_1896-0328-164")
        self.assertEqual(rules.identifier(pointer, main)[1:], ("asserted", "record"))

    def test_batch_boundaries(self):
        batches = british.batch_index()
        self.assertEqual(len([v for values in batches.values() for v in values]), 56)
        first = british.find_batch(batches, "15230", "1896,0408.425")
        second = british.find_batch(batches, "15231", "1896,0408.426")
        self.assertEqual(first["reference"], "CBT II, foreword, p. x")
        self.assertEqual(second["reference"], "CBT II, foreword, p. ix")
        self.assertIsNone(british.find_batch(batches, "15230", "1896,0408.426"))
        self.assertIsNone(british.find_batch(batches, "15231", "1896,0408.425"))
        self.assertIsNone(british.find_batch(batches, "15780", "1896,0612.1"))
        self.assertIsNotNone(british.find_batch(batches, "15780a", "1896,0612.1"))
        self.assertIsNone(british.find_batch(batches, "14302", "1896,0402.403"))
        self.assertIsNone(british.find_batch(batches, "19352b", "1895,1012.330.b"))
        self.assertIsNotNone(british.find_batch(batches, "19352a", "1895,1012.330.a"))

    def test_heading_and_line_count(self):
        text = "13000. Complete; 7 + 611.; [96-3-28, 91]\n  A. Case of 13000. [96-3-28, 91a]"
        entry, = british.first_entries(81, text)
        self.assertEqual(entry.registration, "1896,0328.91")
        self.assertEqual(british.line_counts(entry), [7, 6])
        self.assertNotIn("case_state", british.physical_facts(entry))
        uncertain = british.Entry(1, 81, "13000", "", "Complete; 7 + 6(?) 11.;")
        self.assertIsNone(british.line_counts(uncertain))

    def test_bad_heading_does_not_bleed_into_previous_entry(self):
        text = "95-10-17\n996 20956 Ur III\n  lOOOa 20960a Ur III; case unopened; seal: X"
        entry, = british.second_entries(202, text)
        self.assertEqual(entry.registration, "1895,1017.996")
        self.assertEqual(british.physical_facts(entry), {})
        self.assertEqual(list(british.second_entries(202, text.split("\n", 1)[1])), [])

    def test_full_suffix_required(self):
        self.assertEqual(british_review.mark("BM 019312.A"), "19312a")
        self.assertEqual(british_review.mark("BM.19312.A"), "19312a")
        self.assertNotEqual(british_review.mark("BM 019312"), "19312a")
        self.assertIsNone(british_review.mark("BM 019312 ?"))
        self.assertIsNone(british_review.mark("BM 019312+A"))
        self.assertIsNone(british_review.mark("BM 019312bis"))
        self.assertIsNone(british_review.mark("BM E19312"))


class FigullaTest(unittest.TestCase):
    def setUp(self):
        ids = {"P129937", "P413868", "P412680", "P412681", "P116683", "P315853"}
        self.data = defaultdict(list)
        for name in ("bm", "bdtns_remarks"):
            for r in rows(name):
                if r["source_id"] in ids:
                    self.data[r["source_id"], name].append(r)
        self.book = {"13002": {(1, 82, None, True)}, "13003": {(1, 82, None, True)}}
        for pid in ("P129937", "P413868", "P412680", "P412681"):
            row, = self.data[pid, "bm"]
            row["publications"] = [dict(key="bm:bibliography:8328", designation="Figulla H H 1961")]
            row["details"].pop("cbt1_unopened_case_with_tablet", None)
            number, reg, _ = bm_catalogues.museum_pair(row)
            found = bm_catalogues.locate(self.book, bm.inventory(number), reg, row)
            bm_catalogues.add_edition(row, found)

    def test_corrected_heading_does_not_assert_bare_inventory(self):
        sheep, = self.data["P129937", "bm"]
        barley, = self.data["P413868", "bm"]
        self.assertEqual(sheep["publications"][0]["status"], "candidate")
        self.assertNotIn("pdf_page", sheep["publications"][0])
        self.assertNotIn("cbt1_unopened_case_with_tablet", sheep["details"])
        self.assertEqual(barley["publications"][0]["reference"], "p. 70, BM 13002")
        self.assertTrue(barley["details"]["cbt1_unopened_case_with_tablet"])
        entry = british.Entry(1, 82, "13002", "1896,0328.93", "Case unopened; 5 + 3 ll.; sealed")
        batch = british.find_batch(british.batch_index(), "13002a", "1896,0328.93.a")
        row = british.record("P413868", barley, entry, batch)
        self.assertEqual(row["details"]["printed_registration"], "96-3-28, 93")
        self.assertEqual(row["details"]["printed_facts"]["line_counts_as_printed"], [5, 3])
        self.assertEqual(row["details"]["dating_status"], "candidate")
        self.assertNotIn("publications", row)
        self.assertNotIn("museum_no", row["object"])
        self.assertNotIn("accession_no", row["object"])
        self.assertFalse(british_review.printed_match(row, "13002", "1896,0328.93"))

    def test_no_suffix_inference_or_changed_anchors(self):
        other = deepcopy(self.data["P413868", "bm"][0])
        other["identifiers"] = []
        locate = bm_catalogues.locate
        self.assertIsNone(locate(self.book, "13002a", "1896,0328.93.a", other))
        self.assertIsNone(locate(self.book, "13002a", "1896,0328.93", self.data["P413868", "bm"][0]))
        self.assertIsNone(locate(self.book, "13003a", "1896,0328.94.a"))
        self.assertIsNotNone(locate(self.book, "13003", "1896,0328.94"))
        self.data["P413868", "bdtns_remarks"] = []
        self.data["P412680", "bdtns_remarks"][0]["issues"] = []
        review, = inventory_review.figulla(self.data)
        self.assertEqual(review["source_id"], "P412681")

    def test_repeated_figulla_citations_and_omissions_only(self):
        checks = Cautions()
        reviews = list(inventory_review.figulla(self.data))
        self.assertEqual([r["source_id"] for r in reviews], ["P129937", "P412680", "P412681"])
        for r in reviews:
            checks.register(r)
        for pid in ("P129937", "P412680", "P412681", "P413868", "P116683", "P315853"):
            row, = self.data[pid, "bm"]
            expected = "candidate" if pid in {"P129937", "P412680", "P412681"} else "confirmed"
            for key in ("bdtns:B000365", "bm:bibliography:8328", "ebl:figulla1961catalogue"):
                self.assertEqual(checks.locator(row, dict(key=key), "confirmed"), expected)
            for key in ("bdtns:B000975", "bm:bibliography:1067", "bdtns:B000991"):
                self.assertEqual(checks.locator(row, dict(key=key), "confirmed"), "confirmed")
            self.assertEqual(checks.association(row), "confirmed")


class CorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.printed = rows("british")
        cls.review = rows("british_review")
        cls.printed_by_p = {r["source_id"]: r for r in cls.printed}
        cls.review_by_p = {r["source_id"]: r for r in cls.review}

    def test_coverage_and_order(self):
        self.assertEqual(len(self.printed), 8103)
        self.assertEqual(len(self.printed_by_p), 8095)
        self.assertEqual(len(self.review), 960)
        self.assertEqual(len(self.review_by_p), 960)
        for group in (self.printed, self.review):
            ids = [row["source_id"] for row in group]
            self.assertEqual(ids, sorted(ids))
        self.assertEqual(len({r["source_id"] for r in self.printed
                             if r["status"] == "confirmed" and r["details"].get("supplier_missing_in_2014")}),
                         1012)
        self.assertEqual(sum("publications" in r for r in self.printed), 40)
        self.assertEqual(sum("dimensions" in r["object"] for r in self.printed), 29)

    def test_printed_references(self):
        for pid, bare in (("P317653", "17240"), ("P317654", "17248")):
            readings = {(r["object"]["museum_no"], r["status"], r["details"]["pdf_page"])
                        for r in self.printed if r["source_id"] == pid}
            self.assertEqual(readings, {(bare, "candidate", 81), (bare+"a", "confirmed", 81)})
            self.assertEqual(self.review_by_p[pid]["status"], "candidate")
        self.assertEqual(self.printed_by_p["P102256"]["object"]["dimensions"],
                         {"height": "2 7/8 in", "width": "1 13/16 in"})
        self.assertEqual(self.printed_by_p["P102256"]["details"]["pdf_page"], 149)
        self.assertEqual(self.printed_by_p["P315509"]["object"]["museum_no"], "12428A")
        self.assertEqual(self.printed_by_p["P463991"]["object"]["museum_no"], "12428B")
        self.assertEqual(self.printed_by_p["P320227"]["issues"][0]["printed"], "1897,0512.28")
        self.assertEqual(self.printed_by_p["P320227"]["issues"][0]["bm"], "1897,0512.64")
        self.assertEqual(self.printed_by_p["P108472"]["issues"][0]["printed"], "1896,0630.1")
        self.assertEqual(self.printed_by_p["P108472"]["status"], "candidate")
        self.assertEqual(self.printed_by_p["P127941"]["issues"][0]["kind"], "cbt_purchase_range_conflict")
        self.assertNotIn("acquisition", self.printed_by_p["P127941"]["object"])
        for p in ("P412680", "P412681", "P413868"):
            self.assertNotIn("publications", self.printed_by_p[p])
        self.assertEqual(self.printed_by_p["P320293"]["details"]["numbering_history"]["other_inventory"],
                         "E23157")
        self.assertEqual(sum(bool(r["details"].get("sale_context")) for r in self.printed), 20)

    def test_earlier_and_alternative_assignments(self):
        before = self.review_by_p["P100306"]["details"]
        self.assertEqual(before["linked_inventory"], "14861,a")
        self.assertEqual(before["prior_bm_inventory"], "14861")
        self.assertEqual(before["linked_object_case_evidence"], "case of numbered tablet")
        self.assertEqual(self.review_by_p["P207450"]["details"]["linked_inventory"], "E29815")
        self.assertEqual(self.review_by_p["P207832"]["issues"][0]["other_source_ids"], ["P207833"])
        self.assertEqual(self.review_by_p["P381509"]["details"]["shared_objects"],
                         ["WCT184567", "WCT184738"])
        self.assertEqual(self.review_by_p["P377959"]["details"]["alternative_inventory"]["museum_no"],
                         "86279")
        self.assertEqual(self.review_by_p["P321102"]["status"], "candidate")
        self.assertEqual(self.review_by_p["P202315"]["details"]["scope"], "component")
        self.assertEqual(self.review_by_p["P202315"]["object"]["museum_no"], "20986")
        self.assertEqual(self.review_by_p["P202315"]["details"]["cdli_inventory"], "BM 020986a")
        # BDTNS 055501 and eBL now supply the lettered inventory *and* registration.
        review = self.review_by_p["P202865"]
        self.assertEqual(review["status"], "confirmed")
        self.assertEqual(review["object"]["museum_no"], "27802,a")
        self.assertEqual({w["source"] for w in review["details"]["catalogues"]
                          if w.get("accession_no", "").lower() == "1898,0711.67.a"},
                         {"bdtns", "ebl"})
        self.assertNotIn("object", self.review_by_p["P374144"])
        self.assertNotIn("object", self.review_by_p["P463985"])

    def test_review_enriches_only_checked_pairs(self):
        marked = [row for row in self.review if "object" in row and row["status"] == "confirmed"]
        self.assertEqual(len(marked), 415)
        self.assertEqual(sum(r["details"].get("scope") == "component" for r in marked), 407)
        self.assertTrue(all(r["status"] == "confirmed" and r["details"]["edition"] == "2014"
                            for r in marked))
        for field, count in (("dimensions", 41), ("preservation", 365), ("acquisition", 288)):
            self.assertEqual(sum(field in r["object"] for r in marked), count)
        case = self.review_by_p["P202865"]
        self.assertEqual(case["object"]["accession_no"], "1898,0711.67.a")
        self.assertEqual(case["object"]["preservation"], {"fired_dd_mm_yyyy": "30/11/1959"})
        self.assertEqual(case["publications"][0]["key"], "bm:bibliography:8330")
        self.assertNotIn("reference", case["publications"][0])
        self.assertNotIn("publications", self.review_by_p["P321102"])

    def test_registration_belongs_to_the_checked_subject(self):
        reviews = [r for r in self.review if r["status"] == "confirmed"
                   and any(i["scheme"] == "bm" for i in r.get("identifiers", ()))]
        self.assertEqual(len(reviews), 413)
        self.assertEqual(sum(r["details"].get("scope") == "component" for r in reviews), 405)
        for r in reviews:
            d = r["details"]
            item, = (i for i in r["identifiers"] if i["scheme"] == "bm")
            self.assertEqual(item["source_object"], british_review.object_id(r))
            self.assertEqual(item["source_object"], d["linked_object"])
            self.assertEqual(item["value"], bm.locator(r["object"]["accession_no"]))
            self.assertEqual(item["value"], d["cdli_link"])
            self.assertEqual(item["resolver_status"], "unverified")
            self.assertNotIn("url", item)
        self.assertNotIn("identifiers", self.review_by_p["P203410"])
        r = self.review_by_p["P317673"]
        item, = (i for i in r["identifiers"] if i["scheme"] == "bm")
        previous = dict(source="bm", source_id="P317673", status="candidate",
                        issues=[dict(kind="bm_link_inventory_conflict", value=item["value"])])
        c = Cautions()
        c.register(previous)
        self.assertEqual(c.identifier(r, item), ("bm", "confirmed", "component"))
        self.assertEqual(c.identifier(previous, item)[1], "candidate")
        self.assertEqual(c.identifier(dict(r, source="cdli"), item)[1], "candidate")
        self.assertEqual(c.identifier(r, dict(item, source_object="other"))[1], "candidate")
        c.disputed.add(("P317673", "bm", item["value"]))
        self.assertEqual(c.identifier(r, item)[1], "candidate")

    def test_competing_registration_is_an_alternative_only(self):
        r = self.review_by_p["P375009"]
        self.assertEqual((r["status"], r["details"]["scope"]), ("candidate", "alternative"))
        self.assertEqual(r["details"]["prior_bm_object"], "WCT118336")
        self.assertEqual(r["details"]["competing_bdtns"], "066562")
        self.assertEqual(british_review.object_id(r), "WCT116039")
        self.assertEqual((r["object"]["museum_no"], r["object"]["accession_no"]),
                         ("93745", "1901,0415.222"))
        self.assertEqual(r["object"]["dimensions"], {"length":["1.25in"], "width":["1.25in"]})
        self.assertEqual(r["details"]["physical_description_facts"]["line_count_groups"], [[6, 7]])
        self.assertNotIn("publications", r)

    def test_qualified_registrations_need_both_witnesses_and_the_printed_mark(self):
        examples = {"P202287": ("WCT59820", "component"), "P319306": ("WCT58872", None)}
        printed = {r["source_id"]: r for r in rows("british") if r["source_id"] in examples}
        qualify = british_review.qualified_registration
        for p, (key, scope) in examples.items():
            r = self.review_by_p[p]
            self.assertEqual((r["status"], british_review.object_id(r)), ("confirmed", key))
            self.assertEqual(r["details"].get("scope"), scope)
            accession = r["details"]["cdli_accession"]
            n = bm.inventory(r["object"]["museum_no"])
            reg = r["object"]["accession_no"]
            pair = ["ebl", "bdtns"]
            note = qualify(printed[p], accession, n, reg, pair)
            self.assertTrue(note)
            self.assertEqual(note, r["details"]["accession_qualification"])
            for other in ([], ["ebl"], ["bdtns"], ["bdtns", "bdtns"]):
                self.assertIsNone(qualify(printed[p], accession, n, reg, other))
            self.assertIsNone(qualify(printed[p], accession, n[:-1], reg, pair))
            self.assertIsNone(qualify(printed[p], accession.replace("1895", "1894"), n, reg, pair))
            self.assertIsNone(qualify(printed[p], accession, n, reg[:-2], pair))
        for p in ("P207832", "P375067"):
            self.assertEqual(self.review_by_p[p]["status"], "candidate")

    def test_no_promotions_without_full_identifier(self):
        self.assertEqual(Counter(r["status"] for r in self.review),
                         {"confirmed": 915, "candidate": 41, "unresolved": 4})
        self.assertEqual(self.review_by_p["P207074"]["status"], "candidate")
        self.assertEqual(self.review_by_p["P207074"]["details"]["prior_bm_object"], "WCO24545")
        for row in self.review:
            if "object" not in row:
                continue
            obj = row["object"]
            details = row["details"]
            self.assertNotIn("?", details["cdli_inventory"])
            number = bm.inventory(obj["museum_no"])
            reg = obj["accession_no"]
            matches = [w for w in details["catalogues"] if british_review.corroborates(w, number, reg)]
            exact = british_review.external_match(details["catalogues"], number)
            printed = details.get("printed_record", {})
            printed_match = (bm.inventory(printed.get("museum_no", "")) == number
                             and printed.get("accession_no") == reg)
            if "?" in details.get("cdli_accession", ""):
                self.assertEqual(row["source_id"], "P202287")
                self.assertTrue(printed_match)
                self.assertEqual({m["source"] for m in matches}, {"ebl", "bdtns"})
            self.assertTrue(matches or exact or printed_match)
            if row["status"] == "confirmed" and not matches:
                self.assertTrue(details.get("printed_record", {}).get("accession_no") == reg
                                or bm.bm_catalogues.accession(details.get("cdli_accession", "")) == reg)
            if details.get("cdli_type") == "tablet & envelope":
                self.assertEqual(details.get("scope"), "component")
            self.assertEqual(row["identifiers"][0]["scheme"], "bm_rdf")


if __name__ == "__main__":
    unittest.main()
