"""Offline tests of the French concordances, scopes and competing references."""
import json
import unittest
from collections import Counter

from enrichment.acquire import (
    louvre, paris_excavations, paris_janneau, paris_louvre, paris_notizia, paris_publications,
    paris_tello, paris_years,
)
from enrichment.common import ROOT, read, status_of
from enrichment.reconcile import Cautions, scope_of


def rows(part):
    entries = list(read(ROOT / "evidence" / f"paris_{part}.jsonl.gz"))
    keys = [r["source_id"] for r in entries]
    if keys != sorted(set(keys)):
        raise ValueError(f"{part} evidence must be unique and sorted")
    return {r["source_id"]: r for r in entries}


class InventoryLabels(unittest.TestCase):
    def test_labels_and_scope(self):
        labels = rows("labels")
        self.assertEqual(len(labels), 28)
        self.assertEqual(Counter(r["status"] for r in labels.values()),
                         dict(confirmed=9, asserted=13, candidate=6))
        self.assertEqual(labels["P115890"]["object"]["museum_no"], "MP 12875")
        self.assertEqual(labels["P115898"]["object"]["museum_no"], "M.d.S. C 21")
        self.assertEqual(labels["P115979"]["object"]["museum_no"], "S-G 12")
        self.assertEqual(labels["P200994"]["object"]["museum_no"], "Aynard 4")
        self.assertNotIn("object", labels["P127824"])
        self.assertEqual(labels["P127824"]["status"], "candidate")
        self.assertEqual(labels["P109077"]["details"]["component_roles"],
                         {"AO 27549 A": "envelope", "AO 27549 B": "tablet"})
        self.assertEqual(labels["P108810"]["details"]["museum_numbers"], ["AO 447", "AO 448"])
        self.assertEqual(labels["P108810"]["status"], "confirmed")
        self.assertEqual(labels["P109077"]["status"], "confirmed")
        self.assertIn("P222399", labels["P109016"]["issues"][0]["detail"])
        for pid in ("P109016", "P226944", "P227480", "P315454", "P315455"):
            self.assertEqual(labels[pid]["status"], "candidate")
            self.assertNotIn("resources", labels[pid])
        self.assertEqual(labels["P226944"]["publications"][0]["reference"], "p. 227, n. 387, AO 3298 a")
        self.assertEqual(labels["P315454"]["details"]["museum_field_numbers"], ["TG 3013", "TG 3012"])

    def test_accessions_and_comparisons(self):
        labels = rows("labels")
        self.assertEqual(labels["P109083"]["details"]["bdtns_accession_no"], "AOTc 369")
        self.assertEqual(labels["P109083"]["status"], "asserted")
        self.assertEqual(labels["P108829"]["details"]["ra_reference"], "RA 62, p. 14 no. 22*")
        self.assertEqual(labels["P109083"]["details"]["ra_reference"], "RA 62, p. 14 no. 22")
        self.assertEqual(labels["P128445"]["details"]["bdtns_accession_no"], "AOTc 332")
        self.assertNotIn("publications", labels["P128445"])
        for pid in ("P116101", "P133405", "P110941", "P132870", "P110995"):
            self.assertEqual(labels[pid]["details"]["compared_record"], "P480065")
            self.assertEqual(labels[pid]["publications"][0]["type"], "comparison")
            self.assertNotIn("resources", labels[pid])


