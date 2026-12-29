import csv
import hashlib
import importlib.util
import io
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from query_examples import query, write_rows

HERE = Path(__file__).parent
ROOT = Path(os.environ.get("GIRSU_ROOT", HERE.parent))
READER = Path(os.environ.get("GIRSU_READER", ROOT / "girsu.py"))
spec = importlib.util.spec_from_file_location("released_girsu", READER)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Queries(unittest.TestCase):
    def setUp(self):
        self.g = m.Graph(ROOT)

    def rows(self, mode, text, sid="P100144"):
        return list(query(self.g, mode, text, [sid]))

    def test_exact_native_term(self):
        self.assertEqual(self.rows("commodity", "atf:sze")[0]["local_id"], "item1")
        self.assertEqual(self.rows("commodity", "atf:sz"), [])
        self.assertEqual(self.rows("commodity", "BARL")[0]["local_id"], "item1")

    def test_empty_and_repeated_source_filters(self):
        self.assertEqual(list(query(self.g, "genre", "null", [])), [])
        rows = list(query(self.g, "genre", "null", ["P100144", "P100144"]))
        self.assertEqual(len(rows), 1)
        with self.assertRaises(ValueError):
            list(query(self.g, "genre", "null", "P100144"))

    def test_export_hashes(self):
        result = self.rows("genre", "null")[0]
        self.assertEqual(
            result["manifest_sha256"],
            hashlib.sha256((ROOT / "MANIFEST.json").read_bytes()).hexdigest(),
        )
        self.assertEqual(
            result["default_record_sha256"],
            hashlib.sha256(self.g.record_bytes("P100144")).hexdigest(),
        )
        self.assertEqual(
            result["original_hash"], self.g.record_envelope("P100144")["original_hash"]
        )
        self.assertEqual(result["research_population"], "current")

    def test_rows_are_detached(self):
        rows = self.rows("person", "ur-{d}")
        rows[0]["value"]["id"] = "mutated"
        self.assertEqual(rows[1]["value"]["id"], "m7")
        self.assertEqual(self.rows("person", "ur-{d}")[0]["value"]["id"], "m5")

    def test_null_genre(self):
        r = self.rows("genre", "null")[0]
        self.assertIsNone(r["value"])
        self.assertEqual([q["id"] for q in r["qualifications"]], ["q5"])
        self.assertEqual(r["qualifications"][0]["null_reason"], "unresolved")
        self.assertFalse(r["has_branches"])
        self.assertTrue(r["has_ambiguity"])
        self.assertEqual(r["qualifications"][0]["reasoning_pointer"], "/reasoning/4")

    def test_date_applicability(self):
        r = self.rows("date", "suen")[0]
        self.assertEqual(r["value"]["kind"], "calendar")
        self.assertEqual(r["context"]["date_applicability"][0]["value"]["role"], "document_date")
        self.assertEqual(r["evidence"][0]["anchor"]["id"], "ev17")

    def test_institution(self):
        r = self.rows("institution", "szabra")[0]
        self.assertEqual(r["local_id"], "m2")
        self.assertTrue(r["has_branches"])
        self.assertTrue(r["has_ambiguity"])
        self.assertIsNone(r["value"]["search_form"])
        self.assertEqual(
            [(b["qualification_id"], b["status"]) for b in r["branches"]], [("q2", "held")]
        )
        self.assertEqual(r["qualifications"][0]["id"], "q2")

    def test_commodity_with_quantity(self):
        r = self.rows("commodity", "barley")[0]
        a = r["context"]["measurements"][0]["value"]["adopted"]
        self.assertEqual(a["components"], {"barig": "4", "gur": "3"})
        self.assertEqual(a["standard_ref"], "gur_lugal")
        self.assertEqual(
            r["context"]["qualifications_by_pointer"]["/entries/0/measurements/0"][0]["id"], "q6"
        )

    def test_relation_endpoints(self):
        r = self.rows("relation", "metrological_standard")[0]
        self.assertEqual(r["local_id"], "relation2")
        self.assertEqual(r["context"]["endpoints"][0]["local_id"], "entry1")
        self.assertEqual(r["qualifications"][0]["id"], "q6")

    def test_name_dedup_occurrences(self):
        rs = self.rows("person", "ur-{d}")
        self.assertEqual([r["local_id"] for r in rs], ["m5", "m7"])
        self.assertTrue(
            all(
                r["context"]["count_unit"] == "mention_occurrence_not_historical_entity" for r in rs
            )
        )
        self.assertIsNone(rs[1]["value"]["search_form"])
        self.assertEqual(rs[1]["value"]["literal"], "ur-{d}[nin-a-zu]")
        self.assertEqual([r["local_id"] for r in self.rows("person", "ur-{d}nin-a-zu")], ["m5"])

    def test_exact_rational_and_csv_roundtrip(self):
        r = self.rows("commodity", "", "P100151")
        self.assertTrue(any('"1/2"' in json.dumps(v) for v in r))
        s = io.StringIO()
        write_rows(r, s, "csv")
        s.seek(0)
        back = [{k: json.loads(v) for k, v in row.items()} for row in csv.DictReader(s)]
        self.assertEqual(back, r)

    def test_jsonl_bindings(self):
        r = self.rows("genre", "null")
        s = io.StringIO()
        write_rows(r, s)
        self.assertEqual([json.loads(x) for x in s.getvalue().splitlines()], r)
        self.assertEqual(r[0]["version_hash"], self.g.record_envelope("P100144")["version_hash"])
        self.assertEqual(r[0]["layer"], "source_preferred_research_default")

    def test_archival_explicit(self):
        with self.assertRaises(KeyError):
            list(query(self.g, "genre", "letter", ["P110939"]))
        r = list(query(self.g, "genre", "letter", ["P110939"], True))
        self.assertEqual(len(r), 1)
        self.assertFalse(r[0]["current"])

    def test_held_null_not_raw_fallback(self):
        real = self.g.research

        def held(sid, current_only=True):
            result = real(sid, current_only)
            result["record"]["mentions"][1]["search_form"] = None
            result["branches"] = [
                {
                    "status": "held",
                    "qualification_id": "q2",
                    "targets": ["/mentions/1/search_form"],
                    "null_cause": "unranked",
                    "is_identified_branch": True,
                    "annotation_kind": "branch",
                }
            ]
            return result

        self.g.research = held
        r = self.rows("institution", "szabra")[0]
        self.assertIsNone(r["value"]["search_form"])
        self.assertTrue(r["has_branches"])
        self.assertTrue(r["has_ambiguity"])
        self.assertEqual(r["branches"][0]["null_cause"], "unranked")


