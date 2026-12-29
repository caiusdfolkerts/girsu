"""Regressions for distinctions that change the meaning of an entry."""
from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory

from enrichment.acquire import cdli, cdli_inputs, concordance, date_comparison, date_lines, history_atf, oracc
from enrichment.catalogue import item_match
from enrichment.common import atf_profile, line_translations, translated_markers, write
from enrichment.display import dated_line, editorial, fact, resource
from enrichment.entry import comparison_context, observations
from enrichment.objects import sections
from enrichment.reconcile import Cautions, scope_of, credit_key
from enrichment.resources import resources
from enrichment.tests.test_objects import evidence, identifier


class TranslationMarkers(TestCase):
    def test_broken_lines_are_not_readings(self):
        text = "&P111111 = Example\n@seal 1\n1. x-x\n2. [x] x\n"
        row = cdli_inputs.project(dict(id=111111, inscription=dict(id=7, artifact_id=111111, atf=text)))
        links, record = cdli.text_links(row, [])
        self.assertTrue(record["profile"]["placeholders_only"])
        historical = history_atf.profile("P111111", 0, 1, text.encode())
        _, old = history_atf.resources("P111111", {}, historical, {}, [])
        for item, in (links, old):
            self.assertEqual((item["kind"], item["numbered_lines"]), ("atf_metadata", 2))
            self.assertIn("unreadable", item["coverage"])
        for content in ("", "1. [x] X", "1. [x]-lu2", "1. 1(disz) x"):
            self.assertNotIn("placeholders_only", atf_profile(content))

    def test_edition_with_only_x_and_one_with_a_reading(self):
        p, project = "P111111", "epsd2/admin/ur3"
        data = dict(project=project, textid=p, license="CC0", cdl=[dict(node="l", f=dict(form="x-x"))])
        def link():
            return oracc.resources(project, p, oracc.edition_stats(data, p, project))[0]
        self.assertEqual(link()["kind"], "edition_record")
        self.assertEqual(link()["words"], 1)
        data["cdl"].append(dict(node="l", f=dict(form="3(disz)")))
        self.assertEqual(link()["kind"], "transliteration")

    def test_credit_is_not_a_display_count(self):
        r = dict(kind="transliteration", access="record", status="asserted",
                 url_basis="bdtns_contributor_role", partial_credit=True)
        self.assertIn("attributed in BDTNS credits", resource(r))
        self.assertIn("partial contribution", resource(r))
        self.assertNotIn("displayed lines", resource(r))
        self.assertIn("displayed lines", resource(dict(r, url_basis="bdtns_display_rows")))

    def editions(self, lines):
        text = "&P111111 = Example\n1. example\n" + lines
        row = cdli_inputs.project(dict(id=111111, inscription=dict(id=7, artifact_id=111111, atf=text)))
        issues = []
        links, record = cdli.text_links(row, issues)
        yield record["profile"], links, issues
        issues = []
        profile = history_atf.profile("P111111", 0, 1, text.encode())
        record, links = history_atf.resources("P111111", {}, profile, {}, issues)
        yield record, links, issues

    def test_only_gaps_do_not_announce_a_translation(self):
        for profile, links, issues in self.editions("#tr.en: x x x\n#tr.en: [...]?\n#tr.fr: …\n"):
            self.assertEqual(profile["translations"], dict(en=2, fr=1))
            self.assertEqual(profile["translations"], profile["translation_placeholders"])
            self.assertEqual([x["kind"] for x in links], ["transliteration"])
            self.assertEqual([x["kind"] for x in issues], ["translation_placeholders"])

    def test_marked_passages_do_not_count_the_gaps(self):
        text = "#tr.en: x\n#tr.fr: ...\n#tr.fr: [...] 3 moutons\n#tr.fr: 2\n"
        for profile, links, issues in self.editions(text):
            self.assertFalse(issues)
            self.assertEqual(translated_markers(profile), {"fr":2})
            link, = [x for x in links if x["kind"] == "translation"]
            self.assertEqual(link["languages"], ["fr"])
            self.assertEqual(link["markers"], {"fr":2})
            self.assertEqual(link["placeholders"], {"en":1, "fr":1})
            rendered = resource(dict(link, access="record", evidence=[1]))
            self.assertIn("2 (fr)", rendered)
            self.assertIn("2 placeholder rows excluded", rendered)
        self.assertEqual(line_translations("#tr.en:  \n2. example\n"), {})
        self.assertEqual(translated_markers({"translations":{"de":2}}), {"de":2})


