"""Keep a table entry, a discussion and a footnote on the right lines."""
import unittest
from collections import Counter

from enrichment.acquire.headbands import checked, rows
from enrichment.common import ROOT


class HeadbandStudy(unittest.TestCase):
    def test_scoped_replay(self):
        found = {row["source_id"]:row for row in rows(ROOT/"evidence")}
        self.assertEqual(len(found), 20)
        locators = [p for row in found.values() for p in row["publications"]]
        self.assertEqual(Counter(p["page"] for p in locators), {57:2,58:13,59:12,61:5})
        self.assertTrue(all(p["url"].endswith("#page=" + str(p["page"]-56)) for p in locators))
        self.assertEqual(sum(p.get("table") == "1" and "footnote" not in p for p in locators), 19)
        self.assertNotIn("resources", found["P114375"])
        self.assertEqual(found["P114375"]["publications"][0]["footnote"], "1")
        self.assertEqual(found["P109033"]["publications"][0]["reference"], "p. 58, Table 1, DAS 311")
        self.assertEqual(found["P109033"]["details"]["registered_lines"], "obv. 4")
        self.assertEqual(found["P127979"]["publications"][0]["cited_as"], "RA 65, 207")
        self.assertEqual(found["P135699"]["details"]["qualifier_locus"], "obv. iii 10")
        self.assertEqual(found["P135699"]["details"]["registered_lines"], "obv. iii 21")
        self.assertEqual({r["kind"] for row in found.values() for r in row.get("resources", ())},
                         {"transliteration_excerpt"})

    def test_a_changed_heading_or_witness_requires_review(self):
        pid = "P109033"
        item = dict(source_id=pid, edition="16269", reference="311", registered_sha256="checked",
                    label="DAS 311", page="58", registered_lines="obv. 4", atf_offsets="8")
        pub = dict(key="cdli:16269", reference="311", type="primary")
        cdli = dict(source_id=pid, status="confirmed", publications=[pub])
        registered = dict(source_id=pid, details=dict(registered_sha256="checked"))
        self.assertEqual(len(list(checked([item], [cdli], [registered]))), 1)
        for change in ([], [cdli, cdli], [dict(cdli, source_id="P109034")],
                       [dict(cdli, publications=[dict(pub, reference="311a")])]):
            with self.assertRaises(ValueError):
                list(checked([item], change, [registered]))
        with self.assertRaises(ValueError):
            list(checked([item], [cdli], [dict(registered, details=dict(registered_sha256="different"))]))
