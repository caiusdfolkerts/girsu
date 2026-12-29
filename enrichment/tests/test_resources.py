from copy import deepcopy
from unittest import TestCase

from enrichment import Catalogue
from enrichment.build import build
from enrichment.display import resource
from enrichment.report import Coverage, observations
from enrichment.resources import resources
from enrichment.tests import test_catalogue as fixtures


def link(evidence_id, kind="photo", url="https://example.org/a.jpg", **data):
    return dict(evidence_id=evidence_id, kind=kind, url=url, status="confirmed",
                access="file", scope="record", data=dict(kind=kind, url=url, **data))


class ResourceTests(TestCase):
    def setUp(self):
        self.record = dict(source_id="P100144", resources=[])

    def standardize(self, *rows):
        self.record["resources"] = rows
        before = deepcopy(self.record)
        result = resources(self.record)
        self.assertEqual(self.record, before)
        return result

    def test_equal_observations_and_variants(self):
        first = link(5, face="obverse", credit="A", rights="CC0")
        same = link(2, faces=["obverse"], credit=["A"], rights="CC0")
        variants = [link(6, face="reverse", credit="A", rights="CC0"),
                    link(7, face="obverse", credit="A", rights="CC BY"),
                    link(8, face="obverse", credit="B", rights="CC0"),
                    dict(first, status="candidate"), dict(first, scope="component"),
                    dict(first, access="viewer")]
        results = self.standardize(first, same, first, *variants)
        self.assertEqual(len(results), 7)
        self.assertEqual(results[0]["evidence"], [2, 5])
        self.assertEqual(results[0]["faces"], ["obverse"])
        self.assertEqual(results[0]["credits"], ["A"])
        self.assertEqual(results[4]["status"], "candidate")
        self.assertEqual(results[5]["scope"], "component")

    def test_shared_copy_retains_both_labels_without_confirming_a_surface(self):
        files = self.standardize(*(dict(link(1, kind="hand_copy", face=face, face_status="candidate"),
                                        status="candidate") for face in ("obverse", "reverse")))
        self.assertEqual([f["face_label"] for f in files], ["obverse", "reverse"])
        self.assertTrue(all("faces" not in f for f in files))

    def test_views_and_edition_locations(self):
        row = link(1, face="reverse, right, top and bottom edges", locator="pl. II")
        row["data"]["status"] = "confirmed"
        row["status"] = "candidate"
        detail = link(2, face="part of reverse", locator="pl. III")
        first, second = self.standardize(row, detail)
        self.assertEqual(first["faces"], ["reverse", "right edge", "top edge", "bottom edge"])
        self.assertEqual(first["face_label"], row["data"]["face"])
        self.assertEqual(first["status"], "candidate")
        self.assertEqual(second["faces"], ["part of reverse"])
        self.assertEqual(second["locator"], "pl. III")

    def test_scoped_plate_views_and_unqualified_envelopes(self):
        image = link(1, "hand_copy", scope="tablet, obverse and reverse")
        image["scope"] = image["data"]["scope"]
        details = link(2, "hand_copy", scope="1, 6, reverse detail")
        details["scope"] = details["data"]["scope"]
        envelope = link(3, face="envelope, multiple views")
        both, partial, case = self.standardize(image, details, envelope)
        self.assertEqual(both["faces"], ["obverse", "reverse"])
        self.assertEqual(both["scope"], "tablet, obverse and reverse")
        self.assertNotIn("faces", partial)
        self.assertEqual(case["face_label"], "envelope, multiple views")
        self.assertNotIn("faces", case)

    def test_aspect_alone_does_not_name_a_face(self):
        labels = ["envelope", "detail", "detail 1", "seal impression", "envelope, detail"]
        rows = self.standardize(*(link(n, face=label) for n, label in enumerate(labels, 1)))
        self.assertEqual([r["face_label"] for r in rows], labels)
        for r in rows:
            self.assertNotIn("faces", r)
            self.assertIn(r["face_label"], resource(r))

    def test_same_catalogue_url_can_point_to_distinct_resources(self):
        url = "https://example.org/1"
        external = dict(link(1, "external_record", url, label="Museum 1"), access="record")
        self.record["identifiers"] = [dict(external, scheme="museum", value="1")]
        results = self.standardize(external, dict(external, status="candidate"),
                                   dict(external, kind="photo"),
                                   link(1, "translation", url, language="en"),
                                   link(1, "transliteration", url))
        self.assertEqual([x["kind"] for x in results],
                         ["external_record", "photo", "translation", "transliteration"])
        self.assertEqual(results[0]["status"], "candidate")

    def test_external_record_credit_survives_identifier_match(self):
        url = "http://www.i3-mesop-oil.gwi.uni-muenchen.de/?p=11503"
        row = dict(link(1, "external_record", url, credit="Sallaberger, W. (ed.)",
                        label="i3.Mesopoil 11503", year="2020-23"), access="record")
        self.record["identifiers"] = [dict(row, scheme="i3_mesopoil", value="11503")]
        result, = self.standardize(row)
        self.assertEqual(result["credits"], ["Sallaberger, W. (ed.)"])
        self.assertEqual(result["year"], "2020-23")

    def test_yale_crop_is_bound_to_the_source_canvas(self):
        base = "https://images.collections.yale.edu/iiif/2/ypm:a"
        crop = base + "/pct:35,15,35,6/!1000,250/0/default.jpg"
        canvas = "https://manifests.collections.yale.edu/canvas/ypm/a"
        details = dict(caption_canvas=canvas, ink_detail_url=crop)
        self.record["evidence"] = [dict(id=2, source="yale", data=dict(details=details))]
        photo = link(2, url=base + "/full/full/0/default.jpg", canvas=canvas,
                     credit="Yale", rights="CC0")
        other = link(2, url=base + "/full/full/0/default.jpg", canvas=canvas + "b")
        first, second, third = self.standardize(dict(photo, status="candidate"), other,
                                                 dict(photo, evidence_id=3))
        self.assertEqual(first["ink_detail_url"], crop)
        self.assertEqual(first["status"], "candidate")
        self.assertEqual(first["credits"], ["Yale"])
        self.assertEqual(first["rights"], "CC0")
        self.assertNotIn("ink_detail_url", second)
        self.assertNotIn("ink_detail_url", third)

    def test_ebl_representations_and_rights(self):
        row = link(4, media_id="a", credit="Artist: A", museum_credit="Museum",
                   rights="CC BY-NC-SA 4.0", rights_source="eBL museum terms",
                   thumbnails={"small": {"url": "https://example.org/t.jpg"}},
                   display={"url": "https://example.org/d.jpg"}, primary=False)
        preview = dict(link(3, "thumbnail", "https://example.org/t.jpg", media_id="a"),
                       access="thumbnail")
        photo, thumb = self.standardize(row, preview)
        self.assertEqual(photo["display_url"], "https://example.org/d.jpg")
        self.assertEqual(photo["credits"], ["Artist: A"])
        self.assertEqual(photo["museum_credit"], "Museum")
        self.assertEqual(photo["rights_source"], "eBL museum terms")
        self.assertFalse(photo["primary"])
        self.assertEqual(thumb["access"], "thumbnail")
        rendered = resource(photo)
        self.assertIn("Museum", rendered)
        self.assertIn("eBL museum terms · CC BY-NC-SA 4.0", rendered)

    def test_collection_notice_is_tied_to_a_cdli_pointer(self):
        self.record["collections"] = [
            dict(collection_id=1, snapshot="update", name="A", data=dict(
                license_attribution="Attribution A", license_comment="Consult the museum.")),
            dict(collection_id=2, snapshot="update", name="B", data=dict(license_id="CC0-1.0")),
            dict(collection_id=3, snapshot="update", name="C", data={})]
        row = dict(link(2, credit="CDLI", rights="Asset terms", collection_notices=[1, 3]),
                   source="cdli_media")
        first, second = self.standardize(row, dict(row, evidence_id=3, source="other"))
        notice, = first["collection_notices"]
        self.assertEqual((notice["collection_id"], notice["snapshot"]), (1, "update"))
        self.assertEqual(first["rights"], "Asset terms")
        self.assertNotIn("collection_notices", second)
        self.assertIn("CDLI collection notice · Attribution A · Consult the museum.", resource(first))
        self.assertNotIn("CC0-1.0", resource(first))

    def test_invalid_target_and_source_evidence(self):
        url = "http://example.org/W_1899-0415-482 (?)"
        malformed = dict(link(4, "external_record", url), url=None, access="invalid")
        edition = link(2, "annotated_edition", evidence="#lem")
        target, text = self.standardize(malformed, edition)
        self.assertNotIn("url", target)
        self.assertEqual(target["url_literal"], url)
        self.assertEqual(target["status"], "candidate")
        self.assertEqual(text["evidence"], [2])
        self.assertEqual(text["source_evidence"], "#lem")

    def test_self_description_and_alternate_target(self):
        own = dict(link(1, "external_record", "http://cdli.earth/P100144",
                        label="CDLI P100144"), access="record")
        other = dict(link(1, "external_record", "http://cdli.earth/P100145",
                          label="CDLI P100145"), access="record", status="candidate")
        result, = self.standardize(own, other)
        self.assertEqual(result["url"], other["url"])
        self.assertEqual(result["status"], "candidate")


class PhotoCoverage(TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_direct_labels_and_named_faces(self):
        self.put("images", [
            dict(source_id=pid, resources=[dict(kind="photo", face=face,
                 url=f"https://example.org/{pid}/{i}.jpg") for i, face in enumerate(labels)])
            for pid, labels in [("P000001", ["detail", "envelope"]),
                                ("P000002", ["reverse", "left"]),
                                ("P000003", ["part of reverse"])]])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            stats = Coverage(c.db.execute("SELECT source_id,atf_state FROM tablet"))
            observations(c.db, stats)
            self.assertEqual(stats.accepted(("direct_photo", "view_label")).bit_count(), 3)
            self.assertEqual(stats.accepted(("direct_photo", "face")).bit_count(), 2)