class CalendarLines(TestCase):
    def test_whole_lines_with_qualified_signs(self):
        body = ("@tablet\n@obverse\n6. iti amar-a-<a>-si\n7. iti ezem-[{d}]szul-gi#\n"
                "8. mu si-mu-ru-[um]{ki} ba-hul\n9. iti mu-szu-du8!\n"
                "10. iti gu4-ra2-bi2-mu2?\n11. iti sze-sag11-<<ku5>>\n"
                "12. iti [amar-a-a-si\n13. iti a[mar]-a-a-si\n14. iti x-a-a-si\n"
                "@seal 1\n1. iti [ezem]-{d}dumu-zi")
        lines = list(date_lines.locate(body))
        self.assertEqual([x.get("girsu_month") for x in lines], [10, 7, None, 9, 2])
        self.assertEqual([x["sign_qualifications"] for x in lines],
                         [["supplied"], ["restored", "damaged"], ["restored"], ["corrected"], ["uncertain"]])
        sample = dict(registered_sha256="hash", expressions=lines, month_markers=4)
        notes = list(observations(dict(evidence=[evidence(1, "girsu", details=dict(registered_sha256="hash")),
                                                   evidence(2, "date_lines", details=sample)])))
        self.assertTrue(all(x["status"] == "candidate" for x in notes))
        self.assertEqual(notes[0]["value"], "iti amar-a-<a>-si")
        self.assertIn("supplied", dated_line(notes[0]))
        self.assertFalse(comparison_context("ebl_date_comparison", dict(field="month"), notes))
        self.assertEqual(comparison_context("ebl_date_comparison", dict(field="month"), notes[:1]),
                         notes[0])
        self.assertEqual(comparison_context("ebl_date_comparison", dict(field="year"), notes),
                         notes[2])
        self.assertFalse(comparison_context("ebl_date_comparison", dict(field="day"), notes))
        self.assertFalse(date_comparison.month_context("AS02 - 10 - 00", "Amar-Suen.02.01.00",
                         dict(expressions=lines[:1], month_markers=1), "Ĝirsu"))

    def test_authority_context_stays_with_its_source(self):
        note, = observations(dict(evidence=[evidence(7, "bm", details=dict(
            authority_note="Older reading", authority_note_url="https://publikationen.badw.de/en/010649617"))]))
        self.assertEqual(note["scope"], "historical")
        self.assertEqual(note["evidence"], [7])
        self.assertEqual(comparison_context("ebl_ruler_context", {"ruler":"Bur-Sin"}, [note]), note)
        self.assertFalse(comparison_context("ebl_ruler_context", {"ruler":"Hammurapi"}, [note]))

    def test_explicit_month_with_year_qualifications(self):
        line, = date_lines.locate("@reverse\n1. iti ezem-{d}dumu-zi")
        sample = dict(expressions=[line], month_markers=1)
        reading = date_comparison.month_context("SH23 - 12 - 00", "Šulgi.24.06.00 (us2 year)", sample, "Umma")
        self.assertEqual(reading["compared_to_girsu"], ["BDTNS"])
        self.assertIn("Compare month 12 there", reading["comment"])
        pair = date_comparison.comparable_months
        self.assertEqual(pair("SH25//SH44//IS03+ - 06 - 00", "Šulgi.32.07.00"), (6,7,False))
        self.assertEqual(pair("SH48 - 06 - 00", "Šulgi.48.07.00 (us2-us2 year)"), (6,7,False))
        self.assertEqual(pair("XXXX - 09 - 00", "--.--.05.00"), (9,5,False))
        for other in ("Šulgi.32.07.00 ?", "Šulgi.32.07.00 (intercalated)",
                      "Šulgi.32.07.00, Šulgi.32.06.00", "Šulgi.32.07.00 (Reichskalender)"):
            self.assertEqual(pair("SH44 - 06 - 00", other), (None,None,False))

    def test_two_intercalary_numerals_and_damaged_or_restored_markers(self):
        other = "Amar-Suen.03.11d.00 (intercalated)"
        pair = date_comparison.comparable_months
        self.assertEqual(pair("AS03 - 12d - 00", other), (12,11,True))
        for n in ("12", "12b", "13", "12d?"):
            self.assertEqual(pair(f"AS03 - {n} - 00", other), (None,None,False))
        for marker, flag in (("iti#", "damaged_marker"), ("[iti]", "restored")):
            item, = date_lines.locate(f"@obverse\n2'. {marker} diri sze-sag11-ku5")
            self.assertTrue(item[flag])
            self.assertNotIn("umma_parallel", item)
            sample = dict(registered_sha256="hash", expressions=[item], month_markers=1)
            row, = observations(dict(evidence=[evidence(1, "girsu", details=dict(registered_sha256="hash")),
                                               evidence(2, "date_lines", details=sample)]))
            self.assertEqual(row["status"], "candidate")
            self.assertIn(flag.split("_")[0] + " month marker", dated_line(row))
            note = date_comparison.month_context("AS03 - 12d - 00", other, sample, "Ĝirsu")
            self.assertTrue(note[flag])
            self.assertTrue(note["intercalary"])
            self.assertEqual(note["compared_to_girsu"], ["BDTNS"])
        self.assertFalse(date_lines.formula("iti# sze-sag11-ku5?"))

    def test_face_component_column_and_restoration(self):
        body = ("@tablet\n@obverse\n@column 2\n4'. [iti] munu4-gu7\n"
                "@envelope\n@reverse\n2. iti ezem-{d}szul-gi\n"
                "@seal 1\n1. iti GAN2-masz\n")
        x,y = date_lines.locate(body)
        self.assertEqual((x["location"], x["atf_line"]), ("tablet obv. col. 2 4'", 4))
        self.assertTrue(x["restored"])
        self.assertEqual(y["location"], "envelope rev. 2")
        self.assertEqual((y["girsu_month"],y["umma_parallel"]), (7,10))
        self.assertNotIn("restored", y)
        self.assertEqual(list(date_lines.locate("1. [iti] x\n2. iti GAN2-masz u4 2(disz)-kam")), [])

    def test_an_explicit_month_does_not_require_a_year(self):
        sample = dict(expressions=list(date_lines.locate("@reverse\n9. iti munu4-gu7")), month_markers=1)
        compare = date_comparison.month_context
        result = compare("0000 - 11 - 28", "00.00.05.28", sample, "Ĝirsu")
        self.assertEqual(result["compared_to_girsu"], ["BDTNS"])
        self.assertEqual(compare("XXXX - 11 - 28", "00.00.05.28", sample, "Ĝirsu"), result)
        self.assertEqual(compare("0000 - 11 - 28", "Šulgi.44.05.28", sample, "Ĝirsu"), result)
        self.assertEqual(compare("0000 - 11 - 28", "00.00.05.00, 00.00.05.28", sample, "Ĝirsu"), result)
        for date in ("00.00.00.00", "00.00.05.00, 00.00.06.00", "00.00.05.00?", "00.00.14.00"):
            self.assertFalse(compare("0000 - 11 - 28", date, sample, "Ĝirsu"))
        for flags in (dict(month_markers=2),dict(year_markers=2)):
            self.assertFalse(compare("0000 - 11 - 28", "00.00.05.28", dict(sample,**flags), "Ĝirsu"))

    def test_explicit_intercalation_is_different_from_possible_omission(self):
        def result(line):
            sample = dict(expressions=list(date_lines.locate("@reverse\n4. " + line)),month_markers=1)
            return date_comparison.month_context("SH48 - 11b - 00", "Šulgi.48.11d.00 (intercalated)",
                                                 sample, "Ĝirsu")
        self.assertTrue(result("iti sze-sag11-ku5")["intercalation_check"])
        self.assertFalse(result("iti diri sze-sag11-ku5"))
        self.assertFalse(result("[iti] sze-sag11-ku5"))
        self.assertEqual(date_lines.formula(date_lines.SIMURRUM)["alternatives"],
                         ["SH25","SH32","SH44","IS03"])


