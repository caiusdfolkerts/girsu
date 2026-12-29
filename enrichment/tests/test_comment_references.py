"""CDLI notes can identify a page without claiming an edition or collation."""
from unittest import TestCase

from enrichment import Catalogue
from enrichment.build import build
from enrichment.comment_references import comment_references
from enrichment.tests import test_catalogue as fixtures


def notice(pid, mark, note, publications=()):
    return dict(source_id=pid, source="cdli", status="confirmed", object=dict(museum_no=mark),
                details=dict(snapshot="base", cdli_comments=note), publications=publications,
                url=f"https://cdli.earth/artifacts/{pid[1:]}")


class CommentReferences(TestCase):
    setUp = fixtures.TestCatalogue.setUp
    put = fixtures.TestCatalogue.put

    def test_explicit_pages_and_search(self):
        rows = [
            notice("P102266", "BM 020091 + BM 020433", "Maekawa, ASJ 11, 115" * 2,
                   [dict(key="cdli:9969", designation="ASJ 11, p.113-144", reference="p. 134 62")]),
            notice("P110611", "Ist L 00742", "20120211 englund: obv. 1 7-10 cited Maekawa ASJ 14, 221 "
                   "900 sila3 per bara-kra approx 100/man, but here 139 x 12 = 1668, Maekawa 12 = "
                   "3/1 + 900/100 cannot be correct; s. K. Maekawa, ASJ 19 (1997) 128 n. 22"),
            notice("P205236", "BM 015892", "20150501 firth: Altavilla's reading excludes ARAD2-zu, "
                   "although it is included in CatBM 2, p. 339"),
            notice("P207853", "BM 029916 + BM 029916A + BM 029962", "CatBM 3 p. 238" * 2),
            notice("P381162", "BM 085102", "firth20150711: Altavilla & CatBM 3 (p. 245) give SH 44"),
        ]
        (self.src / "girsu.json").write_text('{"catalogue_size": 5}')
        self.put("girsu", [dict(source_id=r["source_id"], details=dict(partition="catalogue")) for r in rows])
        self.put("cdli", rows)
        self.put("oracc", [])
        self.put("bdtns", [])
        build(self.db, self.src, replace=True)
        with Catalogue(self.db) as c:
            for row, work, page in zip(rows, (9969, 10070, 1660995, 1660857, 1660857), (115, 221, 339, 238, 245)):
                pid = row["source_id"]
                pub, = [p for p in c.entry(pid)["publications"] if p["type"] == "reported_reference"]
                self.assertEqual(pub["status"], "asserted")
                self.assertEqual(pub["source_field"], "details.cdli_comments")
                self.assertEqual(pub["source_url"], row["url"])
                self.assertNotIn("formats", pub)
                self.assertEqual(c.work_tablets(f"cdli:{work}", reference=f"p. {page}"), [pid])
                self.assertFalse(c.work_tablets(f"cdli:{work}", reference=f"no. {page}"))
                self.assertEqual([r["source_id"] for r in c.find(pub["locator_source"])], [pid])
            self.assertEqual(c.entry("P205236")["publications"][0]["pdf_page"], 355)
            self.assertEqual(c.entry("P110611")["publications"][0]["lines_discussed"], "obv. 1 7-10")

    def test_duplicate_uncertain_and_comparative_notices(self):
        row = notice("P207853", "BM 029916 + BM 029916A + BM 029962", "CatBM 3 p. 238")
        for other in (dict(row, source="history"), dict(row, status="candidate"),
                      dict(row, object=dict(museum_no="BM 029962")),
                      dict(row, publications=[dict(key="cdli:1660857", reference="p. 238")]),
                      dict(row, details=dict(cdli_comments="cp. CatBM 3 p. 238")),
                      notice("P102233", "BM 025055", "20120417 englund: cp. Maekawa, ASJ 14, 221 "
                             "to 200 sila3 labor production"),
                      notice("P115793", "EAH 00166", "Snell, RA 76, 69: should be EAH 166 (not 162)")):
            self.assertFalse(list(comment_references(other)))