class TemporalContext(unittest.TestCase):
    def test_calendar_and_elapsed_positions(self):
        rows = list(query(m.Graph(ROOT), "date", "amar-a-a-si", ["P100160", "P380037"]))
        direct, elapsed = rows
        self.assertEqual(direct["value"]["day"], 20)
        self.assertTrue(direct["context"]["date_applicability"])
        self.assertEqual(direct["context"]["dependent_dates"], [])
        context = elapsed["context"]
        self.assertEqual(context["date_applicability"], [])
        start, offset = context["dependent_dates"]
        self.assertEqual(start["value"]["relation"], "at_start")
        self.assertEqual(offset["value"]["base_ref"], start["value"]["id"])
        self.assertEqual(offset["value"]["offset"], {"value": "20", "unit": "day"})
        for link in context["dependent_date_links"]:
            self.assertEqual(link["value"]["ref"], offset["value"]["id"])
            self.assertIn(link["pointer"], context["branches_by_pointer"])
        self.assertTrue(context["dependent_date_links"])
        self.assertIn(offset["pointer"], context["qualifications_by_pointer"])

    def test_unresolved_bases_and_shared_endpoints(self):
        from query_examples import _date_context

        dates = [
            dict(id="span", start_ref="a", end_ref="b"),
            dict(id="b", base_ref="a"),
            dict(id="a"),
            dict(id="orphan", base_ref=None),
        ]
        record = dict(
            document=dict(dates=dates),
            entries=[dict(dates=[dict(ref="span"), dict(ref="orphan"), dict(ref=None)])],
        )
        context = _date_context(record, "a")
        self.assertEqual([x["value"]["id"] for x in context["dependent_dates"]], ["span", "b"])
        self.assertEqual([x["value"]["ref"] for x in context["dependent_date_links"]], ["span"])
        self.assertEqual(context["date_applicability"], [])


if __name__ == "__main__":
    unittest.main()
