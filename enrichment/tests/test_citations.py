import copy
import unittest

from enrichment.citations import citations, locator


class Works:
    def canonical(self, key):
        return {"bdtns:B000633": "cdli:16269"}.get(key, key)

    def is_unpublished(self, key):
        return key == "bdtns:B000991"


def publication(index, **fields):
    row = dict(id=index, evidence_id=index, position=0, source="cdli",
               scope="record", type="primary", status="asserted",
               work_key="cdli:16269", key_status="asserted", citation_class="reference",
               designation="DAS", reference="311", url=None, data={})
    return {**row, **fields}


def record(*rows, details=None, resources=()):
    return dict(publications=list(rows), resources=list(resources), evidence=[
        dict(id=eid, data={"details": details or {}})
        for eid in sorted({row["evidence_id"] for row in rows})
    ])


class CitationsTest(unittest.TestCase):
    def test_museum_locator_belongs_to_object_not_page(self):
        data = record(publication(1, source="british_review", work_key="bm:bibliography:8330",
                                   designation="Sigrist M et al 2006a", reference=None,
                                   scope="component", type="citation"),
                      publication(2, source="cdli", work_key="cdli:1660857", designation="CBT 3",
                                   reference=None, data={"reference": ","}))
        data["evidence"][0]["data"].update(
            object=dict(museum_no="27802,a", accession_no="1898,0711.67.a"),
            identifiers=[dict(scheme="bm_rdf", value="WCT182895")])
        case, other = citations(data, Works())
        self.assertEqual(case["museum_locator"], dict(
            museum_no="BM 27802,a", accession_no="1898,0711.67.a", bm_rdf="WCT182895"))
        self.assertNotIn("reference", case)
        self.assertNotIn("museum_locator", other)
        self.assertNotIn("reference", other)
        self.assertEqual(other["source_reference"], ",")
        self.assertEqual(other["locator_status"], "no locator supplied")

    def test_primary_variants_and_scope(self):
        data = record(
            publication(1),
            publication(2, source="oracc", designation="DAS 311", data={"series": "DAS"}),
            publication(3, source="history", scope="historical", designation="DAS 311",
                        data={"series": "DAS", "source_field": "primary_publication"}),
            publication(4, status="candidate"),
            publication(5, reference="0311"),
        )
        original = copy.deepcopy(data)
        first, historical, disputed, padded = citations(data, Works())
        self.assertEqual(data, original)
        self.assertEqual(first["citation_ids"], [1, 2])
        self.assertEqual(first["evidence"], [1, 2])
        self.assertEqual(first["alternate_designations"], ["DAS 311"])
        self.assertEqual(first["locator"], {"item": "311"})
        self.assertEqual(historical["scope"], "historical")
        self.assertEqual(disputed["key_status"], "asserted")
        self.assertEqual(padded["reference"], "0311")

    def test_work_and_locator_can_have_different_status(self):
        data = record(publication(
            1, source="bdtns", type="edition", status="confirmed", work_key="bdtns:B000633",
            designation="DAS 311", data=dict(abbreviation="DAS", formats=["hand_copy"],
                                             citation="Full work citation", authors="Lafont, B."),
        ))
        result, = citations(data, Works())
        self.assertEqual(result["work_key"], "cdli:16269")
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(result["key_status"], "asserted")
        self.assertEqual(result["formats"], ["hand_copy"])
        self.assertNotIn("citation", result)
        self.assertNotIn("authors", result)

    def test_compound_roles_do_not_spread_image_credits(self):
        parent = publication(1, source="bdtns", work_key=None, key_status=None,
                             type="edition", designation="HLC 2 072 + HLC 1 054",
                             reference="072 + HLC 1 054", data={
                                 "components": [{}, {}], "formats": ["hand_copy"],
                                 "key_scope": "image credit", "key": "bdtns:B005779"})
        children = [
            publication(i, source="bdtns", evidence_id=1, position=None, type="component_reference",
                        work_key=key, designation=label, reference=reference,
                        data={"parent_position": 0})
            for i, key, label, reference in [
                (2, "bdtns:B005779", "HLC 2 072", "072"),
                (3, "bdtns:B005778", "HLC 1 054", "054")]
        ]
        combined, first, second = citations(record(parent, *children), Works())
        self.assertNotIn("work_key", combined)
        self.assertEqual(combined["credit_work_key"], "bdtns:B005779")
        self.assertEqual(combined["formats"], ["hand_copy"])
        for item in (first, second):
            self.assertEqual(item["parent_citation_id"], 1)
            self.assertEqual(item["role"], "edition")
            self.assertNotIn("formats", item)

    def test_manuscripts_and_catalogue_labels(self):
        data = record(
            publication(1, work_key=None, key_status=None, designation="unpublished unassigned ?",
                        reference=None),
            publication(2, work_key=None, key_status=None, designation="CDLI Seals 004314",
                        reference=None),
            publication(3, work_key="bdtns:B000991", designation="BM III", reference="p. 10"),
            publication(4, work_key=None, key_status=None, designation="Unpub. Ms., 1,102",
                        reference="1,102", data={"authors": "A. Editor", "year": "2009"}),
            publication(5, designation="DAS", data={"title": "Unpublished texts from Girsu"}),
        )
        labels = citations(data, Works())
        self.assertEqual([x["citation_class"] for x in labels],
                         ["catalogue_label", "catalogue_label", "unpublished", "unpublished", "reference"])
        self.assertEqual(labels[3]["credit"], "A. Editor")

    def test_scan_item_and_index_preserve_distinct_locators(self):
        row = publication(1, source="literature_pages", type="scan_locator",
                          designation=None, reference="001")
        details = dict(section="word_index", printed_page="iv", printed_item="1", scan_index=21,
                       entries=[{"heading": "APIN", "locus": "i 5"},
                                {"heading": "APIN", "locus": "ii 3"}])
        item, = citations(record(row, details=details), Works())
        self.assertEqual(item["reference"], "001")
        self.assertEqual(item["printed_page"], "iv")
        self.assertEqual(item["entries"], details["entries"])
        self.assertEqual(item["scan_index"], 21)
        item, = citations(record(row, details={"section": "translation_and_notes"}), Works())
        self.assertEqual(item["formats"], ["translation", "notes"])

    def test_reported_reference_preserves_two_work_locations(self):
        row = publication(1, type="reported_reference", data={
            "role": "collation", "reported_by": "ast:bdtns:2015",
            "reported_at": "p. 7510 (PDF p. 7511), 028614", "location": "bibliography",
        })
        item, = citations(record(row), Works())
        self.assertEqual(item["role"], "collation")
        self.assertEqual(item["reference"], "311")
        self.assertEqual(item["reported_at"], "p. 7510 (PDF p. 7511), 028614")
        self.assertEqual(item["reported_by"], "ast:bdtns:2015")

    def test_remark_subject_and_work_role_are_distinct(self):
        row = publication(1, source="bdtns_remarks", type="remark_reference", data={"remark": 2})
        details = {"remarks": [
            {"index": 1, "facts": [{"kind": "condition_report"}]},
            {"index": 2, "facts": [{"kind": "revised_readings"}]},
        ]}
        item, = citations(record(row, details=details), Works())
        self.assertEqual(item["remark_subjects"], ["revised_readings"])
        self.assertEqual(item["type"], "remark_reference")

    def test_traditional_reference_preserves_matched_coordinate_separately(self):
        row = publication(1, source="ebl_references", type="traditional_reference",
                          designation="DAS 311", reference=None)
        details = {"matched_to": {"work": "cdli:16269", "reference": "311"}}
        item, = citations(record(row, details=details), Works())
        self.assertEqual(item["matched_reference"], "311")
        self.assertNotIn("reference", item)

    def test_excerpts_preserve_coverage(self):
        row = publication(1, source="relations_notizia", type="study", url="https://example.org/study")
        res = dict(evidence_id=1, kind="transliteration_excerpt", scope="excerpt", status="asserted",
                   url=row["url"], data={"key": row["work_key"], "coverage": "obv. 1–3"})
        item, = citations(record(row, resources=[res]), Works())
        self.assertEqual(item["formats"], ["transliteration_excerpt"])
        self.assertEqual(item["passages"][0]["scope"], "excerpt")
        self.assertEqual(item["passages"][0]["coverage"], "obv. 1–3")

    def test_media_requires_a_unique_source_and_locator(self):
        base = "https://example.org/article.pdf#page="
        page = publication(1, type="edition", url=base+"12")
        res = dict(evidence_id=1, kind="translation", scope="record", status="asserted",
                   url=base+"13", data={"coverage": "seal only", "language": "French"})
        item, = citations(record(page, resources=[res]), Works())
        self.assertEqual(item["formats"], ["translation"])
        self.assertEqual(item["passages"][0]["coverage"], "seal only")
        second = publication(2, evidence_id=1, position=1, reference="312", url=base+"12")
        both = citations(record(page, second, resources=[res]), Works())
        self.assertTrue(all("formats" not in item for item in both))
        item, = citations(record(page, resources=[dict(res, status="candidate")]), Works())
        self.assertNotIn("formats", item)

    def test_platform_record_does_not_transfer_another_credit(self):
        study = publication(1, source="bdtns", type="study", designation="Kyoto 2000 no. 9",
                            work_key="cdli:49584", reference="no. 9", data=dict(formats=["hand_copy"]))
        group = publication(2, evidence_id=1, position=None, source="bdtns", type="work_locator",
                            designation="Kyoto 2000", work_key="bdtns-abbrev:kyoto-2000",
                            reference="no. 9", url="https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=041421")
        res = dict(evidence_id=1, kind="transliteration", scope="record", status="asserted",
                   url=group["url"], data={"credit": "Arrojería, J. (2015)"})
        item, pointer = citations(record(study, group, resources=[res]), Works())
        self.assertEqual(item["formats"], ["hand_copy"])
        self.assertNotIn("formats", pointer)
        # P235778 cites Oshima's 2004 hand copy and transliteration. A
        # photograph dated 2012 links to the same CDLI tablet page.
        pointer = publication(1, source="bdtns", work_key=None, citation_class="catalogue_label",
                              url="http://cdli.earth/P235778", designation="CDLI P235778",
                              data=dict(formats=["hand_copy", "transliteration"], authors="Oshima, T.",
                                        year="2004", reference_scope="record in CDLI"))
        photo = dict(res, kind="photo", url=pointer["url"], data={"year": "2012"})
        item, = citations(record(pointer, resources=[photo]), Works())
        self.assertEqual(item["formats"], ["hand_copy", "transliteration"])
        self.assertEqual((item["credit"], item["year"]), ("Oshima, T.", "2004"))

    def test_rejected_link_keeps_work_status(self):
        row = publication(1, type="rejected identification", status="asserted")
        item, = citations(record(row), Works())
        self.assertEqual(item["status"], "candidate")
        self.assertEqual(item["key_status"], "asserted")
        self.assertEqual(item["type"], "rejected_identification")

    def test_conservative_locators(self):
        self.assertEqual(locator("pl. XII no. 03", "AAS"), {"plate": "XII", "item": "03"})
        self.assertEqual(locator("p. 32, no. 5a", "RA 57"), {"page": "32", "item": "5a"})
        self.assertIsNone(locator("32", "RA 57"))
        self.assertIsNone(locator("p. 32, 1–3", "RA 57"))
        self.assertIsNone(locator("005+008", "ITT 2"))
