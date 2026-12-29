"""Version comparisons, uncertain link handling and distinct-record coverage."""
import io
import unittest
from zipfile import ZipFile

from enrichment.acquire.edition_audit import compare, registered, forms, edition_lines
from enrichment.acquire.oracc import selected
from enrichment.acquire.seal_sections import sections, compare_target
from enrichment.acquire.text_changes import differences
from enrichment.common import ROOT, read
from enrichment.reconcile import Cautions, identifier_url
from enrichment.report import Coverage, by_collection


class TestTextAudit(unittest.TestCase):
    def test_translation_only_and_real_coordinates(self):
        old = "&P999999\n\n1.   a \n#tr.en: first"
        new = "&P999999\n1. a\n#tr.en: second"
        result = differences(old, new)
        self.assertTrue(result["same_numbered_lines"])
        self.assertEqual(result["affected"], ["translation"])
        self.assertEqual(result["spans"][0]["registered"]["lines"], [4, 4])
        self.assertEqual(result["spans"][0]["later"]["lines"], [3, 3])
        self.assertEqual(differences(old, new + "\n2. b")["numbered_lines"], [1, 2])

    def test_graphic_diagnostic_no_identity_claim(self):
        self.assertEqual(forms(["lu₂", "⸢ša⸣", "x", "šà"]), ["lu2", "sza", "szà"])
        self.assertEqual(registered("#lem: a\n1. lu2# sza\n#tr.en: gloss"), [["lu2", "sza"]])
        self.assertEqual(compare(None, [["x"]])["comparison"], "no_atf")
        self.assertEqual(compare([], [["x"]])["comparison"], "no_numbered_lines")
        self.assertEqual(compare([["a", "a"]], [["a", "b"]])["shared_words"], 1)
        self.assertEqual(compare([list("abcd")], [list("efgh")])["comparison"], "low_overlap")
        self.assertEqual(compare([list("abc")], [list("efg")])["comparison"], "variant")

    def test_edition_order(self):
        cdl = [{"type": "line-start"}, {"node":"l","f":{"form":"a"}},
               {"type":"line-start"}, {"node":"l", "frag":"[b]", "f":{"form":"c"}}]
        self.assertEqual(edition_lines({"cdl":[{"node":"c","cdl":cdl}]}), [["a"], ["b"]])

    def test_seal_offsets_and_multiple_sections(self):
        seal = list(sections("@tablet\n1. x\n@seal 1\n1. ab\n@seal 2\n1. ab\n@reverse\n2. cd"))
        self.assertEqual(seal[0][0]["atf_lines"], [3, 4])
        item = {"link_id": 5, "symbol": "S123456", "target": "P999999", "status":"candidate"}
        matches = compare_target(item, [["ab"]], seal, {"P999999"})
        self.assertEqual(matches["matching_ordinals"], [1, 2])
        self.assertEqual(matches["status"], "candidate")
        self.assertEqual(compare_target(item, [[]], seal, {"P999999"})["comparison"], "no_comparable_target_forms")
        self.assertEqual(compare_target(item, None, seal, set())["comparison"], "outside_corpus")

    def test_streaming_catalogue(self):
        s = io.BytesIO()
        with ZipFile(s, "w") as archive:
            archive.writestr("proj/catalogue.json", """{
  "project": "proj",
  "license": "CC0",
  "UTC-timestamp": "stamp",
  "members": {
    "P000001": {
      "names": ["one"]
    },
    "P000002": {
      "names": ["two"]
    }
  }
}
""")
        with ZipFile(s) as archive:
            stamp, records = selected(archive, "proj", {"P000002"})
        self.assertEqual(stamp, "stamp")
        self.assertEqual(records, {"P000002": {"names": ["two"]}})

    def test_review_affects_only_matching_edition(self):
        checks = Cautions()
        checks.register({"source":"edition_audit", "source_id":"P000001",
                         "issues":[{"kind":"oracc_low_overlap", "value":"proj"}]})
        row = dict(source="oracc", source_id="P000001", status="asserted")
        self.assertEqual(checks.resource(row, {"project":"proj"}), "candidate")
        self.assertEqual(checks.resource(row, {"project":"other"}), "asserted")
        checks.register({"source":"paris", "source_id":"P000001", "issues":[
            {"kind":"cdli_publication_reference_conflict", "key":"cdli:98", "value":"T. 11"}]})
        self.assertEqual(checks.locator(row, {"key":"cdli:98","reference":"T.011"}, "asserted"), "candidate")
        self.assertEqual(checks.locator(row, {"key":"cdli:99","reference":"T.011"}, "asserted"), "asserted")

    def test_resolver_route(self):
        self.assertEqual(identifier_url("cdli", {"value":"P012345"}, "asserted"),
                         "https://cdli.earth/artifacts/12345")
        self.assertTrue(identifier_url("bdtns", {"value":"028614"}, "candidate").endswith("=028614"))
        self.assertIsNone(identifier_url("bdtns", {"value":"028614?"}, "asserted"))
        self.assertIsNone(identifier_url("bdtns", {"value":"028614"}, "unresolved"))
        self.assertIsNone(identifier_url("mkgh", {"value":"bad-route"}, "asserted"))

    def test_shipped_observations(self):
        r = next(i for i in read(ROOT/"evidence/edition_audit.jsonl.gz") if i["source_id"] == "P110019")
        self.assertEqual(r["details"]["comparison"], "low_overlap")
        case = next(i for i in read(ROOT/"evidence/seal_sections.jsonl.gz") if i["source_id"] == "P135949")
        event, = case["details"]["observations"]
        self.assertEqual((event["symbol"], event["target"]), ("S004314", "P457024"))
        self.assertEqual(event["matching_ordinals"], [1])


class TestReport(unittest.TestCase):
    def test_distinct_anchors(self):
        stats = Coverage([("a", "numbered"), ("b", "no_numbered_lines"), ("c", "no_atf"),
                          ("d", "no_atf"), ("e", "no_atf")])
        pair = ("resource", "photo")
        for bit, status, scope in [(1,"confirmed","record"), (1,"confirmed","component"),
                                   (1,"candidate","component"), (2,"candidate","record"),
                                   (4,"asserted","record"), (8,"confirmed","historical"),
                                   (16,"asserted","collection")]:
            stats.add(*pair, bit, status, scope)
        self.assertEqual(stats.accepted(pair), 5)
        self.assertEqual(list(stats.groups(pair)), [1, 1, 1, 0, 1, 1, 0])
        self.assertEqual(next(stats.summary())[2:7], [7, 2, 1, 0, 1])
        self.assertEqual(next(by_collection(stats, [((7,"X"), 6)], [pair])), [7, "X", 2, 0, 1, 1, 1])