class LouvreConcordance(unittest.TestCase):
    def test_exact_coverage(self):
        supplemental = rows("louvre")
        previous = {r["source_id"] for r in read(ROOT / "evidence" / "louvre.jsonl.gz")}
        self.assertTrue(previous.isdisjoint(supplemental))
        self.assertEqual(set(supplemental), set(paris_louvre.REVIEWED))
        self.assertEqual(len(previous | set(supplemental)), 759)
        self.assertNotIn("P128442", previous | set(supplemental))
        self.assertEqual(supplemental["P200636"]["status"], "candidate")
        self.assertIn("Suse", supplemental["P200636"]["object"]["provenience"])
        images = [i for r in supplemental.values() for i in r.get("resources", [])]
        self.assertEqual(len(images), 14)
        self.assertTrue(all(i["credit"] and i["rights"] == louvre.RIGHTS for i in images))

    def test_anonymous_collection_and_partial_museum_match(self):
        ark = rows("louvre")["P115965"]
        self.assertEqual(ark["details"]["cdli_collection_id"], 1246)
        self.assertEqual(ark["status"], "candidate")
        self.assertEqual(scope_of(ark), "component")
        self.assertEqual(ark["object"]["provenience"], "Drehem")
        self.assertEqual(ark["object"]["museum_no"], "AO 32486")
        self.assertTrue({"component_scope", "publication_locator_difference", "findspot_review"}.issubset(
            {i["kind"] for i in ark["issues"]}))
        self.assertTrue(all(status_of(ark, i) == "candidate" for i in ark["resources"]))
        data = rows("babylone")
        self.assertTrue(data["P115963"]["url"].endswith("#page=207"))
        self.assertIn("169", data["P115963"]["publications"][0]["reference"])
        self.assertEqual(data["P115963"]["object"]["museum_no"], "AO 32471")
        self.assertEqual(data["P115963"]["details"]["bdtns_remarks"]["auction_place_label"], "Drehem")
        self.assertEqual(data["P115965"]["object"]["museum_no_status"], "candidate")
        self.assertEqual(data["P115965"]["details"]["oracc_lot"], "19a")
        self.assertEqual(data["P115965"]["issues"][0]["kind"], "disputed_tablet_envelope_pair")
        self.assertNotIn("dimensions", data["P115965"]["object"])
        self.assertEqual(data["P472718"]["status"], "candidate")
        self.assertEqual(data["P472718"]["issues"][0]["kind"], "source_inventory_conflict")
        self.assertEqual(data["P472721"]["details"]["oracc_lot"], "20")
        for pid in ("P472718", "P472721"):
            self.assertNotIn("object", data[pid])
            self.assertEqual(scope_of(data[pid]), "group")
        self.assertTrue(all("resources" not in r for r in data.values()))

    def test_artcurial_lot_and_unknown_buyer(self):
        auction = rows("publications")["P472718"]
        self.assertEqual(auction["publications"][0]["key"], "artcurial:2365/18-a")
        self.assertEqual(auction["status"], "asserted")
        self.assertEqual(auction["object"]["dimensions"], "4.8 × 3.7 cm")
        self.assertNotIn("museum_no", auction["object"])
        self.assertNotIn("resources", auction)

    def test_outside_plate_concordances(self):
        data = rows("review")
        for pid, target, label in (("P109176", "P491804", "AO 00433"), ("P109177", "P491805", "AO 00440")):
            row = data[pid]
            relation, = row["relations"]
            self.assertEqual(relation["target"], target)
            self.assertEqual(relation["status"], "candidate")
            self.assertFalse(relation["identity_merge"])
            self.assertEqual(row["details"]["bdtns_museum_no"], label)
            self.assertFalse({"object", "resources"}.intersection(row))

    def test_related_louvre_objects_remain_separate(self):
        data = rows("louvre_relations")
        for pid, ark, kind in [("P226933", "cl010144428", "related_fragment"),
                               ("P498052", "cl010210609", "has_reconstruction")]:
            row = data[pid]
            relation, = row["relations"]
            self.assertEqual((relation["target"], relation["kind"]), (ark, kind))
            self.assertEqual(relation["target_scheme"], "louvre")
            self.assertFalse(relation["identity_merge"])
            self.assertFalse({"object", "identifiers", "resources"}.intersection(row))
            self.assertEqual(scope_of(row), "related_work")
        self.assertEqual(data["P226933"]["issues"][0]["kind"], "related_entry_difference")
        self.assertEqual(data["P498052"]["details"]["related_dimensions"]["diameter"], "36 cm")

    def test_tentative_accession_is_not_a_museum_assignment(self):
        x = rows("review")["P254402"]
        self.assertEqual(x["status"], "unresolved")
        self.assertEqual(x["issues"][0]["value"], "AOTb 305 ?")
        self.assertFalse({"object", "identifiers", "publications", "resources"}.intersection(x))
        target = x["details"]["comparison"]
        self.assertEqual(target["museum_no"], "AO 31469")
        self.assertEqual((target["period"], target["language"]), ("Akkad", "Akkadian"))
        self.assertTrue(target["edition_url"].endswith("#page=310"))

    def test_named_comparisons_are_not_identity_links(self):
        data = rows("babylone")
        for pid in ("P108531", "P135734", "P453060"):
            self.assertEqual(data[pid]["publications"][0]["type"], "comparison")
            self.assertTrue(data[pid]["url"].endswith("#page=70"))
            self.assertNotIn("relations", data[pid])
        self.assertIn("Lu2-ka-ni", data["P453060"]["details"]["names_as_queried"])
        self.assertNotIn("Lu2-ka-ni", data["P453060"]["details"]["string_occurrences"])
        self.assertEqual(data["P453060"]["issues"][0]["kind"], "name_search_difference")

    def test_rtc_326_requires_independent_anchors(self):
        item = dict(id=128479, designation="RTC 326", museum_no="AO 03163",
                    collections=[dict(collection_id=647)], publications=[dict(publication_id=1648732,
                                                                              exact_reference="326")])
        epsd = dict(source_id="P128479", object=dict(museum_no="AO 03463"),
                    details=dict(designation="RTC 326 = AO 03463"), url="https://example.org/P128479")
        data = dict(arkId="cl010159102", url=louvre.BASE + "cl010159102", collection=louvre.DEPARTMENT,
                    objectNumber=[dict(type="Numéro principal", value="AO 3463"),
                                  dict(type="Numéro catalogue", value="RTC 326"),
                                  dict(type="N° de fouille", value="T 639")],
                    bibliography=[dict(bibliographyDetail="RTC 326"), dict(bibliographyDetail="RA 5 p. 91")],
                    placeOfDiscovery="Girsu = Tello")
        row = paris_louvre.checked(item, json.dumps(data).encode(), epsd)
        self.assertEqual(row["object"]["museum_no"], "AO 3463")
        self.assertEqual(item["museum_no"], "AO 03163")
        self.assertEqual(row["issues"][0]["value"], item["museum_no"])
        self.assertEqual(row["issues"], rows("louvre")["P128479"]["issues"])
        for mismatch in [dict(arkId="cl010159069"), dict(placeOfDiscovery="Suse"),
                         dict(bibliography=data["bibliography"][:1]), dict(objectNumber=data["objectNumber"][:2])]:
            with self.assertRaises(ValueError):
                paris_louvre.checked(item, json.dumps({**data, **mismatch}).encode(), epsd)
        with self.assertRaises(ValueError):
            paris_louvre.checked(item, json.dumps(data).encode(), dict(epsd, source_id="P128476"))

    def test_qualified_inventories(self):
        cautions = Cautions()
        for entry in [*rows("review").values(), *rows("louvre").values()]:
            cautions.register(entry)
        for pid, disputed, supported in [
            ("P128479", "AO 03163", "AO 03463"), ("P116011", "CB 17", "CB 16"),
            ("P116013", "CB 09", "CB 17"),
        ]:
            row = dict(source_id=pid, source="cdli", status="asserted")
            self.assertEqual(cautions.inventory(row, "museum_no", disputed), "candidate")
            self.assertEqual(cautions.inventory(row, "museum_no", supported), "asserted")


class ExcavationReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = rows("excavations")
        cls.seals = {pid: r["details"] for pid, r in cls.data.items()
                     if "cdli_parrot_reference" in r["details"]}

    def test_material_qualifiers_and_field_labels(self):
        self.assertEqual(len(self.data), 85)
        self.assertEqual(len(self.seals), 80)
        self.assertEqual(Counter(d["field_check"] for d in self.seals.values()),
                         {"matching": 74, "different": 2, "cdli_only": 4})
        self.assertEqual(sum(d["material_check"] == "different" for d in self.seals.values()), 33)
        self.assertEqual(self.seals["P511435"]["louvre_material"], "serpentine (?) / diorite (?)")
        self.assertEqual(self.seals["P511435"]["material_check"], "qualified")
        self.assertEqual(self.seals["P511424"]["louvre_catalogue_no"], "CCO T 301")
        self.assertNotIn("louvre_excavation_no", self.seals["P511424"])
        self.assertTrue(any(i.get("key") == "cdli:99" and i["value"] == "T.301"
                            for i in self.data["P511424"]["issues"]))
        self.assertFalse(set(self.data).intersection(paris_excavations.NO_MUSEUM_RECORD))
        parse = paris_excavations.field_number
        self.assertEqual(parse("T. 504"), parse("T 0504"))
        self.assertNotEqual(parse("TG 504"), parse("T 0504"))
        for value in ("CCO T 301", "T ?", "TG 504a", "T 031 ?"):
            with self.assertRaises(ValueError):
                parse(value)

    def test_disputed_field_numbers_do_not_downgrade_other_objects(self):
        cautions = Cautions()
        for entry in self.data.values():
            cautions.register(entry)
        for pid in ("P511422", "P511430", "P511448"):
            d = self.seals[pid]
            row = dict(source_id=pid, source="louvre", status="confirmed")
            self.assertEqual(d["parrot_1948_comparison"]["reference"], "pp. 256 and 261")
            for name in ("cdli", "louvre"):
                supported = pid == "P511448" or (pid == "P511430" and name == "cdli")
                self.assertEqual(cautions.inventory(row, "excavation_no", d[name + "_excavation_no"]),
                                 "confirmed" if supported else "candidate")
            self.assertEqual(cautions.inventory(row, "museum_no", d["louvre_museum_no"]), "confirmed")
        self.assertIn("TP 36", self.seals["P511430"]["parrot_1948_comparison"]["observation"])
        self.assertEqual(next(i["value"] for i in self.data["P511422"]["issues"]
                              if i["kind"] == "louvre_dimension_outlier")["Diamètre"], "7,5 cm")

    def test_article_measurements_and_figure_scopes(self):
        statue, dish = self.data["P226530"], self.data["P498052"]
        self.assertIn("joined fragments", statue["object"]["dimensions"])
        self.assertIn("20 cm", statue["object"]["dimensions"])
        self.assertEqual(statue["object"]["museum_no"], "AO 36 + EŞ 438")
        self.assertIn("EŞEM 438", statue["resources"][0]["scope"])
        self.assertIn("AO 36", statue["resources"][1]["scope"])
        self.assertEqual(dish["publications"][0]["doi"], "10.1086/684811")
        self.assertIn("14 × 12 × 6 cm", dish["object"]["dimensions"])
        self.assertNotIn("36 cm", dish["object"]["dimensions"])
        self.assertEqual(dish["details"]["reconstruction"]["status"], "candidate")
        self.assertTrue(all(x["credit"] and x["rights"] and x["reference"]
                            for r in (statue, dish) for x in r["resources"]))


