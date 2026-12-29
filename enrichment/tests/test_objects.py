from copy import deepcopy
import json
import unittest

from enrichment.objects import sections


def evidence(eid, source, status="confirmed", scope="record", **data):
    return dict(id=eid, source=source, scope=scope, status=status, data=data)


def identifier(eid, scheme, value, url=None, status="asserted", scope="record", **more):
    return dict(evidence_id=eid, scheme=scheme, value=value, url=url, status=status, scope=scope, **more)


class ObjectSections(unittest.TestCase):
    def test_factgrid_qualification_does_not_change_the_source_assertion(self):
        place = "Girsu (mod. Tello)"
        records = [evidence(1, "cdli", object=dict(provenience=place, is_provenience_uncertain=True)),
                   evidence(2, "factgrid", object=dict(provenience=place),
                            details=dict(entity_ids=dict(P695=["Q389832"])))]
        asserted, proposal = sections(dict(evidence=records))["object"]["provenience"]
        self.assertEqual((asserted["status"], asserted["evidence"]), ("asserted", [2]))
        self.assertIn("FactGrid", asserted["qualification"])
        self.assertEqual(proposal, dict(value=place, status="candidate", evidence=[1]))
        records[0]["data"]["object"].pop("is_provenience_uncertain")
        same, = sections(dict(evidence=records))["object"]["provenience"]
        self.assertEqual(same, dict(value=place, status="asserted", evidence=[1, 2]))

    def test_hlc_named_axes_and_separate_case_length(self):
        circular = "2 3/4 × 1 × 1/2 in"
        pair = "tablet 1 3/4 × 1 1/2 × 1/2 in, case 2 1/4 in"
        records = [evidence(1, "american_haverford", object=dict(dimensions=circular),
                            details=dict(register=[dict(number="37", dimensions=circular,
                                physical_notes="circular, diameter, center thickness, edge thickness")])),
                   evidence(2, "american_haverford", object=dict(dimensions=pair))]
        fields = sections(dict(evidence=records))["object"]["dimensions"]
        sizes = {v.get("component"): v["value"] for v in fields}
        self.assertEqual(sizes["case"], "length 2 1/4 in")
        self.assertEqual(sizes["tablet"], "1 3/4 × 1 1/2 × 1/2 in")
        self.assertEqual(sizes[None], "diameter 2 3/4 in, centre thickness 1 in, edge thickness 1/2 in")

    def test_disputed_axis_preserves_the_other_readings_and_units(self):
        raw = dict(height="9.0", width="160.0", thickness="26.0", unit="mm")
        issue = dict(source="cdli", museum_no="BM 093833", original=raw,
                     status="candidate", disputed_axis="height")
        records = [evidence(1, "cdli", object=dict(museum_no="BM 093833", dimensions=raw)),
                   evidence(2, "history", scope="historical", object=dict(museum_no="BM 093833",
                            dimensions=dict(height="9", width="160", thickness="26"))),
                   evidence(3, "measurement_audit", scope="cross_check", details=dict(readings=[issue]))]
        fields = sections(dict(evidence=records))["object"]["dimensions"]
        self.assertEqual({v["value"] for v in fields if v["status"] == "candidate"},
                         {"height 9.0 mm", "height 9 (unit unstated)"})
        self.assertEqual({v["value"] for v in fields if v["status"] == "asserted"},
                         {"width 160.0 mm, thickness 26.0 mm", "width 160, thickness 26 (unit unstated)"})
        records[1]["data"]["object"]["museum_no"] = "BM 093834"
        fields = sections(dict(evidence=records))["object"]["dimensions"]
        self.assertEqual(sum(v["status"] == "candidate" for v in fields), 1)

    def test_bm_case_reference_preserves_the_controlled_type(self):
        row = evidence(1, "bm", object=dict(museum_no="13000,a", object_type=["tablet"]),
                       details=dict(inventory_references=[
                           dict(field="PX_physical_description", kind="case_of", museum_no="13000")]))
        obj = sections(dict(evidence=[row]))["object"]
        self.assertEqual({i["value"] for i in obj["artifact_type"]}, {"tablet", "tablet case"})
        note, = obj["object_note"]
        self.assertEqual((note["value"], note["component"], note["scope"], note["status"]),
                         ("Case of 13000", "13000,a", "component", "asserted"))
        self.assertTrue(note["historical"])
        row["data"]["object"]["museum_no"] = "13001,a"
        self.assertEqual(sections(dict(evidence=[row]))["object"]["object_note"][0]["status"], "candidate")
        row["data"]["details"]["inventory_references"][0]["kind"] = "rejected_envelope"
        self.assertNotIn("object_note", sections(dict(evidence=[row]))["object"])

    def test_louvre_display_status_and_unassigned_axes(self):
        row = evidence(1, "louvre", scope="component", url="https://collections.louvre.fr/ark:/53355/cl010124557",
                       object=dict(museum_no="AO 27549 A", current_location="non exposé", held_by="Louvre",
                                   dimensions=[dict(type="Hauteur", value=n, unit="cm") for n in ("4,9", "3,7")]))
        obj = sections(dict(evidence=[row]))["object"]
        self.assertNotIn("location", obj)
        self.assertEqual(obj["display_status"][0]["value"], "non exposé")
        self.assertEqual(obj["held_by"][0]["value"], "Louvre")
        size, = obj["dimensions"]
        self.assertEqual(size["status"], "candidate")
        self.assertEqual(size["scope"], "combined report")
        self.assertIn("cl010124557", size["component"])
        self.assertNotIn("mm", size)
        row["data"]["object"]["current_location"] = "Lyon (France), Musée des Beaux-Arts, salle d'exposition"
        obj = sections(dict(evidence=[row]))["object"]
        self.assertNotIn("display_status", obj)
        self.assertTrue(obj["location"][0]["value"].startswith("Lyon"))

    def test_delaporte_carrier_date_and_inventory(self):
        rows = [evidence(1, "yale_delaporte", details=dict(role="seal record", entry_inventory="AO 4627",
                                                          carrier="envelope", entry_date="Doungi x + 45")),
                evidence(2, "yale_delaporte", details=dict(role="physical seal", entry_date="Doungi"))]
        dates = sections(dict(evidence=rows))["document"]["date"]
        self.assertEqual(dates[0]["scope"], "historical")
        self.assertEqual(dates[1]["scope"], "seal_carrier")
        self.assertEqual(dates[1]["component"], "AO 4627")
        self.assertTrue(dates[1]["historical"])

    def test_malformed_bdtns_measurements_retain_source_spelling(self):
        def result(text):
            row = evidence(1, "bdtns", object=dict(dimensions=text))
            return sections(dict(evidence=[row]))["object"]

        obj = result("Edinburgh 04")
        self.assertNotIn("dimensions", obj)
        self.assertIn("Edinburgh 04", obj["object_note"][0]["value"])
        self.assertEqual(obj["object_note"][0]["status"], "unresolved")
        for value in ("48×40×l9", "49×27×I6", "174×172×XX", "160××", "48×51×30+35×X×18"):
            size, = result(value)["dimensions"]
            self.assertEqual(size["status"], "candidate")
            self.assertEqual(size["value"], value + " (unit unstated)")
            self.assertNotIn("mm", size)
        for value in ("54", "48×40×19", "diametro 5,9; spessore 2,6"):
            self.assertEqual(result(value)["dimensions"][0]["status"], "asserted")

    def test_named_and_unassigned_bdtns_measurements(self):
        for raw, parts in (
            ("47×37 (tabl.); 51×45×26 (env.)", ["tablet", "envelope"]),
            ("54×47×21 (tab); 48×52×10 (env. frag.)", ["tablet", "envelope fragment"]),
            ("tab.: 40×36×17 env.: 53×46×30", ["tablet", "envelope"]),
            ("35×33×14: tab.; 46×40×25", ["tablet", "part not specified"]),
            ("3,5×3,1×1,7 / (case) 3,9×4×2,5", ["part not specified", "case"]),
            ("32×31×18, 44×48×31", [None]),
        ):
            row = evidence(1, "bdtns", object=dict(dimensions=raw))
            sizes = sections(dict(evidence=[row]))["object"]["dimensions"]
            self.assertEqual([x.get("component") for x in sizes], parts)
            self.assertTrue(all("mm" not in x and x["value"].endswith("(unit unstated)") for x in sizes))

    def test_ebl_envelope_with_the_counterpart_number_as_accession(self):
        key, other = "KM.89015", "KM-85-10.4"
        group = [[dict(number=key, checked=True, envelope=True)],
                 [dict(number=other, checked=True, envelope=False)]]
        record = dict(evidence=[
            evidence(1, "ebl", object=dict(museum_no=key, accession_no=other,
                     dimensions=dict(length=4.7, width=3.7, unit="cm")), details={key: dict(join_groups=group)}),
            evidence(2, "american_collections", object=dict(artifact_type="sealed and inscribed envelope"),
                     details=dict(described_part="envelope"), resources=[dict(locator="KM 89015")]),
        ], identifiers=[identifier(1, "ebl", key)])
        original = deepcopy(record)
        obj = sections(record)["object"]
        self.assertEqual(record, original)
        self.assertEqual(obj["museum_no"][0]["component"], key)
        self.assertEqual(obj["accession_no"][0]["component"], other)
        self.assertEqual(obj["artifact_type"][1]["component"], "KM 89015 envelope")
        self.assertEqual(obj["dimensions"][0]["status"], "candidate")
        self.assertNotIn("mm", obj["dimensions"][0])
        group[0][0]["checked"] = False
        self.assertEqual(sections(record)["object"]["dimensions"][0]["mm"], [47, 37])

    def test_generic_search_terms_do_not_override_a_specific_ebl_description(self):
        key = "LB.270"
        record = dict(evidence=[
            evidence(1, "ebl_search", object=dict(museum_no=key, object_type="tablet")),
            evidence(2, "ebl", object=dict(museum_no=key, object_type="envelope")),
            evidence(3, "ebl_search", object=dict(museum_no="LB.414", object_type="tablet"))],
            identifiers=[identifier(1, "ebl", key), identifier(2, "ebl", key), identifier(3, "ebl", "LB.414")])
        types = sections(record)["object"]["artifact_type"]
        self.assertEqual([(t["value"], t["evidence"]) for t in types], [("envelope", [2]), ("tablet", [3])])
        record["identifiers"][1]["status"] = "candidate"
        self.assertEqual(sections(record)["object"]["artifact_type"][0]["evidence"], [1, 3])

    def test_hamburg_does_not_transfer_an_envelope_size_to_the_tablet(self):
        samples = [dict(sample="1920.107.a", component="tablet", sum_clay_wt_percent="46.3"),
                   dict(sample="1920.107.b", component="envelope", sum_clay_wt_percent="47.6")]
        record = dict(evidence=[
            evidence(1, "mkgh", object=dict(museum_no="1920.107.a", dimensions="Gesamt: Höhe: 3,9 cm"),
                     details=dict(component="tablet", production="um 2100-2000 v. Chr.,   \n\n  Irak")),
            evidence(2, "mkgh", object=dict(museum_no="1920.107.b", dimensions="Gesamt: Höhe: 4,3 cm"),
                     details=dict(component="envelope")),
            evidence(3, "glyptic_material", scope="component measurements",
                     details=dict(samples=samples, method="X-ray diffraction", measured_quantity="Clay minerals")),
        ], identifiers=[identifier(2, "mkgh", "dc00125261", "https://example.org/1920.107.b")])
        obj = sections(record)["object"]
        parts = ["1920.107.a tablet", "1920.107.b envelope"]
        for field in ("material_analysis", "dimensions"):
            self.assertEqual([x["component"] for x in obj[field]], parts)
        self.assertIn("46.3%", obj["material_analysis"][0]["value"])
        self.assertEqual(obj["production_place"][0]["value"], "Irak")
        self.assertEqual(obj["museum_record"][0]["component"], parts[1])
        single = evidence(4, "mkgh", object=dict(museum_no="1898.135", dimensions="Gesamt: Höhe: 4 cm"),
                          details=dict(component="envelope"))
        self.assertNotIn("component", sections(dict(evidence=[single]))["object"]["dimensions"][0])

    def test_two_institutions_and_one_unassigned_measurement(self):
        record = dict(evidence=[evidence(1, "edition_sumerisch", object=dict(dimensions="4 × 3,5 cm"),
            details=dict(measurement_scope="part not specified", parts=[
                dict(collection="Genève", inventory="MAH 16278", part="tablet"),
                dict(collection="İstanbul", inventory="L 866", part="envelope", sealed=True)]))])
        obj = sections(record)["object"]
        self.assertEqual([x["component"] for x in obj["collection"]], ["tablet", "envelope"])
        self.assertEqual(obj["seal_information"][0]["component"], "envelope")
        self.assertEqual(obj["dimensions"][0]["component"], "part not specified")

    def test_separate_dates_and_qualified_dating_proposals(self):
        record = dict(evidence=[
            evidence(1, "relations_such", details=dict(
                citations=[dict(date="Š 42 / xi² -")], components=[
                    dict(component="tablet", date="Š 42 / xi² -"),
                    dict(component="envelope", date="Š 44 / -")])),
            evidence(2, "glyptic_marks", details=dict(date_as_published="Šulgi 46 or Amar-Suen 3",
                                                     dating_status="candidate")),
            evidence(3, "american_hoffman", details=dict(historical_group="fragments")),
        ])
        dates = sections(record)["document"]["date"]
        self.assertEqual(len(dates), 3)
        self.assertEqual([x.get("component") for x in dates], ["tablet", "envelope", None])
        self.assertEqual(dates[-1]["status"], "candidate")

    def test_attributed_collection_claims(self):
        record = dict(evidence=[
            evidence(1, "cdli", object=dict(collection=["National Postal Museum, Ottawa, Ontario, Canada"])),
            evidence(2, "europe_yoshida", scope="collection", issues=[dict(kind="collection_review")],
                     details=dict(reported_collection_2008="K. Yoshida, Hiroshima")),
            evidence(3, "bdtns", object=dict(collection="Unknown, Unknown, Unknown")),
            evidence(4, "leiden", scope="collection", details=dict(repository="Leiden University Libraries",
                                                                   since="2024-02")),
        ])
        obj = sections(record)["object"]
        self.assertEqual([x["status"] for x in obj["collection"]], ["asserted", "candidate", "unresolved"])
        self.assertEqual(obj["collection"][0]["scope"], "2008 survey")
        self.assertTrue(obj["collection"][0]["historical"])
        self.assertEqual(obj["collection_context"][0]["scope"], "collection")
        self.assertNotIn("held_by", obj)

    def test_collection_review_includes_historical_reading(self):
        record = dict(evidence=[
            evidence(1, "history", object=dict(collection="private: Yoshida, Hiroshima, Japan")),
            evidence(2, "europe_yoshida", issues=[dict(kind="collection_review")])])
        self.assertEqual(sections(record)["object"]["collection"][0]["status"], "candidate")

    def test_titles_are_distinct_from_media_and_inscriptions(self):
        record = dict(evidence=[
            evidence(1, "louvre", object=dict(type="Fragment de plat au lion",
                     description="Décor : inscription\r\nPrécision sur l'objet : Fragment",
                     inscriptions="Inscription : example"),
                     details=dict(index=dict(denomination=[dict(value="fragment"), dict(value="vase")]))),
            evidence(2, "sketchfab", details=dict(model_title="Model title")),
        ])
        obj = sections(record)["object"]
        self.assertEqual([x["value"] for x in obj["catalogue_title"]], ["Fragment de plat au lion"])
        self.assertEqual([x["value"] for x in obj["artifact_type"]], ["fragment", "vase"])
        self.assertNotIn("description", obj)

    def test_inventory_roles_and_date_variants(self):
        record = dict(evidence=[
            evidence(7, "cdli", object=dict(museum_no="AO 27506", material=[dict(value="clay")]),
                     details=dict(dates_referenced="Amar-Suen.08.06.00", languages=[dict(value="Sumerian")])),
            evidence(3, "bdtns", object=dict(museum_no="AO 27506", accession_no="AOTc 311"),
                     details=dict(date="AS08+ - 06 - 00", seal="N")),
            evidence(8, "louvre", object=dict(material="Matériau : argile\nTechnique : moulage",
                     acquisition=[dict(mode="partage après fouilles", dates=[])],
                     date_created=[dict(text="Ur III : Amar-sin", startYear=-2046, endYear=-2038)]),
                     details=dict(numbers=[dict(type="N° de fouille", value="AOTc 311")])),
            evidence(2, "relations_ast_bdtns", scope="historical",
                     details=dict(entries=[dict(date="AS08 - 06 - 00", status="asserted")])),
        ])
        original = deepcopy(record)
        result = sections(record)
        self.assertEqual(original, record)
        self.assertEqual(result, json.loads(json.dumps(sections(record))))
        obj, doc = result["object"], result["document"]
        self.assertEqual(obj["museum_no"], [dict(evidence=[3, 7], value="AO 27506", status="asserted")])
        self.assertEqual(obj["excavation_no"][0]["evidence"], [8])
        self.assertEqual(obj["accession_no"][0]["evidence"], [3])
        self.assertEqual(obj["technique"][0]["value"], "moulage")
        self.assertEqual(obj["acquisition"][0]["value"], "partage après fouilles")
        self.assertEqual(doc["dates_referenced"][0]["value"], "Amar-Suen.08.06.00")
        self.assertEqual(doc["language"][0]["value"], "Sumerian")
        self.assertEqual([x["value"] for x in doc["date"]],
                         ["Ur III : Amar-sin, -2046 to -2038", "AS08+ - 06 - 00", "AS08 - 06 - 00"])
        self.assertEqual(doc["date"][-1]["scope"], "historical")

    def test_unknowns_and_downgraded_alias(self):
        record = dict(evidence=[
            evidence(1, "cdli", object=dict(museum_no="AO 03163", period="Ur III", is_period_uncertain=True),
                     details=dict(dates_referenced="00.00.00.00")),
            evidence(2, "oracc", object=dict(museum_no="CBL --- (=Berens 14)")),
            evidence(3, "louvre", object=dict(museum_no="AO 3463")),
        ], aliases=[dict(evidence_id=1, field="museum_no", value="AO 03163", status="candidate")])
        result = sections(record)
        self.assertEqual([(i["value"], i["status"]) for i in result["object"]["museum_no"]], [
            ("AO 3463", "asserted"), ("AO 03163", "candidate"), ("CBL --- (=Berens 14)", "unresolved")])
        self.assertEqual(result["document"]["period"][0]["status"], "candidate")
        self.assertEqual(result["document"]["dates_referenced"][0]["status"], "unresolved")

    def test_units_and_order(self):
        result = sections(dict(evidence=[
            evidence(1, "cdli", object=dict(dimensions=dict(width="37.0", height="44.0", unit="mm"))),
            evidence(2, "bdtns", object=dict(dimensions="44×37")),
            evidence(3, "bm", object=dict(dimensions=dict(length=["3.75in"], width=["6.50in"]))),
            evidence(4, "louvre", object=dict(dimensions=[
                dict(type="Largeur", value="3,7", unit="cm"),
                dict(type="Hauteur", value="4,3", unit="cm", displayDimension="4,3 cm")])),
            evidence(5, "cdli", object=dict(dimensions="3 × 5 cm", dimensions_status="candidate")),
        ]))
        sizes = {i["evidence"][0]: i for i in result["object"]["dimensions"]}
        self.assertEqual(sizes[1]["mm"], [44, 37])
        self.assertEqual(sizes[1]["value"], "height 44.0 mm, width 37.0 mm")
        self.assertEqual(sizes[2]["value"], "44×37 (unit unstated)")
        self.assertNotIn("mm", sizes[2])
        self.assertEqual(sizes[3]["scope"], "historical")
        self.assertEqual(sizes[3]["mm"], [95.25, 165.1])
        self.assertEqual(sizes[4]["value"], "Largeur 3,7 cm, Hauteur 4,3 cm")
        self.assertEqual(sizes[4]["mm"], [37, 43])
        self.assertNotIn("mm", sizes[5])

    def test_candidate_component_takes_precedence_over_whole_url(self):
        url = "https://collections.louvre.fr/ark:/53355/cl010124557"
        axes = [dict(type="Hauteur", value=n, unit="cm") for n in ("4,9", "3,7")]
        result = sections(dict(evidence=[
            evidence(1, "cdli", object=dict(museum_no="AO 27549")),
            evidence(2, "louvre", "candidate", "component", object=dict(museum_no="AO 27549 A", dimensions=axes)),
        ], identifiers=[
            identifier(1, "louvre", "cl010124557", url),
            identifier(2, "louvre", "cl010124557", url),
            identifier(1, "bm", "W_1", "https://www.britishmuseum.org/collection/object/W_1",
                       url_basis="scheme_route")]))
        obj = result["object"]
        self.assertEqual(obj["museum_record"], [dict(value=url, status="candidate", evidence=[2],
                                                      scope="component", component="AO 27549 A")])
        self.assertEqual(obj["dimensions"][0]["value"], "Hauteur 4,9 cm, Hauteur 3,7 cm")
        self.assertNotIn("mm", obj["dimensions"][0])

    def test_model_and_impression_sizes_are_separate(self):
        record = dict(evidence=[
            evidence(1, "heicubeda", object=dict(dimensions=dict(bounding_box_cm=[3.4, 4.1, 1.5]))),
            evidence(2, "yale_seals", details=dict(impression_height_mm="about 26")),
            evidence(3, "glyptic_marks", details=dict(seal_legend_dimensions="2.1 × 1.6 cm")),
        ])
        obj = sections(record)["object"]
        self.assertNotIn("dimensions", obj)
        self.assertEqual(obj["model_dimensions"][0]["value"], "bounding box 3.4 × 4.1 × 1.5 cm")
        self.assertEqual([i["value"] for i in obj["impression_dimensions"]],
                         ["Legend 2.1 × 1.6 cm", "Height about 26 mm"])

    def test_do_not_offer_redirect_to_search_page(self):
        url = "https://isac-idb.uchicago.edu/id/3e25472a-9bc5-4d1f-9fca-810711f17170"
        result = sections(dict(evidence=[
            evidence(1, "cdli"),
            evidence(2, "american_isac", "unresolved", url=url, issues=[dict(kind="redirect")]),
        ], identifiers=[identifier(1, "isac_uuid", url.rsplit("/", 1)[1], url)]))
        self.assertNotIn("museum_record", result["object"])

    def test_component_registers(self):
        record = dict(evidence=[evidence(1, "american_isac", details=dict(components=[
            dict(status="confirmed", object=dict(museum_no="A31741", dimensions="90 x 78 x 30 mm"),
                 details=dict(legacy_tablet_register=dict(Sealed="0", Provenience="Umma"))),
            dict(status="candidate", object=dict(museum_no="A31742A", dimensions="67 x 43 x 23 mm")),
        ]))])
        obj = sections(record)["object"]
        self.assertEqual([(i["component"], i["status"]) for i in obj["dimensions"]],
                         [("A31741", "asserted"), ("A31742A", "candidate")])
        self.assertTrue(obj["provenience"][0]["historical"])
        self.assertEqual(obj["seal_code"][0]["value"], "0")
        self.assertEqual(obj["seal_code"][0]["component"], "A31741")

    def test_tablet_and_case_are_distinct(self):
        record = dict(evidence=[evidence(1, "american_hss4",
            object=dict(acquisition=dict(method="purchase", year="1899", scope="published museum nos. 1379–1868",
                                         url="https://example.org/scan")),
            details=dict(unit_note="Probably cm, column unlabeled", register=[
                dict(component="case", museum_number="1733", size="4.2 × 3.9 × 2.9"),
                dict(component="inner tablet", museum_number="1733A", size="3.2 × 2.9 × 1.5")]))])
        obj = sections(record)["object"]
        self.assertEqual([i["component"] for i in obj["dimensions"]], ["case", "inner tablet"])
        self.assertTrue(all(i["historical"] and "mm" not in i for i in obj["dimensions"]))
        self.assertNotIn("acquisition", obj)
        self.assertEqual(obj["acquisition_context"][0]["value"], "purchase, 1899")
        self.assertEqual(obj["acquisition_context"][0]["scope"], "published museum nos. 1379–1868")

    def test_ebl_subrecords_respect_identification_and_calendar_flags(self):
        key = "BM.12401"
        details = dict(objects={key: dict(museum_no=key), "BM.21145": dict(museum_no="BM.21145")})
        details[key] = dict(date=dict(king=dict(orderGlobal=58), year=dict(value="8"),
                                       month=dict(value="6", isIntercalary=True, isBroken=True)))
        record = dict(evidence=[evidence(5, "ebl", details=details)],
                      identifiers=[identifier(5, "ebl", key, status="candidate", scope="component")])
        result = sections(record)
        self.assertEqual(result["object"]["museum_no"], [dict(value=key, component=key, scope="component",
                                                             status="candidate", evidence=[5])])
        date, = result["document"]["date"]
        self.assertEqual(date["value"], "year 8, month 6 intercalary broken")
        self.assertEqual(date["status"], "candidate")
        record["identifiers"][0]["scope"] = "record"
        mark, = sections(record)["object"]["museum_no"]
        self.assertEqual(mark["scope"], "eBL " + key)
        self.assertNotIn("component", mark)

    def test_disputed_inventory_and_disputed_fragment_are_distinct(self):
        key = "LB.2779"
        record = dict(evidence=[evidence(3, "ebl", object=dict(
            museum_no=key, accession_no="LB.3511", dimensions="15.5 × 1.28 × 3.2 cm"))],
            aliases=[dict(evidence_id=3, field="museum_no", value=key, status="candidate")],
            identifiers=[identifier(3, "ebl", key, status="confirmed")])
        obj = sections(record)["object"]
        self.assertEqual(obj["museum_no"][0]["status"], "candidate")
        self.assertEqual(obj["dimensions"][0]["scope"], "eBL LB.2779")
        self.assertEqual(obj["dimensions"][0]["status"], "asserted")
        record["identifiers"][0]["status"] = "candidate"
        size = sections(record)["object"]["dimensions"][0]
        self.assertEqual(size["status"], "candidate")
        self.assertNotIn("mm", size)

    def test_campaign_context_does_not_date_an_individual_object(self):
        record = dict(evidence=[
            evidence(1, "relations_dossiers", details=dict(occurrences=[dict(collection_history=dict(
                kind="excavation_campaign", year_as_printed="1898–1900", inventory_group="L. 7603–8103",
                status="candidate", scope="dossier group"))])),
            evidence(2, "istanbul_suter", scope="seal_impression",
                     details=dict(attribution_status="candidate", seal_owner="Lu-Dumuzi", study_assignment="S2?"))
        ])
        result = sections(record)
        context = result["object"]["excavation_context"][0]
        self.assertEqual((context["scope"], context["status"]), ("dossier group", "candidate"))
        self.assertNotIn("date_discovered", result["object"])
        self.assertNotIn("date", result["document"])
        self.assertEqual(result["document"]["seal_owner"][0]["status"], "candidate")

    def test_rejected_messenger_date_preserves_general_genre(self):
        record = dict(evidence=[
            evidence(1, "bdtns_remarks", issues=[dict(kind="remark_rejected_description",
                                                    rejected_genre="messenger text", rejected_date="AS02.01")]),
            evidence(2, "bdtns", details=dict(genre="Messenger text", date="AS02 - 01 - 00")),
            evidence(3, "oracc", details=dict(genre="Administrative", subgenre="messenger text")),
            evidence(4, "history", scope="historical", details=dict(date_of_origin="Amar-Suen.02.01.00")),
        ])
        doc = sections(record)["document"]
        self.assertEqual([(i["value"], i["status"]) for i in doc["genre"]],
                         [("Administrative", "asserted"), ("Messenger text", "candidate")])
        self.assertEqual(doc["subgenre"][0]["status"], "candidate")
        self.assertEqual([x["status"] for x in doc["date"]], ["candidate", "candidate"])

    def test_conflicting_photo_reading_has_its_own_evidence(self):
        record = dict(evidence=[
            evidence(1, "bdtns_remarks", issues=[dict(kind="remark_genre_conflict",
                as_catalogued="four-column Sumerian incantation", photo_reading="Ur III administrative text")]),
            evidence(2, "cdli", details=dict(genres=[dict(value="Prayer")])),
            evidence(3, "factgrid", object=dict(genre="Prayer")),
        ])
        alternative, catalogue = sections(record)["document"]["genre"]
        self.assertEqual(alternative, dict(value="Ur III administrative text", status="asserted",
                                           scope="BDTNS photo reading", evidence=[1]))
        self.assertEqual(catalogue, dict(value="Prayer", status="candidate", evidence=[2, 3]))

    def test_provenience_correction_includes_historical_echoes(self):
        record = dict(evidence=[
            evidence(1, "bdtns_remarks", issues=[dict(kind="remark_provenience_conflict",
                                                      rejected="6Girsu", corrected="Umma")]),
            evidence(2, "bdtns", object=dict(provenience="Umma")),
            evidence(3, "cdli", object=dict(provenience="Girsu (mod. Tello)")),
            evidence(4, "history", scope="historical", object=dict(provenience="Girsu (mod. Tello)")),
            evidence(5, "relations_ast_cdli", scope="historical",
                     details=dict(entries=[dict(provenience="Girsu", status="asserted")])),
        ])
        places = sections(record)["object"]["provenience"]
        self.assertEqual([(i["value"], i["status"]) for i in places],
                         [("Umma", "asserted"), ("Girsu (mod. Tello)", "candidate"), ("Girsu", "candidate")])

    def test_retired_record_and_composite(self):
        result = sections(dict(evidence=[evidence(1, "cdli", "asserted", "historical",
            details=dict(direct_check=dict(target="P111056", object=dict(museum_no="destination"))))]))
        self.assertFalse(result["object"])
        self.assertEqual(result["document"]["retirement"][0]["value"], "CDLI redirects to P111056")
        result = sections(dict(evidence=[evidence(2, "cdli", identifiers=[dict(scheme="cdli_seal")],
            designation="seal (composite)", object=dict(material=[dict(value="stone", uncertain=True)]))]))
        self.assertEqual(result["document"]["record_type"][0]["value"], "Composite seal")
        self.assertEqual(result["object"]["material"][0]["status"], "candidate")

    def test_month_ten_and_unknown_dates(self):
        record = dict(evidence=[
            evidence(1, "paris_notizia", details=dict(date_observations=[dict(notation="-/x/-")])),
            evidence(2, "bdtns", details=dict(date="XXXX - 00 - 00")),
            evidence(3, "american_isac", details=dict(legacy_tablet_register=dict(Reign="damaged", Day="omitted"))),
        ])
        dates = sections(record)["document"]["date"]
        self.assertEqual([x["status"] for x in dates], ["asserted", "unresolved", "unresolved"])
        self.assertEqual(dates[0]["value"], "-/x/-")

    def test_conflicting_negative_seal_codes_and_copy_note(self):
        result = sections(dict(evidence=[
            evidence(1, "cdli", object=dict(seal_information="unsealed")),
            evidence(2, "bdtns", details=dict(seal="N")),
            evidence(3, "glyptic_flags", issues=[dict(kind="unsealed_with_other_evidence"),
                                                 dict(kind="seal_code_n_with_other_evidence")]),
            evidence(4, "relations", details=dict(
                join_statements=[dict(evidence="joined", status="asserted")],
                documentary_markers=[dict(evidence="copy", counterpart="unresolved")]))
        ]))
        self.assertEqual(result["object"]["seal_information"][0]["status"], "candidate")
        self.assertEqual(result["object"]["seal_code"][0]["status"], "candidate")
        self.assertEqual(result["object"]["join_note"][0]["value"], "joined")
        self.assertEqual(result["document"]["copy_note"][0]["status"], "unresolved")
