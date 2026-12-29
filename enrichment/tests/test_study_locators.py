"""Study coordinates must belong to the passage, including all suffixes."""
from unittest import TestCase

from enrichment.catalogue import reference_matches, split_reference
from enrichment.common import ROOT, read
from enrichment.locators import reference_term


class StudyLocators(TestCase):
    def test_title_boundaries(self):
        for work, coordinate in (("A Descriptive Grammar of Sumerian", "§9.4 p. 260, ex. 87"),
                                 ("Jagersma 2010", "p.314 ex.13b"),
                                 ("Kultische Kalender", "I p. 84 §II.5.1.4 n. 354"),
                                 ("Kultische Kalender", "I p. 84 n. 354"),
                                 ("Kultische Kalender", "I p. 84"),
                                 ("Der kultische Kalender der Ur III-Zeit", "I pp. 286–287 n. 1332"),
                                 ("Kultische Kalender", "II p. 56 table 28"),
                                 ("Kultische Kalender", "II table 105b n. a"),
                                 ("NSGU I", "p. 117 n. 2")):
            self.assertEqual(split_reference(f"{work} {coordinate}"), (work, coordinate))

    def test_example_parts_and_other_edition_pages(self):
        ref = "p. 383, §16.2.1, ex. 6a (ASJ 17 p. 215f 109 7:6')"
        def locate(term, source="jagersma", key="bdtns:B006242"):
            return reference_matches(ref, reference_term(term), source=source, key=key)
        for query in ("p.383 ex.6a", "§ 16.2.1, p. 383", "p. 383, §16.2.1, example 6a"):
            self.assertTrue(locate(query), query)
        for query in ("p. 383 ex. 6", "p. 383 ex. 6b", "p. 383 §16.2 ex. 6a",
                      "p. 215 ex. 6a", "ex. 6a", "no. 109", "p. 383 n. 6"):
            self.assertFalse(locate(query), query)
        self.assertFalse(locate("p.383 ex.6a", key="bdtns:B001093"))
        self.assertFalse(locate("p.383 ex.6a", source="bdtns"))

    def test_sections_and_ranges(self):
        def locate(raw, query):
            return reference_matches(raw, reference_term(query), source="sallaberger", key="bdtns:B001093")
        ref = "I p. 84, §II.5.1.4, n. 354 (Amherst 17)"
        for query in ("I p.84 n.354", "I, p. 84, §II.5.1.4, note 354", "§II.5.1.4 p. 84"):
            self.assertTrue(locate(ref, query), query)
        for query in ("II p. 84 §II.5.1.4", "p. 84 n. 354", "I p. 84 §II.5.2 n. 354",
                      "I p. 84 §II.5.1.4 n. 35", "n. 354", "no. 17"):
            self.assertFalse(locate(ref, query), query)
        pages = "I pp. 286–287, §VII.2.4.3, n. 1332 (Amherst 17)"
        for query in ("I pp. 286-287 n. 1332", "I pp. 286–287 §VII.2.4.3 n.1332",
                      "§VII.2.4.3 I pp. 286–287"):
            self.assertTrue(locate(pages, query), query)
        self.assertFalse(locate(pages, "I pp. 286–287 §VII.2.4.3 n. 1331"))
        for page in (286, 287):
            self.assertFalse(locate(pages, f"I p. {page} §VII.2.4.3 n. 1332"))
        notes = "I p. 96, §II.6.2, nn. 413–414 (CT 10 20–23)"
        self.assertTrue(locate(notes, "I p. 96 §II.6.2"))
        self.assertTrue(locate(notes, "I p. 96 nn. 413-414"))
        self.assertFalse(locate(notes, "I p. 96 §II.6.2 nn. 413–415"))
        for n in (413, 414):
            self.assertFalse(locate(notes, f"I p. 96 §II.6.2 n. {n}"))

    def test_lettered_table_notes(self):
        value = "II p. 174, table 105b, n. a (RevSém 11 78 Nr. IV (= TÉL 121):3 f.)"
        def locate(query):
            return reference_matches(value, reference_term(query), source="sallaberger", key="bdtns:B001093")
        for query in ("II p. 174 table 105b n. a", "II table 105b note a", "II p. 174 n.a"):
            self.assertTrue(locate(query), query)
        for query in ("II p. 174 table 105a n. a", "II table 105b n. b", "II table 105 n. a",
                      "II p. 173 table 105b n. a", "I p. 174 n.a", "II n. a", "no. 121"):
            self.assertFalse(locate(query), query)

    def test_question_mark_only_on_the_proposed_equivalence(self):
        value = "II p. 95, table 57 (TÉL 270 (= ITT 5 9486?))"
        def locate(query, raw=value, source="sallaberger", key="bdtns:B001093"):
            return reference_matches(raw, reference_term(query), source=source, key=key)
        for query in ("II p. 95", "II table 57", "II p. 95 table 57"):
            self.assertTrue(locate(query), query)
        for query in ("II p. 95 table 56", "I p. 95", "no. 9486", "no. 270"):
            self.assertFalse(locate(query), query)
        self.assertFalse(locate("II p. 95", value.replace("270", "271")))
        self.assertFalse(locate("II p. 95", value.replace("95", "95?")))
        self.assertFalse(locate("II p. 95", source="bdtns"))
        self.assertFalse(locate("II p. 95", key="bdtns:B006242"))
        self.assertFalse(locate("p. 291 n. 379", "p. 29?1 n. 379", source="bdtns"))

    def test_coordinates_from_independent_fields(self):
        for source, expected in (("jagersma", (655, 466)), ("sallaberger", (512, 195))):
            pages = details = 0
            for record in read(ROOT / "evidence" / f"{source}.jsonl.gz"):
                for pub in record["publications"]:
                    if not (pub.get("section") or pub.get("table")):
                        continue
                    volume = "I" * pub.get("volume", 0)
                    leaf = (f"pp. {pub['page']}–{pub['end_page']}" if "end_page" in pub else f"p. {pub['page']}")
                    page = f"{volume} {leaf}".strip()
                    part = "§" + pub["section"] if "section" in pub else "table " + pub["table"]
                    section = f"{page} {part}"
                    queries = [page, section]
                    pages += 1
                    if "example" in pub or "footnote" in pub:
                        if "example" in pub:
                            detail = "ex. " + pub["example"]
                        else:
                            detail = ("nn. " if "–" in pub["footnote"] else "n. ") + pub["footnote"]
                        queries += [f"{page} {detail}", f"{section} {detail}"]
                        details += 1
                    for query in queries:
                        self.assertTrue(reference_matches(pub["reference"], reference_term(query),
                                                          key=pub["key"], source=source), (pub, query))
            self.assertEqual((pages, details), expected)