class ExcavationReports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tello = rows("tello")
        cls.dyn = rows("janneau")

    def test_edition_coverage_and_credits(self):
        self.assertEqual(set(self.tello), paris_tello.REVIEWED)
        self.assertEqual(set(self.dyn), paris_janneau.REVIEWED)
        self.assertEqual({p for p, r in self.dyn.items() if "cdli_reference" in r["details"]},
                         set(paris_janneau.CITED))
        for r in (*self.tello.values(), *self.dyn.values()):
            self.assertRegex(r["details"]["pdf_sha256"], "^[a-f0-9]{64}$")
            self.assertIn("#page=", r["url"])
            for x in r.get("resources", []):
                self.assertTrue(x["credit"] and x["rights"] and x["reference"] and x["scope"])
                self.assertIn("#page=", x["url"])
                if x["kind"] == "translation":
                    self.assertEqual(x["language"], "fr")

    def test_excavator_plans_and_scope(self):
        for pid, point, plan in [("P226945", "b", "E"), ("P226946", "d", "E"),
                                 ("P227481", "N", "F"), ("P227482", "O", "F")]:
            find = self.tello[pid]["details"]["find_context"]
            self.assertEqual((find["point"], find["plan"]), (point, plan))
            self.assertIn("#page=", find["url"])
        self.assertEqual(self.tello["P226946"]["object"]["dimensions"]["height"], "40 mm")
        self.assertEqual(self.tello["P227481"]["object"]["dimensions"]["length"], "0.35 m")
        self.assertEqual(self.tello["P227482"]["status"], "candidate")
        self.assertNotIn("object", self.tello["P227482"])
        for pid in ("P226944", "P227480"):
            self.assertEqual(scope_of(self.tello[pid]), "group")
            self.assertNotIn("resources", self.tello[pid])

    def test_cros_illustrations_and_uncertainty(self):
        plate = [self.tello[p] for p in paris_tello.PLATE]
        self.assertEqual(len(plate), 7)
        self.assertTrue(all(row["resources"][0]["url"].endswith("#page=199") for row in plate))
        bulla = self.tello["P121768"]
        self.assertNotIn("louvre_url", bulla["details"])
        self.assertEqual(bulla["details"]["find_context"]["status"], "candidate")
        self.assertEqual(bulla["object"]["museum_no"], self.dyn["P121768"]["object"]["museum_no"])
        self.assertEqual(self.tello["P480962"]["issues"][0]["kind"], "object_type_difference")

    def test_messenger_inventory_labels_and_chronological_scope(self):
        for rtc, (pid, number, first, loc) in paris_janneau.MESSENGERS.items():
            row = self.dyn[pid]
            self.assertEqual(row["object"]["museum_no"], f"AO {number}")
            self.assertEqual(row["details"]["rtc_reference"], f"RTC {rtc}")
            self.assertEqual(row["resources"][0]["reference"], loc)
            self.assertTrue(row["url"].endswith(f"#page={first + 20}"))
        self.assertEqual(self.dyn["P128479"]["issues"][0]["value"], "AO 03163")
        self.assertEqual(self.dyn["P128476"]["object"]["museum_no"], "AO 3460")
        self.assertNotIn("object", self.dyn["P128442"])
        self.assertEqual(scope_of(self.dyn["P128432"]), "group")
        for pid, *_ in paris_janneau.DATES.values():
            self.assertNotIn("resources", self.dyn[pid])
            self.assertNotIn("object", self.dyn[pid])

    def test_historical_collections_and_seals(self):
        for pid in ("P109301", "P200613", "P200647", "P200648"):
            self.assertNotIn("object", self.dyn[pid])
        self.assertIn("Toscanne", self.dyn["P109301"]["details"]["historical_collection"])
        self.assertIn("unnamed", self.dyn["P200613"]["details"]["historical_collection"])
        self.assertIn("reconstructed", self.dyn["P200647"]["resources"][1]["scope"])
        self.assertEqual(self.dyn["P200648"]["details"]["cdli_seal_numbers"], ["S004626"])
        self.assertEqual(self.dyn["P108825"]["details"]["seal_count_in_note"], 3)
        self.assertEqual(self.dyn["P128584"]["details"]["seal_count_in_note"], 4)
        self.assertEqual(self.dyn["P226934"]["object"]["dimensions"]["mass"], "2 kg. 510975")
        self.assertEqual(self.dyn["P128582"]["issues"][0]["kind"], "historical_publication_distinction")
        self.assertFalse(self.dyn["P127283"]["relations"][0]["identity_merge"])


