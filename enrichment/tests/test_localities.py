"""City differences are comparisons between specified current catalogue fields."""
import unittest

from enrichment.acquire.concordance import locality_issue
from enrichment.reconcile import Cautions


def record(source, value, *, key=None, uncertain=False, status="confirmed", **extra):
    p = "P000001"
    key = key or {"cdli": p, "bdtns": "000002", "ebl": "CBS.1",
                  "oracc": "epsd2/catalogue/" + p}.get(source, "001")
    obj = {"provenience": value, "is_provenience_uncertain": uncertain}
    if source == "ebl":
        obj["museum_no"] = key
    return dict(source=source, source_id=p, status=status, object=obj,
                identifiers=[dict(scheme=source, value=key, url="https://example.org/" + key)], **extra)


class Localities(unittest.TestCase):
    def setUp(self):
        self.cdli = record("cdli", "Girsu (mod. Tello)")
        self.umma = record("bdtns", "Umma")
        self.checks = Cautions()

    def issue(self, *rows):
        return locality_issue(rows, self.checks)

    def test_literal_readings_keep_cdli_and_bdtns_qualifications(self):
        note = self.issue(record("cdli", "Girsu (mod. Tello)", uncertain=True),
                          record("bdtns", "Puzriš-Dagān (?)"),
                          record("oracc", "Puzriš-Dagan", status="asserted"),
                          record("ebl", "Girsu"), record("factgrid", "Girsu (mod. Tello)"))
        self.assertEqual(note["kind"], "provenience_difference")
        self.assertEqual([(r["source"], r["value"], r["uncertain"]) for r in note["readings"]],
                         [("cdli", "Girsu (mod. Tello)", True),
                          ("bdtns", "Puzriš-Dagān (?)", True),
                          ("oracc", "Puzriš-Dagan", False), ("ebl", "Girsu", False)])
        self.assertIn("tentatively", note["detail"])
        self.assertIn("BDTNS 000002", note["detail"])
        self.assertEqual(note["readings"][-1]["field"], "archaeology.site")
        self.assertTrue(all(r["url"].endswith(r["key"]) for r in note["readings"]))

    def test_current_cdli_may_be_the_one_giving_nippur(self):
        current = record("cdli", "Nippur (mod. Nuffar)", uncertain=True)
        self.assertIsNone(self.issue(current, record("bdtns", "Nippur")))
        issue = self.issue(current, record("bdtns", "Ĝirsu"))
        self.assertIn("Nippur (mod. Nuffar)", issue["detail"])
        self.assertIsNone(self.issue(record("cdli", "Puzriš-Dagān"), record("oracc", "Puzriš-Dagan")))
        self.assertIsNone(self.issue(dict(self.cdli, scope="historical"), self.umma))

    def test_no_inferred_city_or_stronger_assignment(self):
        for value in ("Ĝirsu", "Girsu", "Ĝirsu / Umma", "Umma (?)", "Nippur Region",
                      "Šat-Eštar Arch.", "Babylonia", "Lagaš", "Unkn. Prov.", None):
            with self.subTest(value=value):
                self.assertIsNone(self.issue(self.cdli, record("bdtns", value)))
        for row in (dict(self.umma, status="candidate"), dict(self.umma, scope="group"),
                    record("ebl", "Adab", scope="component"), record("ebl", "Nineveh", status="candidate"),
                    record("oracc", "Umma", key="epsd2/admin/ur3/P000001"),
                    record("factgrid", "Umma"), record("ebl_search", {"name": "Uruk"})):
            self.assertIsNone(self.issue(self.cdli, row))
        self.checks.disputed.add(("P000001", "bdtns", "000002"))
        self.assertIsNone(self.issue(self.cdli, self.umma))

    def test_site_without_findspot_and_catalogue_without_edition(self):
        site = self.issue(self.cdli, record("ebl", "Uruk"))
        self.assertIn("lists Uruk as the site", site["detail"])
        self.assertIsNone(self.issue(self.cdli, record("ebl", "Lagaš")))
        record_only = record("oracc", "Umma", details={"catalogue_project": "cdli", "status": "N"})
        self.assertIn("project cdli", self.issue(self.cdli, record_only)["detail"])

    def test_explicit_correction_and_identical_comparisons_are_not_repeated(self):
        correction = record("bdtns_remarks", None, issues=[dict(kind="remark_provenience_conflict",
                                                               rejected="6Girsu", corrected="Umma")])
        self.assertIsNone(self.issue(self.cdli, self.umma, correction))
        prior = record("istanbul_journals", None, issues=[dict(kind="provenience_difference")],
                       details=dict(nippur_conflict=True, cdli_provenience="Girsu (mod. Tello)",
                                    supporting=[dict(source=s, provenience="Nippur") for s in ("bdtns", "oracc")]))
        rows = [self.cdli, record("bdtns", "Nippur"), record("oracc", "Nippur"), prior]
        self.assertIsNone(self.issue(*rows))
        self.assertIsNotNone(self.issue(*rows, record("ebl", "Uruk")))