class ClaimScope(TestCase):
    def test_registration_review_requires_the_exact_pair_on_one_witness(self):
        from enrichment.entry import bm_inventory_context
        note = dict(value="W_1896-0408-56-a", observed=[dict(id="WCT66096")])
        registration = dict(scheme="bm", value=note["value"], evidence_id=7, status="confirmed", scope="component")
        key = dict(registration, scheme="bm_rdf", value="WCT66096")
        def result(**change):
            return bm_inventory_context(dict(identifiers=[registration, dict(key, **change)]), note)
        self.assertEqual(result()["scope"], "component")
        self.assertEqual(result()["evidence"], [7])
        for variant in (dict(evidence_id=8), dict(scope="record"), dict(value="WCT66097"),
                        dict(status="candidate"), dict(status="asserted")):
            self.assertIsNone(result(**variant))

    def test_negative_checks_name_the_affected_key(self):
        from enrichment.display import warning_text
        self.assertIn("BDTNS 166271", warning_text("empty_catalogue_record", dict(value="166271")))
        original = dict(detail="history", value="166271")
        self.assertIn("CDLI archive", warning_text("bdtns_unconfirmed_lead", original))
        self.assertIn("cdli:1660995", warning_text("empty_locator", dict(key="cdli:1660995")))
        issue = dict(value="W_1896-0408-56-a", expected="BM 014861", observed=[dict(museum_no="14861,a")])
        self.assertIn("14861,a", warning_text("bm_link_inventory_conflict", issue))

    def test_corrected_article_byline_includes_both_authors_in_printed_order(self):
        from enrichment.display import authority
        item = dict(key="cdli:167342", title="A New Ur III Letter-Order", year="2012", issue="3",
                    citation="Di Ludovico, A., and Notizia, P., Catalogue reference, 7 pp.",
                    credit_basis=[dict(kind="order", status="asserted")])
        first = dict(source="cdli_article", status="confirmed", scope="work",
                     title=item["title"], year="2012", issue="3", names=["Palmiro Notizia", "Alessandro di Ludovico"],
                     container=["Cuneiform Digital Library Bulletin"])
        rendered = authority(dict(item, sources=[first]))
        self.assertIn("Palmiro Notizia and Alessandro di Ludovico", rendered)
        self.assertIn("2012/3, 7 pp.", rendered)
        self.assertNotIn("Di Ludovico, A.", rendered)
        for variant in (dict(issue="4"), dict(status="candidate"), dict(scope="host")):
            self.assertIn(item["citation"], authority(dict(item, sources=[{**first, **variant}])))

    def test_reciprocal_switch_weakens_only_the_named_fields_on_that_number(self):
        crossed = dict(kind="crossed_messenger_metadata", bdtns="072990",
                       date="0000 - 08 - 27", dimensions="40×27×15")
        one = evidence(1, "bdtns", details=dict(date=crossed["date"]),
                       object=dict(dimensions=crossed["dimensions"], museum_no="MLC 01050"))
        record = dict(evidence=[one, evidence(2, "reviewed", issues=[crossed])],
                      identifiers=[identifier(1, "bdtns", "072990")])
        def status():
            data = sections(record)
            return (data["document"]["date"][0]["status"], data["object"]["dimensions"][0]["status"])
        self.assertEqual(status(), ("candidate","candidate"))
        self.assertEqual(sections(record)["object"]["museum_no"][0]["status"], "asserted")
        one["data"]["details"]["date"] = "0000 - 07 - 00"
        self.assertEqual(status(), ("asserted","candidate"))
        record["identifiers"][0]["value"] = "072979"
        self.assertEqual(status(), ("asserted","asserted"))

    def test_rejected_pairing_cannot_date_the_tablet_by_its_case(self):
        raw = "Šulgi.47.10.00"
        rows = [evidence(1, "cdli", details=dict(dates_referenced=raw)),
                evidence(2, "reviewed", details=dict(disputed_case_date=[raw, "year 47"])),
                evidence(3, "oracc", details=dict(date_of_origin="AS08 - 10 - 00"))]
        fields = sections(dict(evidence=rows))["document"]
        self.assertEqual(fields["dates_referenced"][0]["status"], "candidate")
        self.assertEqual(fields["date"][0]["status"], "asserted")

    def test_distinguish_outside_measurement_from_two_identical_sizes(self):
        a, b = "BM.13052", "BM.13052.A"
        desc = dict(dimensions=dict(unit="cm", length=4.8, width=4.1), object_type="tablet in unopened case")
        member = dict(join_groups=[[dict(checked=True, number=a, envelope=False)],
                                   [dict(checked=True, number=b, envelope=True)]])
        details = {"objects":{a:desc,b:desc}, a:member, b:member}
        ids = [dict(scheme="bm", value="W_1896-0328-143", ebl_number=k) for k in (a,b)]
        row = evidence(1, "ebl", details=details, identifiers=ids)
        record = dict(evidence=[row], identifiers=[identifier(1,"ebl",k,scope="component") for k in (a,b)])
        sizes, = sections(record)["object"]["dimensions"]
        self.assertEqual(sizes["scope"], "tablet in unopened case")
        ids[1]["value"] += "-A"
        self.assertEqual({x["component"] for x in sections(record)["object"]["dimensions"]}, {a,b})
        ids[1]["value"] = ids[0]["value"]
        member["join_groups"][1][0]["checked"] = False
        self.assertEqual(len(sections(record)["object"]["dimensions"]), 2)

    def test_exact_credit_and_separate_bm_component(self):
        pid = "P120218"
        def fragment(suffix):
            return dict(source_id=pid, source="bm", status="confirmed", scope="component",
                        object=dict(museum_no="12630," + suffix, accession_no="1895,1214.242." + suffix))
        route = "W_1895-1214-242-a"
        key = dict(scheme="bm", value=route, status="asserted")
        obj = dict(museum_no="BM 012630.A")
        row = dict(source="bdtns", source_id=pid, status="confirmed", object=obj,
                   identifiers=[dict(scheme="bdtns", value="017032"), key])
        checks = Cautions()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            write(path/"bm.jsonl.gz", [fragment("a"), fragment("b")])
            write(path/"bdtns.jsonl.gz", [row])
            parts = [i for _,i in concordance.named_components(path, checks)]
            self.assertEqual(len(parts), 3)
            checks.register(dict(source_id=pid, source="concordance", details=dict(component_identifiers=parts)))
            for mark in ("BM 12630", "BM 12630A & BM 12630B", "BM 12630B"):
                write(path/"bdtns.jsonl.gz", [dict(row, object=dict(museum_no=mark))])
                self.assertEqual(len(list(concordance.named_components(path, Cautions()))), 2)
        self.assertEqual(checks.scope(row), "component")
        record = dict(row, identifiers=[dict(scheme="bdtns", value="017033")])
        self.assertEqual(checks.scope(record), "record")
        url = "http://www.britishmuseum.org/collection/object/" + route
        image = dict(kind="photo", url="https://example.org/a.jpg", credit_url=url)
        self.assertEqual(checks.resource_claim(record, image), ("confirmed", "component"))
        self.assertEqual(checks.resource_claim(record, dict(image, credit_url=url[:-2]))[1], "record")
        self.assertIsNone(credit_key(pid, url + "?view=group"))
        photo, = resources(dict(source_id=pid, evidence=[evidence(1, "bdtns", scope="component", object=obj)],
            resources=[dict(**image, data=image, evidence_id=1, source="bdtns", status="asserted",
                            scope="component", access="file")]))
        self.assertEqual(photo["component"], obj["museum_no"])

    def test_bare_museum_key_cannot_supply_a_lettered_tablet(self):
        checks = Cautions()
        pid, key = "P317653", "W_1892-0709-356"
        checks.register(dict(source_id=pid, source="bm", status="candidate", issues=[
            dict(kind="bm_accession_inventory_conflict", expected="BM 017240",
                 inventory_match=dict(museum_no="17240", bm=key))]))
        row = dict(source="bdtns", source_id=pid, status="confirmed")
        for scheme, bad, good in (("bm", key, key + "-a"), ("ebl", "BM.17240", "BM.17240.A")):
            self.assertEqual(checks.identifier(row, dict(scheme=scheme,value=bad))[1], "candidate")
            self.assertEqual(checks.identifier(row, dict(scheme=scheme,value=good))[1], "confirmed")
        for ref, status in (("BM 017240 (catalogue)", "candidate"), ("BM 017240A", "confirmed")):
            self.assertEqual(checks.locator(row, dict(reference=ref), "confirmed"), status)
        credit = "https://www.britishmuseum.org/collection/object/" + key
        photo = dict(kind="photo", url="https://example.org/a.jpg", credit_url=credit)
        self.assertEqual(checks.resource(row, photo), "candidate")
        self.assertEqual(checks.resource(row, dict(photo,credit_url=credit+"-a")), "confirmed")
        self.assertEqual(checks.inventory(row, "museum_no", "BM 17240"), "candidate")
        self.assertEqual(checks.inventory(row, "museum_no", "BM 17240,A"), "confirmed")

    def test_cast_pointer_and_image_share_only_the_reviewed_specimen(self):
        checks = Cautions()
        url = "http://collections.peabody.yale.edu/search/Record/YPM-BC-013839"
        image = dict(kind="image", url="https://example.org/cast.jpg", credit_url=url,
                     credit="NBC 10879 [Reproduction or cast].")
        link = dict(kind="photo", url=url.replace("http:", "https:"))
        row = dict(source="bdtns", source_id="P127598", status="confirmed", resources=[image,link])
        checks.register(row)
        checks.register(dict(source="yale", source_id=row["source_id"], status="candidate", scope="cast",
                             identifiers=[dict(scheme="yale_peabody", value="YPM-BC-013839")]))
        for claim in (image, link):
            self.assertEqual(checks.resource_claim(row, claim), ("candidate", "cast"))
        self.assertEqual(checks.resource_claim(row, dict(link, url=url[:-1]+"8")), ("confirmed", "record"))
        self.assertEqual(checks.resource_claim(dict(row, source_id="P289489"), link), ("confirmed", "record"))

    def test_only_the_member_itself_can_supply_the_envelope_flag(self):
        key = "KM.89015"
        me, other = dict(number=key, envelope=True, checked=True), dict(number="KM-85-10.4", checked=True)
        row = dict(source="ebl", status="confirmed", source_id="P234808",
                   identifiers=[dict(scheme="ebl", value=key)], details={key:dict(join_groups=[[me],[other]])})
        self.assertEqual(scope_of(row), "component")
        me["checked"] = False
        self.assertEqual(scope_of(row), "record")
        me.update(checked=True, envelope=False)
        other["envelope"] = True
        self.assertEqual(scope_of(row), "record")

    def test_p_edition_is_independent_of_composite_and_bibliographic_pointers(self):
        checks = Cautions()
        pid = "P111111"
        link = dict(kind="transliteration", url="http://oracc.museum.upenn.edu/epsd2/" + pid)
        local = dict(link, url="https://bdtns.cesga.es/example")
        b = dict(source="bdtns", source_id=pid, status="confirmed", resources=[link,local],
                 identifiers=[dict(scheme="bdtns", value="001234")])
        project = "epsd2/admin/ur3"
        item = dict(kind="annotated_edition", project=project, words=10,
                    url=f"https://oracc.museum.upenn.edu/{project}/{pid}")
        o = dict(source="oracc", source_id=pid, status="asserted", resources=[item])
        self.assertEqual(list(concordance.epsd_links(b, o, checks)), [])
        q = dict(item, url=item["url"].replace(pid, "Q003456"), scope="composite", project="epsd2/royal")
        for obs in ({}, dict(o, resources=[q]), dict(o, resources=[dict(item, words=0)])):
            self.assertEqual(len(list(concordance.epsd_links(b, obs, checks))), 1)
        checks.disputed_editions.add((pid, project))
        flags = list(concordance.epsd_links(b, o, checks))
        checks.register(dict(source_id=pid, source="concordance", issues=flags))
        self.assertEqual(checks.resource(b, link), "candidate")
        self.assertEqual(checks.resource(b, local), "confirmed")
        self.assertEqual(checks.resource(b, dict(link, kind="external_record")), "confirmed")
        self.assertEqual(checks.association(b), "confirmed")

    def test_chronology_screen_keeps_only_comparable_literal_parts(self):
        diff = date_comparison.different_fields
        x = "AS05 - 01 - 08"
        self.assertEqual(diff(x, "AS05 - 01 - 10", "oracc"), ["day"])
        self.assertEqual(diff(x, "Amar-Suen.05.01.00", "cdli"), [])
        self.assertEqual(diff(x, "Šulgi.13.02.00", "cdli"), ["ruler","year","month"])
        for y in ("AS06+ - 01 - 00", "AS06 - 01d - 08", "AS06 - XX - 07", "0000 - 02 - 00"):
            self.assertEqual(diff(x, y, "oracc"), [])
        for y in ("Amar-Suen.05.01.10 ?", "Amar-Suen.05.01.10 (us2 year)"):
            self.assertEqual(diff(x, y, "cdli"), [])

    def test_date_review_does_not_weaken_the_whole_edition(self):
        rows = [evidence(1, "oracc", details=dict(date_of_origin="AS05 - 01 - 10", genre="Administrative")),
                evidence(2, "bdtns", details=dict(date="AS05 - 01 - 08")),
                evidence(3, "concordance", issues=[dict(kind="edition_date_disagreement", provider="oracc",
                                                        value="AS05 - 01 - 10")])]
        doc = sections(dict(evidence=rows))["document"]
        self.assertEqual({i["value"]:i["status"] for i in doc["date"]},
                         {"AS05 - 01 - 10":"candidate", "AS05 - 01 - 08":"asserted"})
        self.assertEqual(doc["genre"][0]["status"], "asserted")

    def test_missing_inventory_does_not_invalidate_separate_designation(self):
        check = Cautions()
        row = dict(source="cdli", source_id="P100881", status="confirmed",
                   object=dict(museum_no="—", museum_no_status="unresolved"))
        for label, status in [("—", "unresolved"), ("Amherst 043", "confirmed"),
                              ("Missing designation", "unresolved"), ("AO 123?", "candidate")]:
            self.assertEqual(check.inventory(row, "museum_no", label), status)
        row["object"] = dict(museum_no="AO 0123", museum_no_status="candidate")
        self.assertEqual(check.inventory(row, "museum_no", "AO 0123"), "candidate")

    def test_carrier_mark_does_not_select_its_seal_as_the_tablet(self):
        for scope in ("seal_carrier", "inventory_range"):
            self.assertFalse(item_match(dict(field="printed_inventory", scope=scope)))
        self.assertTrue(item_match(dict(field="printed_inventory", scope="record")))
        self.assertEqual(scope_of(dict(source="american_collections",
                                       details=dict(described_part="envelope"))), "component")

    def test_shared_cdli_date_table_notes_are_separate(self):
        row = evidence(1, "cdli", details=dict(dates_referenced="Šulgi.46.12.00",
                           dates=[dict(id=67, day_remarks="intercalary?")]))
        doc = sections(dict(evidence=[row]))["document"]
        when, = doc["dates_referenced"]
        self.assertEqual(when["value"], "Šulgi.46.12.00")
        self.assertEqual(when["status"], "asserted")
        note, = doc["date_note"]
        self.assertEqual((note["scope"], note["status"]), ("CDLI date table 67", "candidate"))
        self.assertIn("Shared CDLI date table 67", fact("date_note", note))

    def test_comparison_describes_both_editions(self):
        row = evidence(3, "text_changes", url="https://cdli.earth/artifacts/131114", details=dict(
            affected=["numbered"], numbered_lines=[11,16], same_numbered_lines=False,
            same_after_removing_spaces_and_hyphens=False))
        item, = observations(dict(evidence=[row]))
        self.assertEqual(item["evidence"], [3])
        self.assertIn("11 → 16", editorial(item))
        self.assertNotIn("unchanged", editorial(item))
