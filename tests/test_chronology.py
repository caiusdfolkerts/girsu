"""Corpus-level checks. A clean checkout builds one temporary index for the suite."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import sqlite3
import tempfile
import unittest

from chronology import Chronology, compare
from chronology.build import DATABASE, PACKAGE, ROOT, build
from chronology.report import coverage


class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.path = DATABASE
        if not cls.path.exists():
            cls.path = Path(cls.temp.name) / "index.sqlite"
            build(cls.path)
        cls.index = Chronology(cls.path)
        cls.addClassCleanup(cls.index.close)

    def obj(self, sid, key, **filters):
        row, = self.index.dates(source_id=sid, date_id=key, **filters)
        return row

    def test_population(self):
        counts = coverage(self.index)
        self.assertEqual(counts["current"], 18409)
        self.assertEqual(counts["objects"], dict(calendar=20033, relative=577, interval=731,
                                                duration=1925, held=1))
        self.assertEqual(counts["document_formula_sources"], 11068)
        self.assertEqual(counts["document_years"], dict(
            one_number=8584, several_numbers=2119, none=365, one_with_unplaced_or_missing=27,
            one_all_objects_clear=6552, several_on_one_object=2096))
        self.assertEqual(counts["simple_oracc"], 9191)
        self.assertEqual(counts["cdli_2026_references"], dict(
            sources=18409, nonempty=16718, with_alternatives=515,
            shared=18399, changed=386, newly_filled=334,
            uncertain_provenience=314, uncertain_period=2, period_comments=55,
            school_text=15, flagged_fake=2))
        self.assertEqual(counts["audit"], dict(formula_objects=12785, controls=1311,
                                               concordance=1311, comparable=1277,
                                               agreement=1270, urbilum=162, both_retained=162))
        self.assertEqual(sum(counts["attachments"].values()), 124114)
        self.assertEqual(counts["unresolved_links"], 267)
        self.assertEqual(sum(counts["formulas"].values()), 13814)
        self.assertEqual(sum(counts["named_months"][s] for s in ("possible", "established", "unresolved")), 13040)

    def test_reviewed_month_evidence(self):
        for name in ("month_context", "month_segments"):
            with (PACKAGE / "refs" / f"{name}.tsv").open(encoding="utf-8") as stream:
                for rule in csv.DictReader(stream, delimiter="\t"):
                    sid = rule["source_id"]
                    objects = list(self.index.dates(source_id=sid))
                    self.assertEqual({row["version_hash"] for row in objects}, {rule["version_hash"]})
                    forms = {row["month_name"] for row in objects}
                    if name == "month_context":
                        self.assertTrue(set(rule["reviewed_forms"].split("|")) <= forms)
                        self.assertIn(rule["catalogue_row"], {c["locator"] for c in self.index.catalogues(sid)
                                                              if c["authority"] == "cdli"})
                    else:
                        self.assertIn(rule["reviewed_form"], forms)
                        self.assertIn("OR22." + sid, rule["source"])

    def test_individual_editions(self):
        for sid, key, month, external_id in (
            ("P106978", "date1", 3, "032290"), ("P112881", "date1", 6, "013646"),
            ("P116688", "date1", 2, "024798"), ("P127286", "date1", 2, "002118"),
            ("P127824", "date26", 4, "012661"), ("P132759", "date5", 2, "043937"),
            ("P406415", "date1", 12, "174541"),
        ):
            row = self.obj(sid, key, month=month, month_status="possible")
            self.assertIn("BD26." + external_id, row["readings"][0]["month_source"])
            self.assertEqual(row["readings"][0]["certainty"], "possible")
        self.obj("P116575", "date1", month=None)
        disputed = self.obj("P202862", "date1", ruler="SH", year=42, certainty="possible")
        self.assertIn("Ozaki", disputed["readings"][0]["year_source"])
        origin, = self.index.attributed(source_id="P202862", authority="cdli", ruler="AS", year=2)
        self.assertIn("Ozaki", origin["assignments"][0]["date_remarks"])
        self.assertFalse(list(self.index.dates(source_id="P202862", ruler="AS")))

    def test_year_edition_bindings(self):
        from chronology.years import match_source_year, match_year

        with (PACKAGE / "refs/year_editions.tsv").open(encoding="utf-8") as stream:
            rules = list(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual(len(rules), len(list(self.index.dates(year_basis="edition"))))
        for rule in rules:
            sid, version = rule["source_id"], rule["version_hash"]
            date = self.obj(sid, rule["date_id"], year_basis="edition")
            self.assertEqual(date["version_hash"], version)
            self.assertEqual(date["year_formula"], rule["reviewed_form"])
            direct = match_year(date["year_formula"])
            parallel = match_year(rule["edition_form"])
            self.assertTrue(parallel)
            self.assertTrue({h[:2] for h in direct}.isdisjoint(h[:2] for h in parallel))
            for hit in date["readings"]:
                self.assertEqual(hit["year_status"], "possible")
                self.assertEqual(hit["certainty"], "possible")
                self.assertIn(rule["source"], hit["year_source"])
            self.assertEqual(match_source_year(sid, "changed", date["raw"]), direct)
            self.assertEqual(match_source_year(sid, version, dict(date["raw"], id="other")), direct)
            self.assertFalse(match_source_year(sid, version, dict(date["raw"], year_formula=None)))
        disputed = self.obj("P110080", "date1", certainty="possible")
        self.assertEqual({(r["year_basis"], r["ruler"], r["year"]) for r in disputed["readings"]},
                         {("formula", "AS", 9), ("edition", "SH", 28), ("edition", "AS", 8)})
        self.assertFalse(list(self.index.dates(source_id="P110080", certainty="definite")))
        eridu = self.obj("P133462", "date1")
        self.assertEqual(eridu["year_formula"], "mu en eridu{ki} ba-ta")
        self.assertEqual({(r["ruler"], r["year"]) for r in eridu["readings"]},
                         {("SH", 28), ("AS", 8)})
        # A clearer name elsewhere on the same tablet is not an edition of this line.
        self.obj("P315553", "date2", year_status="unresolved")
        self.obj("P108785", "date6", year=33, year_basis="edition")

    def test_nisaba_editions_use_the_earlier_word_references(self):
        simurrum = {("SH", 25), ("SH", 32), ("SH", 44), ("IS", 3)}
        for sid, old, expected in (("P362009", "P518150", {("SH", 46)}),
                                   ("P362256", "P517645", simurrum),
                                   ("P362279", "P517666", simurrum)):
            linked, = [c for c in self.index.catalogues(sid)
                       if c["authority"] == "oracc" and c["match_by"] == "publication"]
            self.assertEqual(linked["original_id"], old)
            self.assertFalse(list(self.index.sources(source_id=old)))
            date = self.obj(sid, "date1", year_basis="edition", certainty="possible")
            self.assertEqual({(r["ruler"], r["year"]) for r in date["readings"]}, expected)
            for hit in date["readings"]:
                self.assertIn("OR22." + old + ".", hit["year_source"])
        self.obj("P361954", "date1", year_status="unresolved")
        self.obj("P361792", "date1", month_status="unresolved", year=48)

    def test_all_interval_gaps(self):
        from collections import Counter
        from fractions import Fraction

        counts = Counter()
        for row in self.index.dates(kind="interval"):
            result = self.index.interval(row["source_id"], row["date_id"])
            gap = result["gap"]
            if gap:
                counts[gap["basis"]] += 1
                self.assertGreaterEqual(Fraction(gap["value"]), 0)
                if not gap["qualified"]:
                    for item in (result["interval"], result["start"], result["end"]):
                        self.assertTrue(all(r["certainty"] == "definite" for r in item["readings"]))
        self.assertEqual(counts, {"regnal_positions": 47, "shared_month_ordinals": 20,
                                  "written_month_ordinals": 14, "relative": 1})

    def test_query_cli(self):
        def run(*options):
            return subprocess.run([sys.executable, "-m", "chronology", "query", "--db", str(self.path),
                                   *options], cwd=ROOT, capture_output=True, text=True)
        for group, filters in [
                ("sources", ["--source-id", "P128474", "--start", "SH38", "--end", "SS05"]),
                ("sources", ["--source-id", "P130358", "--via", "start", "--month", "2",
                             "--via-id", "date3", "--role", "service_period"]),
                ("dates", ["--source-id", "P116398", "--month", "11", "--intercalary"]),
                ("dates", ["--source-id", "P133462", "--year-basis", "edition",
                           "--evidence-kind", "calendar", "--ruler", "AS"]),
                ("entries", ["--source-id", "P361899", "--role", "reference_date", "--limit", "1"]),
                ("attributed", ["--source-id", "P204239", "--authority", "oracc", "--ruler", "IS",
                                "--external-id", "055101", "--date", "IS01 - 11 - 00"])]:
            p = run(group, *filters)
            self.assertEqual(p.returncode, 0, p.stderr)
            row, = map(json.loads, p.stdout.splitlines())
            self.assertEqual(row if group == "sources" else row["source_id"], filters[1])
        self.assertNotEqual(run("dates", "--start", "AS10").returncode, 0)
        self.assertNotEqual(run("entries", "--authority", "oracc").returncode, 0)
        missing = run("dates", "--db", str(Path(self.temp.name) / "missing.sqlite"))
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("chronology build", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)

    def test_closing_and_reference(self):
        sid = "P361899"
        closing = self.obj(sid, "date1", role="document_date")
        earlier = self.obj(sid, "date2", role="reference_date")
        self.assertEqual(compare(earlier, closing), -1)
        for obj, line, ruler, year in ((closing, 14, "AS", 1), (earlier, 11, "SH", 39)):
            hit, = obj["readings"]
            self.assertEqual((hit["ruler"], hit["year"]), (ruler, year))
            self.assertIsNone(obj["year_number"])
            result = self.index.inspect(sid, obj["pointer"])
            self.assertEqual(result["anchors"][0]["spans"][0]["line"], line)
            self.assertEqual(result["anchors"][0]["text"], obj["year_formula"])
        self.assertFalse(list(self.index.entries(source_id=sid, role="entry_date")))
        entries = list(self.index.entries(source_id=sid, role="reference_date", ruler="SH", year=39))
        self.assertEqual(len(entries), 4)
        self.assertEqual(self.index.inspect(sid, entries[0]["pointer"])["value"]["id"], entries[0]["entry_id"])

    def test_explicit_interval_and_base_links(self):
        periods = dict(source_id="P130358", role="service_period")
        self.assertFalse(list(self.index.entries(**periods, month=2)))
        start = list(self.index.entries(**periods, via="start", month=2, certainty="definite"))
        end = list(self.index.entries(**periods, via="end", month=10))
        self.assertEqual(len(start), 306)
        self.assertEqual(start, end)
        self.assertFalse(list(self.index.entries(**periods, via="end", month=2)))
        self.assertFalse(list(self.index.entries(**periods, via="start", via_id="date2")))
        first, = self.index.dates(**periods, via="start", via_id="date3")
        self.assertEqual(first["date_id"], "date1")
        parent, = self.index.dates(**periods, start_ref="date1", end_ref="date2")
        self.assertEqual(parent["date_id"], "date3")

        # A clear coordinate cannot cancel the qualification on the interval.
        close = dict(source_id="P318006", role="document_date", via="end", year=48, month=4)
        self.assertFalse(list(self.index.sources(**close, certainty="definite")))
        boundary, = self.index.dates(**close, certainty="possible")
        self.assertEqual(boundary["readings"][0]["certainty"], "definite")
        self.assertEqual(boundary["readings"][0]["match_certainty"], "possible")
        self.assertEqual(len(list(self.index.entries(**close))), 243)

        relative = dict(source_id="P115682", role="reference_date", ruler="AS")
        self.assertEqual(list(self.index.entries(**relative, year=1)),
                         list(self.index.entries(**relative, via="base", year=2)))
        self.assertFalse(list(self.index.entries(**relative, year=2)))
        with self.assertRaises(ValueError):
            list(self.index.entries(via="unknown"))
        with self.assertRaises(TypeError):
            list(self.index.entries(via_id="date1"))

    def test_joint_catalogue_supplement(self):
        origin, = self.index.attributed(source_id="P361899", authority="oracc_extra")
        item, = origin["assignments"]
        self.assertEqual((item["ruler"], item["year"], item["external_id"]), ("AS", 1, "204757"))
        self.assertFalse(list(self.index.attributed(source_id="P361899", authority="oracc", match_by="direct")))
        group, = self.index.attributed(source_id="P362236", authority="oracc_extra")
        self.assertEqual({(a["ruler"], a["year"]) for a in group["assignments"]},
                         {("SH", 44), ("IS", 3)})
        self.assertTrue(all(a["raw"] == "SH44//IS03+ - 00 - 00" for a in group["assignments"]))
        self.assertFalse(list(self.index.attributed(source_id="P362236", start="SH45", end="IS02")))
        # The supplement agrees with the recorded festival. The other
        # two catalogues still give XI, retained solely as attributions.
        self.obj("P499198", "date1", month=7)
        self.assertFalse(list(self.index.dates(source_id="P499198", month=11)))
        group, = self.index.attributed(source_id="P499198", month=11)
        self.assertEqual({a["authority"] for a in group["assignments"]}, {"cdli", "bdtns"})

    def test_all_indirect_entry_searches(self):
        # Reconstruct the expected paths from the raw default objects.
        db = self.index.db
        dates = {(s, k): json.loads(raw) for s, k, raw in db.execute(
            "SELECT source_id,date_id,raw FROM temporal JOIN document USING(source_id) WHERE current")}
        links = list(db.execute("SELECT source_id,entry_id,date_id FROM attachment "
                                "JOIN document USING(source_id) WHERE current"))
        for via, count in (("start", 5035), ("end", 4724), ("base", 1663)):
            expected = set()
            for sid, entry, key in links:
                target = dates.get((sid, key), {}).get(via + "_ref")
                if (sid, target) in dates:
                    expected.add((sid, entry))
            hits = [(r["source_id"], r["entry_id"]) for r in self.index.entries(via=via)]
            self.assertEqual(len(hits), count)
            self.assertEqual(hits, sorted(expected))

    def test_indirect_identifiers(self):
        previous, = self.index.attributed(original_id="P518044", match_by="publication",
                                          link_ref="Nisaba 33, 0869", ruler="AS", year=1)
        self.assertEqual(previous["source_id"], "P361899")
        self.assertEqual({a["authority"] for a in previous["assignments"]}, {"cdli", "bdtns", "oracc"})
        self.assertFalse(list(self.index.attributed(source_id="P361899", authority="bdtns",
                                                    match_by="direct", year=1)))
        # A newer blank origin cannot erase older proposals.
        options, = self.index.attributed(source_id="P361961", match_by="publication", authority="bdtns")
        self.assertEqual({a["year"] for a in options["assignments"]}, {26, 31})
        self.assertFalse(list(self.index.attributed(source_id="P361961", authority="oracc_extra")))
        for sid in ("P361799", "P362379"):
            group, = self.index.attributed(source_id=sid)
            self.assertTrue(all("id_conflict:CDLI-109343" in a["flags"] for a in group["assignments"]))
        self.assertFalse(list(self.index.attributed(source_id="P362379", year=47)))
        identifier, = self.index.attributed(source_id="P498572", match_by="identifier", year=10)
        self.assertEqual(identifier["assignments"][0]["original_id"], "")
        self.assertEqual(identifier["assignments"][0]["link_ref"], "cdli:320342")
        equality, = self.index.attributed(source_id="P127678", scope="equivalence", year=3)
        self.assertEqual(equality["assignments"][0]["original_id"], "P127678 = P275200")
        self.assertFalse(list(self.index.attributed(source_id="P275200", year=3)))
        self.assertIsNone(equality["assignments"][0]["dates_referenced"])
        raw, = self.index.attributed(source_id="P362259", authority="bdtns", match_by="publication")
        self.assertIsNone(raw["assignments"][0]["day"])
        self.assertIn("day:unparsed", raw["assignments"][0]["flags"])

    def test_conflicting_catalogue_identifiers(self):
        readings, = self.index.attributed(source_id="P499305", authority="bdtns", match_by="identifier")
        self.assertEqual({(r["ruler"], r["year"], r["month"]) for r in readings["assignments"]},
                         {("SH", 45, 11), ("AS", 2, 10)})
        self.assertFalse(list(self.index.attributed(source_id="P499305", authority="bdtns",
                                                    ruler="AS", month=11)))
        for n in range(4):
            rows = self.index.catalogues(f"P{499308 + n}")
            self.assertEqual([r["external_id"] for r in rows if r["authority"] == "bdtns"],
                             [str(195019 + n)])
            self.assertEqual([r["external_id"] for r in rows if r["authority"] == "cdli"],
                             [f"bdtns:{194519 + n}"])
        matched, = self.index.attributed(source_id="P377959", external_id="173098", day=27)
        self.assertEqual(matched["assignments"][0]["link_ref"], "cdli:213395")

    def test_multi_month_account(self):
        rows = list(self.index.dates(source_id="P320461"))
        self.assertEqual(len(rows), 160)
        self.assertEqual({r["month"] for d in rows for r in d["readings"] if r["year"] == 8},
                         {2, 3, 7, 8, 9})
        self.assertEqual(self.obj("P320461", "date1")["readings"][0]["certainty"], "possible")
        gap = self.index.interval("P320461", "date79")["gap"]
        self.assertEqual((gap["basis"], gap["value"]), ("shared_month_ordinals", "8"))
        self.assertEqual(self.index.interval("P131488", "date3")["gap"]["value"], "3")
        self.assertIsNone(self.index.interval("P102052", "date9")["gap"])

    def test_catalogue_disagreement(self):
        sid = "P204239"
        row = self.obj(sid, "date1", ruler="AS", year=1, month=11, certainty="definite")
        self.assertEqual(row["year_formula"], "mu {d}amar-{d}suen lugal")
        self.assertFalse(list(self.index.dates(source_id=sid, ruler="IS")))
        group, = self.index.attributed(source_id=sid)
        self.assertEqual({r["authority"]: r["ruler"] for r in group["assignments"]},
                         {"bdtns": "IS", "oracc": "IS", "cdli": "AS"})
        self.obj("P100619", "date1", ruler="SH", year=35, certainty="possible")
        self.assertFalse(list(self.index.dates(source_id="P100619", year=36)))
        self.assertTrue(list(self.index.attributed(source_id="P100619", authority="cdli", year=36)))

    def test_cdli_references_are_not_origins(self):
        references = dict(authority="cdli_2026", scope="referenced")
        self.assertFalse(list(self.index.attributed(authority="cdli_2026")))
        for sid, old, new in (("P204603", ("AS", 4), ("SH", 43)),
                              ("P205328", ("SS", 2), ("SS", 3))):
            origin, = self.index.attributed(source_id=sid, authority="cdli")
            ref, = self.index.attributed(source_id=sid, **references)
            for record, coordinate in ((origin, old), (ref, new)):
                a, = record["assignments"]
                self.assertEqual((a["ruler"], a["year"]), coordinate)
            self.assertIsNone(ref["assignments"][0]["date"])
            self.obj(sid, "date1", ruler=new[0], year=new[1])
        conflict, = self.index.attributed(source_id="P362379", year=47, month=6, **references)
        self.assertIn("id_conflict:CDLI-109343", conflict["assignments"][0]["flags"])
        self.assertFalse(list(self.index.dates(source_id="P362379", year=47)))

    def test_cdli_qualifications(self):
        references = dict(authority="cdli_2026", scope="referenced")
        days, = self.index.attributed(source_id="P111300", month=7, **references)
        self.assertEqual([(a["day"], "exceptional_day" in a["flags"]) for a in days["assignments"]],
                         [(28, False), (29, False), (30, False), (31, True), (32, True)])
        self.assertIn("?", days["assignments"][-1]["flags"])
        for sid in ("P117152", "P127824", "P128061"):
            ref, = self.index.attributed(source_id=sid, **references)
            last = ref["assignments"][-1]
            self.assertEqual(len(last["dates_referenced"]), 255)
            self.assertEqual([a for a in ref["assignments"] if "possibly_truncated" in a["flags"]], [last])
        row, = self.index.attributed(source_id="P134572", provenience="Nippur (mod. Nuffar)", **references)
        self.assertEqual(row["assignments"][0]["is_provenience_uncertain"], 1)
        self.obj("P134572", "date1", calendar="Girsu", month=8, month_status="possible")
        self.assertIn("cdli_2026:is_artifact_fake", self.obj("P202427", "date1")["issues"])

    def test_cdli_cautions_outside_boolean_fields(self):
        row, = (r for r in self.index.catalogues("P128427") if r["authority"] == "cdli_2026")
        self.assertEqual((row["is_period_uncertain"], row["period_comments"]), (0, "period uncertain"))
        raw = self.obj("P128427", "date1", ruler="SH", year=1, year_status="established",
                       certainty="possible")
        self.assertIn("cdli_2026:period_comments", raw["issues"])
        row, = (r for r in self.index.catalogues("P143202") if r["authority"] == "cdli_2026")
        self.assertEqual((row["is_provenience_uncertain"], row["provenience_comments"]), (0, "Lagash ?"))
        self.assertTrue(list(self.index.dates(source_id="P143202", calendar="Girsu", month=8,
                                             month_status="possible")))

    def test_cdli_reference_exceptions(self):
        for name in ("cdli", "cdli_2026"):
            filters = dict(authority=name, scope="referenced")
            source, = self.index.attributed(source_id="P206300", month=11, **filters)
            self.assertEqual([(a["raw"], a["intercalary"]) for a in source["assignments"]],
                             [("00.00.11.00", 0), ("00.00.11.00d", 1)])
            source, = self.index.attributed(source_id="P234838", **filters)
            date, = source["assignments"]
            self.assertEqual((date["ruler"], date["year"], date["month"]), ("SS", 3, 7))
        origin, = self.index.attributed(source_id="P234838", authority="cdli")
        date, = origin["assignments"]
        self.assertEqual((date["raw"], date["year"], date["month"]), ("07.00", None, None))

    def test_catalogue_raw_token_and_origin(self):
        filters = dict(source_id="P128430", authority="cdli", scope="referenced")
        group, = self.index.attributed(**filters, date="Šulgi.07.10.00 ?", raw="Šulgi.04.00.00")
        item, = group["assignments"]
        self.assertEqual(item["year"], 4)
        self.assertFalse(list(self.index.attributed(**filters, raw="Šulgi.04.00.00", year=7)))

    def test_discrete_and_paired(self):
        sid = "P128474"
        row = self.obj(sid, "date1")
        self.assertEqual({(r["ruler"], r["year"], r["month"]) for r in row["readings"]},
                         {("SH", 38, 10), ("SS", 5, 11)})
        self.assertFalse(list(self.index.dates(source_id=sid, ruler="SS", month=10)))
        self.assertFalse(list(self.index.dates(source_id=sid, start="SH39", end="SS04")))
        selected = self.obj(sid, "date1", start="SS05", end="SS05")
        self.assertEqual(selected["readings"][0]["certainty"], "possible")
        self.assertIsNone(compare(selected, selected))
        self.assertEqual(list(self.index.sources(source_id=sid, start="SH38", end="SS05")), [sid])
        self.assertNotEqual(len(row["readings"]), len(list(self.index.dates(source_id=sid))))
        external, = self.index.attributed(source_id="P117638", authority="bdtns")
        self.assertEqual({(a["ruler"], a["year"]) for a in external["assignments"]},
                         {("SH", 25), ("SH", 32), ("SH", 44), ("IS", 3)})

    def test_no_double_count(self):
        sid = "P203222"
        entries = list(self.index.entries(source_id=sid))
        self.assertEqual(len(entries), len({e["entry_id"] for e in entries}))
        self.assertEqual(len(entries), len({a["entry_id"] for a in self.index.attachments(sid)}))
        d = self.obj(sid, "date1", calendar="Drehem", month=4)
        self.assertEqual(len(d["readings"]), 2)
        formula = d["readings"][0]["standard_formula"]
        self.assertEqual(self.obj(sid, "date1", standard_formula=formula)["raw"], d["raw"])

    def test_ordinal_exceptions(self):
        for day in (28, 29, 30, 31, 32):
            d = self.obj("P111300", f"date{day - 26}", role="entry_date", day=day, precision="day")
            self.assertIsNone(d["readings"][0]["month"])
            self.assertEqual("exceptional_day" in d["issues"], day > 30)
        self.assertFalse(list(self.index.dates(source_id="P111300", month=7, day=31)))
        self.assertIsNone(self.obj("P500263", "date3", month=13)["readings"][0]["intercalary"])
        self.assertIn("day_one_offset_base", self.obj("P132639", "date1")["issues"])
        self.assertFalse(list(self.index.dates(source_id="P114895", year_number=1, year=1)))

    def test_default_and_evidence(self):
        held = self.obj("P128491", "date2", kind=None)
        self.assertEqual(held["evidence_kind"], "calendar")
        suppressed = self.obj("P141925", "date1", evidence_formula="mu dumu-lugal an-sza-sze3 ba-du")
        self.assertIsNone(suppressed["year_formula"])
        self.assertIsNone(suppressed["readings"][0]["year"])
        self.assertTrue(self.index.inspect("P141925", suppressed["pointer"])["branches"])
        self.assertNotIn("year_formula", self.obj("P111300", "date2")["raw"])
        held_day = self.obj("P317482", "date1", evidence_day=27)
        self.assertIsNone(held_day["day"])
        self.assertFalse(list(self.index.dates(source_id="P317482", day=27)))

    def test_lettered_and_disputed_years(self):
        row = self.obj("P128418", "date1", ruler="UN", precision="ruler", year_status="unplaced")
        self.assertIsNone(row["readings"][0]["position"])
        self.assertFalse(list(self.index.dates(source_id="P128418", start="UN01", end="UN18")))
        self.obj("P202579", "date1", ruler="SH", year=6, certainty="possible")
        self.obj("P202579", "date1", ruler="UN", year=None, certainty="possible")
        self.assertEqual(len(list(self.index.dates(source_id="P108468", year=44))), 4)
        self.assertEqual({(r["ruler"], r["year"]) for r in self.obj("P109379", "date1")["readings"]},
                         {("AS", 6), ("IS", 3), ("IS", 5)})

    def test_qualified_and_clear_links_overlap(self):
        filters = dict(source_id="P104874", role="document_date")
        self.obj("P104874", "date1", role="document_date", certainty="definite")
        self.obj("P104874", "date1", role="document_date", certainty="possible")
        self.assertEqual(len(list(self.index.dates(**filters, date_id="date1"))), 1)
        self.assertEqual(len(list(self.index.entries(source_id="P203701", role="document_date"))), 6)

    def test_catalogue_insertion_and_day(self):
        self.obj("P116398", "date1", month=11, intercalary=True)
        for authority, leap in (("oracc", False), ("cdli", True)):
            group, = self.index.attributed(source_id="P116398", authority=authority, month=11, intercalary=leap)
            self.assertEqual(len(group["assignments"]), 1)
        self.obj("P110988", "date1", day=19)
        self.assertFalse(list(self.index.dates(source_id="P110988", day=9)))
        self.assertEqual(len(list(self.index.attributed(source_id="P110988", day=9))), 1)

    def test_qualified_association(self):
        filters = dict(source_id="P110296", role="entry_date", entry_id="e3")
        self.assertFalse(list(self.index.entries(**filters, certainty="definite")))
        row, = self.index.dates(**filters, certainty="possible")
        self.assertEqual(row["readings"][0]["match_certainty"], "possible")
        self.assertIsNone(compare(row, row))
        self.assertEqual(len(list(self.index.entries(**filters, certainty="possible"))), 1)
        links = list(self.index.attachments("P110296", entry_id="e3", role="entry_date"))
        self.assertIn("q121/role", links[0]["issues"])
        parent = dict(source_id="P205624", role="document_date")
        self.assertFalse(list(self.index.entries(**parent, certainty="definite")))
        self.assertEqual(len(list(self.index.entries(**parent, certainty="possible"))), 3)
        link, = self.index.attachments("P205624", entry_id="e1")
        self.assertIn("scope:q6/dates", link["issues"])

    def test_notizia_table_11(self):
        # Audit 07's 39 single-quantity loans, checked against Notizia 2022
        # pp. 178–83. A source hit does not require joining two objects.
        loans = {
            7: "P380347",
            9: "P381311 P381418 P500249 P116603 P116604 P374567 P122885 P131438",
            10: ("P320122 P204225 P204233 P108457 P500250 P123020 P109942 P116149 P118327 "
                 "P321137 P204217 P204219 P204228 P355936 P355947 P355957 P361886 P378524 "
                 "P378937 P131127 P131432 P131434 P131436 P131437 P131439 P131440"),
            11: "P204295 P321092 P204296 P204294",
        }
        split = {"P122885", "P355947", "P355957"}
        bare = {"P131127"}  # Amar-Suen without lugal, also in BDTNS 035764.
        role = dict(role="document_date")
        year = dict(ruler="AS", year=1)
        for month, codes in loans.items():
            sample = set(codes.split())
            expected = sample - split - bare
            slot = dict(calendar="Girsu", month=month, intercalary=False)
            self.assertEqual(sample & set(self.index.sources(**role, **year)), sample - bare)
            self.assertTrue(sample <= set(self.index.sources(**role, **slot)))
            self.assertEqual(sample & set(self.index.sources(**role, **year, **slot)), expected)
            origins = self.index.attributed(**year, month=month, match_by="direct")
            self.assertTrue(sample <= {r["source_id"] for r in origins})

    def test_sel_tablet_identity(self):
        # Same numbered lines, different P-numbers. The older CDLI VIII
        # cannot establish the use of Ur's calendar in the bound text.
        warning = "id_conflict:Notizia-2022-t10"
        row = self.obj("P320170", "date1", certainty="possible")
        self.assertIn(warning, row["issues"])
        hit, = row["readings"]
        self.assertEqual((hit["ruler"], hit["year"], hit["month"]), ("SH", 48, 7))
        origin, = self.index.attributed(source_id="P320170", authority="cdli", month=8)
        self.assertIn(warning, origin["assignments"][0]["flags"])
        other = self.obj("P202272", "date1", certainty="definite", month=7)
        self.assertNotIn(warning, other["issues"])

    def test_roles_and_relative(self):
        row = self.obj("P132285", "date2", kind="relative", role="service_period")
        self.assertIsNone(row["readings"][0]["year"])
        self.assertNotIn("offset", row["raw"])
        self.obj("P115682", "date2", ruler="AS", year=1, precision="year")
        self.obj("P116548", "date3", ruler="SH", year=48)
        self.obj("P283812", "date2", ruler="SH", year=41, year_basis="relative")
        self.assertIn("qualified_base:date1", self.obj("P203940", "date2")["issues"])
        self.assertFalse(list(self.index.orderings("P123118")))
        self.assertIn(("date3", "date7", "<"), [(r["earlier"], r["later"], r["comparison"])
                                              for r in self.index.orderings("P108515")])

    def test_offsets_and_duration(self):
        computed = [r for r in self.index.orderings("P119659") if r["rule"] == "same_unit_offset_closure"]
        self.assertEqual({r["gap"] for r in computed}, {"8", "23", "15"})
        self.assertIsNone(self.index.interval("P127824", "date7")["gap"])
        self.assertIsNone(self.index.interval("P204799", "date4")["end"])
        self.assertEqual(self.index.interval("P110732", "date3")["gap"]["value"], "1")
        row = self.obj("P114796", "date10", kind="duration")
        measure = self.index.inspect("P114796", row["measurement_pointer"])["value"]
        self.assertEqual(measure["adopted"]["components"], {"month": "4", "u4": "-1"})

    def test_conflicting_order(self):
        result = self.index.interval("P374211", "date3")
        self.assertIsNone(result["gap"])
        self.assertIsNone(compare(result["start"], result["end"]))
        self.assertIn("coordinate_conflict", result["interval"]["issues"])

    def test_reader_boundaries(self):
        with self.assertRaises(ValueError):
            list(self.index.dates(start="IS02", end="SH01"))
        with self.assertRaises(TypeError):
            list(self.index.attachments("P111300", start="IS02"))
        with self.assertRaises(TypeError):
            list(self.index.dates(typo="SH"))
        with self.assertRaises(sqlite3.OperationalError):
            self.index.db.execute("DELETE FROM document")
        self.assertFalse(list(self.index.catalogues("P110939")))
        with Chronology(self.path, include_archival=True) as full:
            self.assertTrue(full.catalogues("P110939"))

    def test_unrelated_destination_survives(self):
        dest = Path(self.temp.name) / "unrelated"
        dest.write_text("unrelated file", encoding="utf-8")
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            build(dest)
        self.assertEqual(dest.read_text(encoding="utf-8"), "unrelated file")