class PublishedConcordances(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pubs = rows("publications")

    def test_sources_and_credits(self):
        self.assertEqual(set(self.pubs), paris_publications.REVIEWED)
        for r in self.pubs.values():
            self.assertTrue(r["publications"][0]["authors"])
            for resource in r.get("resources", []):
                self.assertTrue(resource["credit"] and resource["rights"])
                self.assertIn("#page=", resource["url"])
                self.assertRegex(r["details"]["pdf_sha256"], "^[a-f0-9]{64}$")

    def test_hilprecht_pages_and_dimensions(self):
        self.assertIn("5.30 cm", self.pubs["P109334"]["object"]["dimensions"])
        self.assertIn("part", self.pubs["P109334"]["object"]["preservation"].lower())
        second = self.pubs["P109335"]
        self.assertEqual(second["details"]["cdli_reference"], "140 2")
        self.assertIn("p. 138", second["issues"][0]["detail"])
        self.assertTrue(second["resources"][0]["url"].endswith("#page=182"))
        self.assertTrue(second["details"]["reader_url"].endswith("/page/n181/mode/1up"))
        self.assertTrue(self.pubs["P109336"]["details"]["dimensions_url"].endswith("#page=183"))
        self.assertTrue(self.pubs["P109336"]["resources"][0]["url"].endswith("#page=184"))

    def test_overlapping_seals_and_no_inferred_inventory(self):
        a, b = self.pubs["P500139"], self.pubs["P200647"]
        self.assertEqual(a["details"]["cdli_reference"], b["details"]["cdli_reference"])
        self.assertEqual([x["details"]["published_section"] for x in (a, b)], ["N", "O"])
        self.assertEqual([x["details"]["cdli_seal_no"] for x in (a, b)], ["S003129", "S002888"])
        self.assertNotIn("object", a)
        self.assertTrue(all(r["scope"].startswith("seal") for r in a["resources"] + b["resources"]))
        self.assertFalse(a["relations"][0]["identity_merge"])
        self.assertEqual(a["relations"][0]["target"], b["source_id"])

    def test_jean_and_legrain(self):
        for pid, page in [("P128704", 218), ("P128646", 191)]:
            self.assertTrue(self.pubs[pid]["resources"][0]["url"].endswith(f"#page={page}"))
            self.assertEqual(self.pubs[pid]["resources"][1]["language"], "fr")
        self.assertNotIn("resources", self.pubs["P134907"])
        self.assertIn("date_reading_difference", [x["kind"] for x in self.pubs["P128704"]["issues"]])

    def test_dmma_15_is_not_16(self):
        self.assertNotIn("museum_no", self.pubs["P128004"]["object"])
        disputed = self.pubs["P128005"]
        self.assertEqual(disputed["status"], "candidate")
        self.assertEqual(disputed["details"]["durand_number_as_cited"], "15sic")
        self.assertEqual(disputed["object"]["museum_no"], "H.878")
        self.assertEqual(self.pubs["P480065"]["object"]["dimensions"]["thickness"], "16 mm")

    def test_group_scope_and_comparisons(self):
        self.assertEqual(scope_of(self.pubs["P128060"]), "lot")
        self.assertEqual(scope_of(self.pubs["P432028"]), "edition")
        self.assertNotIn("resources", self.pubs["P432028"])
        self.assertNotIn("resources", self.pubs["P139509"])
        self.assertEqual(set(self.pubs["P507933"]["object"]["dimensions"]), {"tablet", "envelope"})
        for pid in paris_publications.OATHS:
            self.assertNotIn("resources", self.pubs[pid])
            self.assertEqual(set(self.pubs[pid]["details"]["shared_formula"]["members"]),
                             set(paris_publications.OATHS))
        fragment = self.pubs["P235286"]
        relation, = fragment["relations"]
        self.assertEqual((relation["target"], status_of(fragment, relation)), ("P500226", "candidate"))
        self.assertFalse(relation["identity_merge"])

    def test_collection_campaign_is_not_individual_media(self):
        context = rows("collections")
        self.assertEqual(Counter(scope_of(r) for r in context.values()), {"collection": 139, "group": 13, "edition": 4})
        self.assertTrue(all("resources" not in r and "object" not in r for r in context.values()))
        self.assertEqual(sum(r["details"]["cdli_collection_id"] == 71 for r in context.values()), 83)
        self.assertEqual(context["P212403"]["details"]["campaign"], "2002-06")
        self.assertEqual(context["P212403"]["details"]["institutional_notice"]["collection"],
                         "Bibliothèque de Fels")
        he = [r for r in context.values() if r["details"]["cdli_collection_id"] == 820]
        self.assertEqual(len(he), 11)
        self.assertEqual({r["details"]["catalogue_record"]["ephe_year"] for r in he}, {"1981"})
        self.assertEqual({r["details"]["catalogue_record"]["bdtns_year"] for r in he}, {"1982"})
        self.assertEqual(context["P109275"]["details"]["catalogue_record"]["cdli_locator"], "DoCu 348")
        self.assertEqual(context["P109272"]["details"]["project_report"]["project_start"], "2019")
        self.assertEqual(context["P109272"]["details"]["collection_history"]["reported_entries"], 628)
        self.assertEqual(context["P109272"]["details"]["photographic_project"]["name"], "Digibarchi")
        self.assertEqual(context["P275228"]["relations"][0]["target"], "P218035")
        self.assertEqual(rows("review")["P127714"]["relations"][0]["target"], "P133559")
        self.assertEqual(rows("review")["P127714"]["issues"][1]["kind"], "collection_conflict")
        self.assertEqual(rows("review")["P127714"]["details"]["bdtns_parallel_inventory"], "L –––")
        for r in [*context.values(), *rows("review").values()]:
            for rel in r.get("relations", []):
                self.assertEqual(status_of(r, rel), "candidate")
                self.assertFalse(rel["identity_merge"])

    def test_municipal_collections_and_specific_alternates(self):
        context, review = rows("collections"), rows("review")
        self.assertEqual(context["P115918"]["details"]["collection_history"]["year"], 1962)
        self.assertEqual(context["P115933"]["details"]["collection_history"]["year"], 1957)
        self.assertEqual(context["P115933"]["details"]["cdli_museum_no"], "LR 08b")
        self.assertEqual(context["P115933"]["issues"][0]["kind"], "collection_notice_difference")
        for pid, alt in [("P115920", "AF 308"), ("P115921", "AF 303"), ("P128030", "AF 330")]:
            self.assertEqual(review[pid]["object"]["museum_no"], alt)
            self.assertIn(alt, review[pid]["details"]["bdtns_museum_no"])
            self.assertEqual(scope_of(review[pid]), "alternate")

    def test_date_readings_and_bibliographic_disagreement(self):
        data = rows("notizia")
        self.assertEqual(set(data), set(paris_notizia.REFERENCES))
        self.assertEqual(data["P108926"]["details"]["cdli_atf_check"]["day"], 12)
        self.assertEqual(data["P108926"]["details"]["cdli_date"], "00.00.02.22")
        self.assertEqual(data["P108941"]["issues"][0]["value"], "182")
        self.assertEqual(data["P108941"]["issues"][0]["preferred"], "192")
        self.assertEqual(data["P108934"]["details"]["cited_label"], "DAS 182")
        self.assertEqual(data["P127690"]["details"]["cited_label"], "RA 19, 46")
        self.assertEqual(data["P127691"]["details"]["cited_label"], "RA 19, 46 A")
        self.assertEqual(len(data["P127695"]["details"]["date_observations"]), 2)

    def test_year_names_keep_source_uncertainty(self):
        data = rows("years")
        self.assertEqual(set(data), paris_years.REVIEWED)
        self.assertEqual(data["P217004"]["status"], "candidate")
        self.assertEqual(data["P491924"]["details"]["year_name_observations"][0]["label"], "UNe")
        self.assertEqual(data["P453231"]["status"], "confirmed")
        self.assertEqual(data["P453231"]["details"]["year_name_observations"][0]["status"], "candidate")
        self.assertEqual(len(data["P128430"]["details"]["year_name_observations"]), 3)
        self.assertNotIn("P128438", data)

    def test_year_list_citations_are_distinct_from_year_assignments(self):
        data = rows("years")
        self.assertEqual(len(data), 151)
        self.assertTrue(all(len(r["publications"]) == 1 and r["publications"][0]["url"] == paris_years.URL
                            for r in data.values()))
        entries = [item for r in data.values() for item in r["details"]["year_name_observations"]]
        self.assertEqual(Counter(item["status"] for item in entries), {"asserted": 111, "candidate": 29})
        self.assertEqual([x["label"] for x in data["P114991"]["details"]["year_name_observations"]], ["SH08 A"])
        self.assertEqual(data["P128439"]["publications"][0]["reference"], "pp. 264, 265")
        self.assertEqual(data["P202591"]["status"], "candidate")
        self.assertEqual(data["P388794"]["details"]["cited_publication"], "bdtns:B006870")
        self.assertEqual(data["P111436"]["details"]["cited_reference"], "6713")
        self.assertEqual(data["P379137"]["details"]["year_name_observations"][0]["label"], "SH15")
        self.assertNotIn("P293338", data)

    def test_changed_year_list_anchors_are_rejected(self):
        p = "P202583"
        item = dict(id=202583, museum_no="BM 015729")
        epsd = dict(source_id=p, object=dict(museum_no="BM 015729"))
        pub = dict(key="bdtns:B000817", key_status="confirmed", type="cataloguing", designation="CBT 2, BM 015729")
        ref = dict(source_id=p, status="confirmed", details=dict(linked_p_ids=[p]), publications=[pub])
        self.assertEqual(paris_years.match(item, epsd, ref)[2], [(264, "SH08 A")])
        for replacement in (dict(status="candidate"), dict(details=dict(linked_p_ids=[p, "P202585"])),
                            dict(publications=[dict(pub, key_status="candidate")]), dict(publications=[dict(pub, type="study")]),
                            dict(publications=[dict(pub, designation="CBT 2, BM 015729a")])):
            with self.assertRaises(ValueError):
                paris_years.match(item, epsd, dict(ref, **replacement))
        with self.assertRaises(ValueError):
            paris_years.match(dict(item, museum_no="BM 015729a"), epsd, ref)
        with self.assertRaises(ValueError):
            paris_years.match(dict(id=111436, publications=[dict(publication_id=18567, exact_reference="6712")]),
                              dict(source_id="P111436", details=dict(designation="ITT 5 06713")))

    def test_discussion_citations_do_not_supply_dates(self):
        data = rows("years")
        notes = [r for r in data.values() if not r["details"]["year_name_observations"]]
        self.assertEqual(len(notes), 15)
        self.assertEqual(Counter(r["details"]["discussion"]["page"] for r in notes),
                         {268: 3, 273: 6, 283: 2, 284: 3, 288: 1})
        self.assertEqual(data["P361973"]["publications"][0]["reference"], "pp. 268, 269")
        self.assertEqual(len(data["P361973"]["details"]["year_name_observations"]), 1)
        self.assertEqual(data["P114376"]["publications"][0]["reference"], "p. 273, n. 8")
        self.assertEqual(data["P320044"]["publications"][0]["reference"], "p. 283, n. 18")
        self.assertIn("tentative", data["P320380"]["details"]["discussion"]["detail"])
        self.assertIn("AMB-08b", data["P133383"]["details"]["discussion"]["detail"])
        spec = paris_years.ADDITIONS["P208505"]
        pub = dict(key="bdtns:B005911", designation="Studi Mayer, p. 62")
        self.assertTrue(paris_years.bdtns_anchor(spec, dict(pub, type="edition")))
        self.assertFalse(paris_years.bdtns_anchor(spec, dict(pub, type="study")))
