"""Keep period comparisons inside the 2014 British Museum subject."""
import unittest

from enrichment.acquire import bm


def fixture(description, *periods, authority=None):
    table = {"PX_physical_description": [description],
             "Production Period / Culture": list(periods)}
    if authority:
        table["Authority Assocication K"] = [authority]
    return table


class MuseumPeriodsTest(unittest.TestCase):
    def test_description_and_production_remain_distinct(self):
        for production, description, prefix in (
                ("Third Dynasty of Ur", "Late Babylonian", "Clay tablet"),
                ("Old Babylonian", "Third Dynasty of Ur", "Clay tablet in case; account?")):
            row = fixture(prefix + "; " + description + ".", production)
            issues = {x["kind"]: x for x in bm.museum_flags(row)}
            issue = issues["bm_period_conflict"]
            self.assertEqual(issue["production_period"], production)
            self.assertEqual(issue["description_period"], description)
            self.assertEqual(issue["field"], "PX_physical_description")
            self.assertEqual("bm_period_review" in issues, production == "Old Babylonian")
            _, details = bm.source(row)
            self.assertEqual(details["production_period_culture"], [production])
            self.assertNotIn("authority_note", details)

    def test_no_conflict_from_alternatives_comparisons_or_qualifiers(self):
        for row in (
                fixture("Third Dynasty of Ur or Old Babylonian.",
                        "Old Babylonian :: ?", "Third Dynasty of Ur :: ?"),
                fixture("Third Dynasty of Ur or Old Babylonian.", "Third Dynasty of Ur"),
                fixture("Third Dynasty of Ur.", "Old Babylonian :: ?"),
                fixture("Third Dynasty of Ur.", "Old Babylonian", "Third Dynasty of Ur"),
                fixture("Clay tablet; Old Babylonian?", "Third Dynasty of Ur"),
                fixture("Clay tablet; cf. Old Babylonian.", "Third Dynasty of Ur"),
                fixture("Ur III; Old Babylonian.", "Third Dynasty of Ur"),
                fixture("Clay tablet; Ur III.", "Third Dynasty of Ur"),
                fixture("Late Babylonian.")):
            self.assertNotIn("bm_period_conflict", [x["kind"] for x in bm.museum_flags(row)])

    def test_older_name_reading_leaves_authority_and_qualifier_visible(self):
        for authority in ("Bur-Sin", "Bur-Sin :: ?", "Bur-Sin :: year of Urbillum"):
            row = fixture("Clay tablet; Third Dynasty of Ur; friable.", "Third Dynasty of Ur",
                          authority=authority)
            self.assertEqual(bm.museum_flags(row), [])
            _, details = bm.source(row)
            self.assertEqual(details["authority_association"], [authority])
            self.assertIn("Amar-Suen", details["authority_note"])
            self.assertEqual(details["authority_note_url"], "https://publikationen.badw.de/en/010649617")
            self.assertNotIn("production_date", details)

    def test_no_name_explanation_without_aligned_ur_iii_context(self):
        for row in (
                fixture("Third Dynasty of Ur.", "Third Dynasty of Ur", authority="Amar-Suen"),
                fixture("Third Dynasty of Ur.", "Third Dynasty of Ur :: ?", authority="Bur-Sin"),
                fixture("Old Babylonian.", "Third Dynasty of Ur", authority="Bur-Sin"),
                fixture("Isin.", "Isin", authority="Bur-Sin"),
                fixture("Clay tablet.", "Third Dynasty of Ur", authority="Bur-Sin")):
            _, details = bm.source(row)
            self.assertNotIn("authority_note", details)
            self.assertNotIn("authority_note_url", details)
