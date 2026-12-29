import unittest

from enrichment.acquire import ebl, ebl_supplement


def fragment(pid, number):
    return {"externalNumbers": {"cdliNumber": pid, "bdtnsNumber": "000001"},
            "museumNumber": {"prefix": "BM", "number": number, "suffix": ""},
            "museum": "THE_BRITISH_MUSEUM", "hasPhoto": True, "length": {"value": 2.5}}


def source(number, key=None):
    return {"museum_no": number, "external_resources": [
        {"external_resource_id": 254, "external_resource_key": key}
    ] if key else []}


class EblTest(unittest.TestCase):
    def test_description_of_handwriting_is_not_a_period_reassignment(self):
        key, pid = "BM.123", "P000001"
        row = fragment(pid, "123")
        row["script"] = {"period": "Ur III"}
        for wording in ("Old Babylonian ductus", "ductus of the Old Babylonian period"):
            row["description"] = f"Tablet written in the {wording}."
            record, = ebl.evidence({key: [pid]}, {pid: source("BM 123")}, {key}, {},
                                   {key: {"status": 200, "fragment": row}})
            self.assertEqual(record["status"], "confirmed")
            self.assertEqual(record["details"][key]["script"]["period"], "Ur III")
            self.assertEqual(record["issues"][0]["described_ductus"], "Old Babylonian")
        row["script"]["period"] = "Old Babylonian"
        self.assertIsNone(ebl.ductus_warning(key, row))
        row["script"]["period"] = "Ur III"
        row["description"] = "Copied from an Old Babylonian text."
        self.assertIsNone(ebl.ductus_warning(key, row))
        row["script"] = {"period": "Lagash II"}
        row["description"] = "Envelope with clay tablet inside written in the ductus of the Ur III period."
        self.assertEqual(ebl.ductus_warning(key, row)["described_ductus"], "Ur III")
        for desc in ("Clay tablet; Third Dynasty of Ur.", "Ur III. Receipt.", "Seal. Ur III. Green nephrite."):
            note = ebl.ductus_warning(key, dict(row, description=desc))
            self.assertEqual(note["kind"], "ebl_script_context")
            self.assertNotIn("described_ductus", note)
        for desc in ("Clay tablet; Third Dynasty of Ur or Old Babylonian.",
                     "Copied from a text of the Third Dynasty of Ur.", "Ur III?"):
            self.assertIsNone(ebl.ductus_warning(key, dict(row, description=desc)))

    def test_partner_check_is_bounded_and_needs_the_other_record(self):
        first = fragment("P000001", "123")
        second = fragment("P000002", "124")
        group = [[dict(museumNumber=f["museumNumber"], isInFragmentarium=True, isChecked=True)
                  for f in (first, second)]]
        group[0].append(dict(museumNumber="KM-85-10.4", isInFragmentarium=False))
        first["joins"] = second["joins"] = group
        direct = {"BM.123": {"status":200, "fragment":first}}
        self.assertEqual(list(ebl_supplement.partner_checks(direct, {"P000001"})), [("BM.124","P000001")])
        self.assertEqual(list(ebl_supplement.partner_checks(direct, {"P000002"})), [])
        direct["BM.124"] = {"status":200, "fragment":second}
        self.assertEqual(list(ebl_supplement.partner_checks(direct, {"P000001"})), [])
        edge = ebl.joins(first, {})[0]
        ebl.check_partner(edge, "BM.123", direct, {"P000001"}, {"P000002":{"record_check":{"status":404}}})
        self.assertEqual(edge["target"], "ebl:BM.124")
        self.assertTrue(edge["partner"]["reciprocal"])
        self.assertEqual(edge["partner"]["cdli_record_status"], 404)
        outside = {"P000002": {"catalogue": {"object": {"museum_no":"BM 00124"}}}}
        ebl.check_partner(edge, "BM.123", direct, {"P000001"}, outside)
        self.assertEqual(edge["target"], "P000002")
        self.assertEqual(edge["partner"]["cdli_inventory"], "BM 00124")

    def test_confirmed_component_does_not_promote_its_foreign_keys_or_joins(self):
        pid = "P000001"
        first = fragment(pid, "123")
        first["joins"] = [[{"museumNumber": {"prefix":"BM", "number":"124"}, "isChecked":True}]]
        direct = {"BM.123": {"status":200, "fragment":first}}
        row, = ebl.evidence({"BM.123":[pid], "BM.124":[pid]}, {pid:source("BM 123 + BM 124")},
                            {"BM.123", "BM.124"}, {}, direct)
        self.assertEqual(row["status"], "confirmed")
        self.assertEqual(row["relations"][0]["status"], "asserted")
        self.assertEqual(next(i for i in row["identifiers"] if i["scheme"]=="bdtns")["status"], "asserted")

    def test_exact_and_ambiguous(self):
        rows = {"P000001": source("BM 000123"), "P000002": source("BM 000124"),
                "P000003": source("BM 124"), "P000004": source("BM 000123A")}
        result = list(ebl.evidence({}, rows, {"BM.123", "BM.124", "BM.123.A"}, {}, {}))
        self.assertEqual([x["source_id"] for x in result], ["P000001", "P000004"])
        self.assertEqual(result[0]["status"], "candidate")
        self.assertEqual(result[1]["identifiers"][0]["value"], "BM.123.A")

    def test_sourced_and_conflicting_links(self):
        pid = "P000001"
        key = "BM.123"
        row = {pid: source("BM 000123", key)}
        for external, status in [(pid, "confirmed"), ("P999999", "candidate")]:
            result = next(ebl.evidence({key: [pid]}, row, {key}, {},
                                       {key: {"status": 200, "fragment": fragment(external, "123")}}))
            self.assertEqual(result["status"], status)
            self.assertEqual(result["identifiers"][1]["value"], "000001")
            self.assertEqual(result["object"]["dimensions"], {"length": 2.5, "unit": "cm"})
            self.assertEqual(result["resources"][0]["rights"], "CC BY-NC-SA 4.0")
            self.assertEqual(bool(result.get("issues")), status == "candidate")

    def test_join_no_self_no_inferred_target(self):
        first = fragment("P000001", "123")
        first["joins"] = [[{"museumNumber": first["museumNumber"], "isChecked": True},
                            {"museumNumber": {"prefix": "BM", "number": "124"}, "isChecked": False}]]
        relations = ebl.joins(first, {"BM.123": ["P000001"]})
        self.assertEqual(len(relations), 1)
        self.assertEqual(relations[0]["target"], "ebl:BM.124")
        self.assertEqual(relations[0]["status"], "candidate")

    def test_vam_register_license_and_acquisition(self):
        row = fragment("P000001", "123")
        row.update(folios=[{"name":"VAM","number":"Fara 6135"}],
                   acquisitions=[{"date":0, "supplier":"Example", "description":"Purchase, Acc. 5"}],
                   references=[{"id":"vam1886erwerbungsbucher", "type":"DISCUSSION",
                               "notes":"Handwritten Text Recognition", "document": {
                                   "issued":{"date-parts":[[1886],[2024]]}}}])
        result = ebl.extract(row, "BM.123", {})
        self.assertEqual(result["resources"][1]["url"], "https://www.ebl.lmu.de/api/folios/VAM/Fara%206135")
        self.assertEqual(result["object"]["acquisition"][0]["register"], ["Acc. 5"])
        self.assertNotIn("date", result["object"]["acquisition"][0])
        self.assertTrue(result["publications"][0]["htr_notes"])
        self.assertEqual(result["publications"][0]["year"], "1886–2024")

    def test_explicit_physical_facts(self):
        description = "Clay tablet with six and seven lines of inscription; incomplete; partially repaired."
        self.assertEqual(ebl.physical_facts(description), {
            "material": "clay", "object_type":"tablet", "preservation":["incomplete", "partially repaired"]
        })
        self.assertEqual(ebl.line_counts(description), [6, 7])
        self.assertIsNone(ebl.line_counts("Clay tablet with 6 [and 7] lines of inscription"))

    def test_description_names_the_case_or_the_tablet(self):
        examples = {
            "Envelope written in the ductus of Ur III. Envelope of the tablet LB 0414.": "envelope",
            "Tablet in portrait format. The envelope of this tablet is LB 0270.": "tablet",
            "Clay tablet. Case of 13064. Sealed.": "tablet case",
            "Clay tablet. Fragment of case of 319.": "tablet case fragment",
            "Clay tablet. Case of 12554, in two fragments.": "tablet case fragment",
            "Tablet and envelope fragment.": "tablet and envelope fragment",
            "Clay tablet; case unopened; sealed.": "tablet, case unopened",
            "Clay tablet. Tablet in unopened case.": "tablet in unopened case",
            "Unopened case.": "unopened case",
            "Clay tablet. Not case of tablet 28712": "tablet",
            "Clay tablet. Possibly case of 13.": "tablet",
        }
        for description, kind in examples.items():
            self.assertEqual(ebl.physical_facts(description)["object_type"], kind, description)
        obj = ebl.physical_facts("Clay tablet. Case of 012345.")
        self.assertEqual(obj["object_remarks"], "Case of 012345")
        self.assertNotIn("object_remarks", ebl.physical_facts("Clay tablet. Case of 012345.B."))
        self.assertNotIn("object_remarks", ebl.physical_facts("Clay tablet. Case of 012345?"))

    def test_rejected_pairing_qualifies_only_the_supplement_assignment(self):
        pid, key = "P315592", "BM.12544.A"
        row = fragment(None, "12544")
        row["museumNumber"]["suffix"] = "A"
        row["externalNumbers"] = {"bmIdNumber": "W_1895-1214-156-a"}
        leads = [dict(source="bdtns", status="asserted", object=dict(museum_no="BM 012544+A"),
                      identifiers=[dict(scheme="bdtns", value="000001"),
                                   dict(scheme="bm", value="W_1895-1214-156-a")])]

        def result(description):
            row["description"] = description
            return ebl_supplement.observation(pid, key, leads, dict(fragment=row, status=200),
                                              {key}, {}, {})

        for reading in ("Case, not of 12544", "Case of 12543"):
            record = result("Clay tablet. " + reading + ". Sealed.")
            self.assertEqual(record["status"], "candidate")
            self.assertEqual(record["issues"][0]["reading"], reading)
            self.assertEqual({i["scheme"] for i in record["issues"][1:]}, {"ebl", "bm"})
            self.assertNotIn("relations", record)
        self.assertEqual(result("Clay tablet. Case of 12544.")["status"], "asserted")
        row["externalNumbers"]["cdliNumber"] = pid
        record = result("Clay tablet. Case, not of 12544.")
        self.assertEqual(record["status"], "confirmed")
        self.assertEqual([i["kind"] for i in record["issues"]], ["ebl_case_reference"])

    def test_no_text_or_notes(self):
        row = fragment("P000001", "123")
        row.update(atf="@obverse\n1. restricted\n#tr.en: restricted", notes={"text": "restricted"},
                   description="restricted")
        result = ebl.extract(row, "BM.123", {})
        self.assertNotIn("restricted", str(result))
        self.assertEqual(result["details"]["faces_in_atf"], ["obverse"])
        self.assertEqual([r["kind"] for r in result["resources"]], ["photo", "transliteration", "translation"])
