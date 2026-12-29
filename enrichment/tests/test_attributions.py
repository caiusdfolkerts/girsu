"""Published corrections must survive lookup without merging the witnesses."""
from copy import deepcopy
from unittest import TestCase

from enrichment.acquire import attributions, concordance
from enrichment.common import ROOT
from enrichment.reconcile import Cautions


class ReadingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = attributions.witnesses(ROOT / "evidence")

    def test_registration_and_publication_are_separate(self):
        data = deepcopy(self.data)
        pairs = list(attributions.bm_pairs(data))
        self.assertEqual(len(pairs), 6)
        self.assertEqual({row["issues"][0]["kind"] for row in pairs}, {"object_text_conflict"})
        # A proposed correction cannot be silently promoted by an analogy.
        proposals = {r["source_id"]:r["publications"] for r in pairs if r.get("publications")}
        self.assertEqual(set(proposals), {"P317452"})
        self.assertEqual(proposals["P317452"][0]["status"], "candidate")
        for pid, case in attributions.BM.items():
            self.assertTrue(attributions.current_pair(data, pid, case))
            for provider in ("girsu", "bm", "cdli", "british", "bdtns"):
                old = data[pid,provider]
                data[pid,provider] = []
                self.assertFalse(attributions.current_pair(data, pid, case))
                data[pid,provider] = old
            data[case["other"],"british"] = []
            self.assertFalse(attributions.current_pair(data, pid, case))
        self.assertTrue(all(r["issues"][0]["kind"] == "review_evidence_changed"
                            for r in attributions.bm_pairs(data)))

    def test_equal_registered_lines_alone_do_not_decide_a_loan(self):
        data = deepcopy(self.data)
        self.assertTrue(all(attributions.loan_evidence(data, p) for p in attributions.LOANS))
        checks = Cautions()
        for r in attributions.loans(data):
            checks.register(r)
        carrier = dict(source_id="P320170", source="cdli", status="confirmed")
        item = dict(kind="transliteration", url="https://example.org/text")
        self.assertEqual(checks.resource(carrier, item), "candidate")
        self.assertEqual(checks.resource(dict(carrier,source="oracc"), item), "confirmed")
        self.assertEqual(checks.resource(dict(carrier,source_id="P202272"), item), "confirmed")
        self.assertEqual(checks.locator(carrier, dict(key="cdli:53560", reference="p. 279 no. 4"),
                                        "confirmed"), "confirmed")
        for kind, a, b in (("impression_of","P320170","P458149"), ("impressed_on","P458149","P320170")):
            row = dict(carrier, source_id=a)
            rel = dict(kind=kind, target=b, link_id=322075)
            self.assertEqual(checks.relation(row, rel), "candidate")
            self.assertEqual(checks.relation(dict(row,source="history"), dict(kind=kind,target=b)), "candidate")
            self.assertEqual(checks.relation(row, dict(rel,link_id=110735)), "confirmed")
        data["P202272","glyptic_loans"][0]["details"]["barley_as_printed"] = "11.1.0"
        changed, = attributions.loans(data)
        self.assertEqual(changed["issues"][0]["kind"], "review_evidence_changed")
        self.assertNotIn("qualifications", changed["details"])

    def test_princeton_concordance_stops_if_the_edition_changes(self):
        data = deepcopy(self.data)
        note, = attributions.princeton(data)
        issue, = note["issues"]
        self.assertEqual({i["bdtns"] for i in issue["alternatives"]}, {"204473","204474"})
        data["P362379","cdli"][0]["details"]["inscription"]["edition_id"] += 1
        note, = attributions.princeton(data)
        self.assertEqual(note["issues"][0]["kind"], "review_evidence_changed")

    def test_changed_museum_record_does_not_inherit_attribution(self):
        data = deepcopy(self.data)
        row, = attributions.nisaba18(data)
        self.assertEqual(row["issues"][0]["kind"], "object_text_conflict")
        data["P375009","bdtns"][0]["object"]["accession_no"] = "changed"
        row, = attributions.nisaba18(data)
        self.assertEqual(row["issues"][0]["kind"], "review_evidence_changed")


class ClaimTests(TestCase):
    def test_cast_credit_is_local_to_the_attributed_photo(self):
        c = Cautions()
        url = "http://cdli.earth/P127441"
        image = dict(kind="image", credit_url=url, url="https://example.org/scan.jpg",
                     credit="SÉ 004 [Reproduction or cast].")
        bd = dict(source_id="P127598", source="bdtns", url="https://example.org/1", status="confirmed",
                  details=dict(redirected_p_ids={"P127441":"P127598"}), resources=[image])
        c.register(bd)
        route = dict(kind="photo", url=url.replace("http:", "https:"))
        self.assertEqual(c.resource_claim(bd, route), ("confirmed","cast"))
        self.assertEqual(c.resource_claim(dict(bd,url="https://example.org/2"), route), ("confirmed","record"))
        self.assertEqual(c.identifier(bd, dict(scheme="cdli",value="P127441"))[-1], "record")
        self.assertEqual(c.resource_claim(bd, dict(route,kind="external_record"))[-1], "record")

    def test_mixed_group_and_cast_only_group(self):
        for mark, scope in (("Bod A 1 (cast) & Bod A 11 (cast)", "cast"),
                            ("BM 93287 & UM 29-15-958 & UM 29-15-962 (casts)", "record"),
                            ("BM 93287 & UM 29-15-958 (cast)", "record")):
            c = Cautions()
            row = dict(source_id="P000001", source="cdli", object=dict(museum_no=mark))
            c.register(row)
            self.assertEqual(c.resource_claim(dict(row,source="cdli_media"), dict(kind="photo"))[1], scope)
            self.assertEqual(c.resource_claim(row, dict(kind="transliteration"))[1], "record")

    def test_distinct_parts_retain_differing_inventory_labels(self):
        key = dict(scheme="bm", value="W_1898-0215-1301-a")
        a = dict(key, inventory="BM 24919,a")
        b = dict(key, inventory="BM 024919.A")
        self.assertCountEqual(concordance.distinct_parts([a,key,b]), [a,b])

    def test_reviewed_registration_requires_confirmed_matching_subject_and_route(self):
        c = Cautions()
        pid, bm = "P107216", "W_1896-0330-540-a"
        c.bm_conflicts.add((pid,"bm",bm))
        r = dict(source_id=pid, source="british_review", status="confirmed",
                 details=dict(linked_object="WCT60801", cdli_link=bm, scope="component"))
        i = dict(scheme="bm", value=bm, source_object="WCT60801")
        self.assertEqual(c.identifier(r, i), ("bm","confirmed","component"))
        for bad in (dict(r,source="bdtns"), dict(r,status="asserted"), dict(r,details={}),
                    dict(r,details=dict(linked_object="WCT60801", cdli_link="different"))):
            self.assertEqual(c.identifier(bad, i)[1], "candidate")
        self.assertEqual(c.identifier(r, dict(i,source_object="other"))[1], "candidate")
        c.disputed.add((pid,"bm",bm))
        self.assertEqual(c.identifier(r, i)[1], "candidate")
