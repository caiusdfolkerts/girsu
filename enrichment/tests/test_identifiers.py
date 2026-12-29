import unittest

from enrichment.identifiers import (alias_matches, alias_terms, external_labels, extra_labels, identifiers,
                                    identifier_query, inventory_status, publication_locator)
from enrichment.reconcile import Cautions


class IdentifiersTest(unittest.TestCase):
    def test_exact_groups_and_evidence(self):
        first = dict(scheme="bdtns", value="028614", status="asserted",
                     scope="record", evidence_id=9)
        rows = [first, dict(first, evidence_id=3), first,
                dict(first, evidence_id=10, scope="historical"),
                dict(first, evidence_id=8, status="candidate"),
                dict(first, evidence_id=11, url="https://example.org/1", url_basis="scheme_route")]
        grouped = identifiers({"identifiers": rows})
        self.assertEqual(len(grouped), 4)
        self.assertEqual(grouped, identifiers({"identifiers": list(reversed(rows))}))
        self.assertEqual([x["evidence"] for x in grouped], [[10], [3, 9], [11], [8]])
        self.assertNotIn("url", grouped[1])
        self.assertEqual(grouped[2]["url_basis"], "scheme_route")
        self.assertEqual(grouped[3]["status"], "candidate")

    def test_unverified_resolver(self):
        row = dict(scheme="ucla_ark", value="21198/zz001z08q1", status="asserted",
                   scope="historical", evidence_id=12, data={"resolver_status": "unverified"})
        self.assertEqual(identifiers({"identifiers": [row]})[0]["resolver_status"], "unverified")

    def test_no_loss_of_internal_padding(self):
        a = "21198/zz001z08q1"
        b = "21198/zz001z8q01"
        self.assertTrue(alias_matches("ark:/" + a, "ucla_ark", a))
        self.assertFalse(alias_matches(a, "ucla_ark", b))
        self.assertFalse(alias_matches("W_1896-0410-76", "bm", "W_1896-410-76"))
        self.assertFalse(alias_matches("epsd2/admin/ur3/P012345", "oracc",
                                       "epsd2/admin/ur3/P12345"))
        self.assertTrue(alias_matches("AO 27506", "museum_no", "AO 027506"))

    def test_qualified_query(self):
        self.assertEqual(identifier_query("BDTNS 23"), ("BDTNS 23", "bdtns"))
        self.assertEqual(identifier_query("CDLI P109033"), ("P109033", "cdli"))
        self.assertEqual(identifier_query("CDLI 109033"), ("P109033", "cdli"))
        self.assertEqual(identifier_query("Louvre AO 27506"), ("AO 27506", "museum_no"))
        self.assertEqual(identifier_query("Musée du Louvre, AO 27506"), ("AO 27506", "museum_no"))
        self.assertEqual(identifier_query("Louvre 27506"), ("Louvre 27506", None))
        self.assertEqual(identifier_query("Louvre cl010151815"), ("cl010151815", "louvre"))
        self.assertEqual(identifier_query("https://collections.louvre.fr/en/ark%3A/53355/cl010151815"),
                         ("cl010151815", "louvre"))
        self.assertEqual(identifier_query("British Museum BM 14821"), ("BM 14821", "museum_no"))
        self.assertEqual(identifier_query("British Museum B.M. 017240 . A"), ("B.M. 017240 . A", "museum_no"))
        self.assertEqual(identifier_query("Louvre AO 27549 A"), ("AO 27549 A", "museum_no"))
        self.assertEqual(identifier_query("Louvre AO 27549+A"), ("Louvre AO 27549+A", None))
        self.assertEqual(identifier_query("Louvre AO 3547b", "bm_inventory"),
                         ("Louvre AO 3547b", "bm_inventory"))
        self.assertEqual(identifier_query("https://www.loc.gov/item/2020741383/"), ("2020741383", "lccn"))
        self.assertEqual(identifier_query("Louvre AO 27506", "louvre"), ("Louvre AO 27506", "louvre"))
        self.assertEqual(identifier_query("FactGrid Q123"), ("Q123", "factgrid"))
        self.assertEqual(identifier_query("CDLI S006348"), ("S006348", "cdli_seal"))
        self.assertEqual(identifier_query("https://cdli.earth/artifacts/123"),
                         ("P000123", "cdli"))
        self.assertEqual(identifier_query("https://www.ebl.lmu.de/library/1859%2C1014.452"),
                         ("1859,1014.452", "ebl"))
        self.assertEqual(identifier_query("https://oracc.museum.upenn.edu/epsd2/admin/ur3/P109033"),
                         ("epsd2/admin/ur3/P109033", "oracc"))
        self.assertEqual(identifier_query("https://example.org/123", "bdtns"),
                         ("https://example.org/123", "bdtns"))
        self.assertEqual(identifier_query("BDTNS 23", "museum_no"), ("BDTNS 23", "museum_no"))
        self.assertEqual(identifier_query("https://findingaids.princeton.edu/catalog/C0848_c000000006"),
                         ("C0848_c000000006", "princeton"))

    def test_controlled_variants(self):
        self.assertEqual(alias_terms("A.O. 027506"), ("a o 27506", "ao 27506"))
        self.assertEqual(alias_terms("VATh 2200"), ("vath 2200", "v a th 2200"))
        self.assertEqual(alias_terms("V.A.T. 2200"), ("v a t 2200", "vat 2200"))
        self.assertEqual(alias_terms("N.A.B.U. 2011/50"), ("n a b u 2011 50", "nabu 2011 50"))
        self.assertEqual(alias_terms("ITT II/1, 03312"), ("itt ii 1 3312", "itt 2 1 3312"))
        self.assertEqual(alias_terms("NSGU 2, 46"), ("nsgu 2 46", "nsgu ii 46"))
        self.assertEqual(alias_terms("SAT II 3"), ("sat ii 3", "sat 2 3"))
        self.assertEqual(alias_terms("HLC 143"), ("hlc 143",))
        self.assertEqual(alias_terms("CBT II, p. 188"), ("cbt ii p 188", "cbt 2 p 188"))
        self.assertEqual(alias_terms("CT X pl. 42"), ("ct x pl 42", "ct 10 pl 42"))
        self.assertEqual(alias_terms("MVN XIX 233"), ("mvn xix 233", "mvn 19 233"))
        self.assertEqual(alias_terms("MVN IIII 233"), ("mvn iiii 233",))
        self.assertEqual(alias_terms("NG II"), ("ng ii",))
        self.assertEqual(alias_terms("BM II 123"), ("bm ii 123",))
        self.assertEqual(alias_terms("TCTI 3, 06408"), ("tcti 3 6408", "tcti iii 6408"))
        self.assertEqual(alias_terms("1895,0330.81"), ("1895 330 81", "1895 3 30 81"))
        self.assertEqual(alias_terms("1895-03-30, 0081"), ("1895 3 30 81", "1895 330 81"))
        self.assertEqual(alias_terms("95-3-30, 0081"), ("95 3 30 81",))
        self.assertEqual(alias_terms("1895,1530.81"), ("1895 1530 81",))
        self.assertEqual(alias_terms(" "), ())

    def test_istanbul_shorthand_keeps_the_suffix(self):
        self.assertEqual(alias_terms("L 004933"), ("l 4933", "ist l 4933"))
        self.assertEqual(alias_terms("Ist L 4933"), ("ist l 4933",))
        self.assertFalse(alias_matches("L 3912", "museum_no", "Ist L 3912*"))
        self.assertFalse(alias_matches("L 3912*", "museum_no", "Ist L 3912"))
        self.assertNotIn("ist l 3912", alias_terms("L 3912bis"))

    def test_component_marks_and_disputed_photograph_label(self):
        def marks(source, obj, **kwargs):
            row = dict(source_id="P100000", source=source, status="confirmed", object=obj, **kwargs)
            return set(extra_labels(row,Cautions()))
        self.assertIn(("accession_no","M100","asserted","record"),
                      marks("cdli",dict(accession_no="01.152; M100")))
        self.assertIn(("accession_no","VAT 02267","asserted","historical"),
                      marks("cdli",dict(accession_no="GIS 12; VAT 02267")))
        self.assertIn(("museum_no","W 007","asserted","component"),
                      marks("bdtns",dict(museum_no="W 006 & W 007")))
        self.assertIn(("museum_no","OIM A 01187B","asserted","component"),
                      marks("bdtns",dict(museum_no="OIM A 01187A + OIM A 01187B")))
        self.assertFalse(marks("bdtns",dict(museum_no="BM 015873 + BM 016154")))
        group = dict(collection="Istanbul Archaeological Museum, Istanbul, Turkey",
                     museum_no="L 00910 + L 23903 + L 28865")
        self.assertIn(("museum_no","Ist L 28865","asserted","component"), marks("bdtns", group))
        self.assertIn(("museum_no","Ist L 00910 + Ist L 23903 + Ist L 28865","asserted","record"),
                      marks("bdtns", group))
        pieces = dict(group, museum_no="L 07218 + 07260")
        a = dict(type="cataloguing", designation="ITT 4 07218", reference="07218", key_status="confirmed")
        b = dict(type="edition", designation="ITT 4 07260", reference="07260", key_status="asserted")
        self.assertIn(("museum_no","Ist L 07260","asserted","component"),
                      marks("bdtns", pieces, publications=[a,b]))
        for pubs in ([b], [a,dict(b,key_status="candidate")], [a,dict(b,designation="MVN 4 07260")]):
            self.assertFalse(marks("bdtns", pieces, publications=pubs))
        self.assertFalse(marks("bdtns", dict(pieces, museum_no="L 07218 (+) 07260"), publications=[a,b]))
        for ambiguous in (dict(group, collection="Private"), dict(group, museum_no="L 00824 (+) L 27774"),
                          dict(group, museum_no="L 00910 + 23903 + 28865")):
            self.assertFalse(marks("bdtns", ambiguous))
        self.assertIn(("other_inventory","YPM BC 016230","candidate","record"),
                      marks("yale",{},details=dict(catalog_number="YPM BC 016230"),
                            issues=[dict(kind="caption_conflict")]))

    def test_placeholder_and_qualification(self):
        self.assertFalse(alias_matches("L", "museum_no", "L ---"))
        self.assertTrue(alias_matches("L ---", "museum_no", "L ---"))
        self.assertFalse(alias_matches("BM 195 + BM 300", "museum_no", "BM 195 (+) BM 300"))
        self.assertFalse(alias_matches("LB 0142*", "museum_no", "LB 0142"))
        self.assertEqual(inventory_status({}, "museum_no", "L ---", "asserted"), "unresolved")
        self.assertEqual(inventory_status({}, "museum_no", "CBL --- (=Berens 24)", "asserted"), "unresolved")
        self.assertEqual(inventory_status({}, "museum_no", "A. 1249-1982 (= Amherst ---)", "confirmed"),
                         "candidate")
        for label in ("UCLB --- (formerly SA 263)", "Anonymous (=Amherst 198)", "BNUS ––– (cast)",
                      "UM 29-15–––-", "Cugnin ––– (two casts)", "Owen ––– (Auburn 43)",
                      "AO ––– [AO 32469-AO 32492]", "AO ––– [AO 32469-AO 32492] (= AF –––)"):
            self.assertEqual(inventory_status({}, "museum_no", label, "asserted"), "unresolved", label)
        self.assertEqual(inventory_status({}, "museum_no", "MAH 16450 [Amherst –––]", "confirmed"),
                         "candidate")
        self.assertEqual(inventory_status({}, "museum_no", "ŠAM I–A 120/1035", "confirmed"),
                         "confirmed")
        self.assertEqual(inventory_status({}, "accession_no", "1901-10-12, nn", "asserted"),
                         "unresolved")
        self.assertEqual(inventory_status({}, "museum_no", "BM 012422 (?)", "asserted"), "candidate")
        disputed = dict(issues=[dict(kind="museum_number_difference")])
        self.assertEqual(inventory_status(disputed, "museum_no", "AO 03463", "asserted"), "candidate")
        self.assertEqual(inventory_status(disputed, "accession_no", "AOTc 5", "asserted"), "asserted")

    def test_incomplete_labels_do_not_become_individual_numbers(self):
        self.assertFalse(alias_matches("a", "accession_no", "— a"))
        self.assertTrue(alias_matches("— a", "accession_no", "— a"))
        for field, mark in (("accession_no", "— b"), ("factgrid_alias", "— c"),
                            ("museum_no", "AO (number lost)"), ("museum_no", "Harding-Smith "),
                            ("accession_no", "none"), ("accession_no", "P.unk"),
                            ("factgrid_alias", "not listed in sicat"),
                            ("factgrid_label", "Cuneiform Tablet Missing designation"),
                            ("designation", "unpublished unassigned ")):
            self.assertEqual(inventory_status({}, field, mark, "confirmed"), "unresolved", mark)
        for mark in ("TG xxY", "Erm XXXX"):
            self.assertEqual(inventory_status({}, "museum_no", mark, "confirmed"), "candidate", mark)
        for mark in ("CMA A", "Erm AAA", "LB.142.unk", "MRAH-O.unk.2", "APM 6434"):
            self.assertEqual(inventory_status({}, "museum_no", mark, "confirmed"), "confirmed", mark)
        self.assertEqual(inventory_status({}, "designation", "RA 62, p. 8 no. 12 = AO (number lost)",
                                          "asserted"), "asserted")

    def test_component_only(self):
        row = dict(source="relations", source_id="P102426", status="asserted", details={
            "inventory_groups": [{"parts": [
                {"name": "BM 019560", "status": "asserted"},
                {"name": "BM 109165", "status": "candidate", "connective": "(+)"},
                {"name": "frags.", "status": "unresolved"}]}]})
        self.assertEqual(list(extra_labels(row, Cautions())), [
            ("museum_no", "BM 019560", "asserted", "component"),
            ("museum_no", "BM 109165", "candidate", "component")])

    def test_no_invented_components(self):
        row = dict(source="cdli", source_id="P000001", status="confirmed",
                   object=dict(museum_no="BM 123+A", accession_no="1900-02-01, 0001"))
        self.assertEqual(list(extra_labels(row, Cautions())), [])
        row["object"]["museum_no"] = "CBL --- (=Berens 24)"
        self.assertEqual(list(extra_labels(row, Cautions())), [
            ("museum_no", "Berens 24", "confirmed", "record")])
        row["object"]["museum_no"] = "UCLB --- (formerly SA 263)"
        self.assertEqual(list(extra_labels(row, Cautions())), [
            ("museum_no", "SA 263", "confirmed", "historical")])

    def test_alternate_oracc_path(self):
        row = dict(source="american_oracc", source_id="P361796", status="confirmed",
                   identifiers=[dict(scheme="oracc", value="epsd2/admin/ur3/P517953", scope="edition"),
                                dict(scheme="oracc", value="epsd2/catalogue/P361796")])
        self.assertEqual(list(extra_labels(row, Cautions())),
                         [("oracc_edition_key", "P517953", "confirmed", "edition")])

    def test_source_value_and_project(self):
        raw = dict(value="028614", source_value="028614 dup?")
        self.assertEqual(list(external_labels("bdtns", raw, "candidate", "record", None)),
                         [("bdtns", "028614 dup?", "candidate", "record")])
        self.assertEqual(list(external_labels("oracc_project", {"value": "armep"},
                                              "confirmed", "record", None)), [])
        self.assertEqual(list(external_labels("sm_catalogue", {"value": "1233"},
                                              "asserted", "record", None)),
                         [("sm_catalogue", "SM catalogue 1233", "asserted", "record")])
        url = "https://www.ebl.lmu.de/fragmentarium/BM.12588"
        self.assertEqual(list(external_labels("ebl", {"value": "BM.12588"},
                                              "candidate", "historical", url)),
                         [("ebl", url, "candidate", "historical")])
        self.assertEqual(identifier_query(url), (url, None))

    def test_carrier_mark_can_be_found_without_selecting_the_seal(self):
        from enrichment.catalogue import item_match

        def printed(source, role, mark):
            key = "entry_inventory" if source == "yale_delaporte" else "catalogue_inventory"
            row = dict(source=source, source_id="P456388", status="confirmed", details={key: mark, "role": role})
            field, value, status, scope = next(extra_labels(row, Cautions()))
            return dict(field=field, value=value, status=status, scope=scope)

        for source in ("yale_delaporte", "yale_parrot"):
            seal = printed(source, "seal record", "AO 4627")
            self.assertEqual(seal["scope"], "seal_carrier")
            self.assertFalse(item_match(seal))
            self.assertTrue(item_match(printed(source, "impression on carrier", "AO 4627")))
            self.assertTrue(item_match(printed(source, "physical seal", "AO 4359")))
        group = printed("yale_delaporte", "impression on carrier", "AO 4265–4281, AO 4283–4296")
        self.assertFalse(item_match(group))
        self.assertEqual(printed("yale_delaporte", "seal record", "AOT c.")["status"], "unresolved")

    def test_exact_institutional_urls(self):
        url = "https://viewer.cbl.ie/viewer/image/CT_034/1/LOG_0000/"
        row = dict(source="sketchfab", source_id="P105745", status="confirmed",
                   details={"institutional_reference": url})
        self.assertEqual(list(extra_labels(row, Cautions())),
                         [("institutional_reference", url, "asserted", "record")])
        self.assertFalse(alias_matches(url.replace("034", "34"), "institutional_reference", url))
        url = "https://www.mkg-hamburg.de/sammlung/objekt/keilschrifttafel/1920.108.a/dc00125262"
        self.assertEqual(list(external_labels("mkgh", {"value": "dc00125262"},
                                              "confirmed", "record", url)),
                         [("mkgh", url, "confirmed", "record")])

    def test_explicit_citation_fields(self):
        pub = dict(type="reported_reference", key="bdtns:B000050",
                   designation="ITT 2/1", reference="21")
        self.assertEqual(publication_locator(pub), "ITT 2/1 21")
        self.assertIsNone(publication_locator(pub, "collection"))
        self.assertIsNone(publication_locator(dict(pub, designation="ITT 2/1, 21")))
        self.assertIsNone(publication_locator(dict(pub, key="cdli:1")))
        self.assertIsNone(publication_locator(dict(pub, reference="pp. 144–155")))
        self.assertEqual(publication_locator(dict(pub, reference="ITT 2/1 no. 21")), "ITT 2/1 no. 21")


if __name__ == "__main__":
    unittest.main()
