from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from enrichment.acquire.measurements import audit, compare, comparison, lengths, qualify, reviewed
from enrichment.common import write


class Measurements(unittest.TestCase):
    def test_explicit_units(self):
        for text, result in [
                ("3 cm × 28.5 mm", [30,28.5]), ("5,2х3,6 см", [52,36]),
                ("6 1/8 × 3 1/2 × 9/16 in", [155.575,88.9,14.2875]),
                ("4⅜ × 2 in", [111.125,50.8]), ("96 X 45 X 22 MM", [96,45,22]),
                ({"height":"122", "width":"71", "unit":"mm"}, [122,71]),
                ({"length":["3.75in"],"width":["6.50in"]}, [95.25,165.1]),
                ([{"type":"Largeur","value":"3,7","unit":"cm"},
                  {"type":"Hauteur","value":"4,3","unit":"cm"}], [43,37])]:
            self.assertEqual(lengths(text), result, text)

    def test_keep_unknown_units_uncertainty_and_parts_out(self):
        for value in ["44×37×16", "7? × 3 cm", "7+ × 3 × 2 mm", "0 × 35 cm",
                      "3 cm × 2 × 4 mm", "14 × 1/0 in", "S. 1.8 cm",
                      {"height":44,"width":37}, {"width":"30 mm","thickness":"15 mm"},
                      {"length":["1cm","3cm"], "width":["1cm"]},
                      [{"type":"Hauteur","note":"enveloppe","value":"4,4","unit":"cm"},
                       {"type":"Largeur","value":"3,7","unit":"cm"}]]:
            self.assertIsNone(lengths(value), value)

    def test_diagnostics_are_orientation_independent(self):
        self.assertEqual(compare([45,80],[80,45,15]), "equal_sorted")
        self.assertEqual(compare([45,80],[80,46]), "within_2_mm")
        self.assertEqual(compare([45,80],[80,180]), "large_difference")
        self.assertEqual(compare([120,69],[124,66]), "different")

    def test_round_tablets_compare_matching_axes_only(self):
        hlc = dict(axes=["diameter", "centre thickness", "edge thickness"], mm=[69.85,25.4,12.7])
        isac = dict(axes=["diameter", "thickness"], mm=[69,28])
        cdli = dict(original={"height":69, "width":69, "thickness":28}, mm=[69,69,28])
        self.assertEqual(comparison(hlc, cdli), {"result":"different", "axes":["thickness"]})
        self.assertEqual(comparison(hlc, isac)["axes"], ["diameter", "thickness"])
        self.assertIsNone(comparison(hlc, dict(original={"length":6.9,"width":2.8}, mm=[69,28])))
        changed = comparison(dict(axes=["diameter", "centre thickness"], mm=[107.95,28.575]),
                             dict(isac, mm=[110,36]))
        self.assertEqual(changed["differing_axes"], ["thickness"])
        self.assertEqual(comparison(dict(mm=[150,100,14]), dict(mm=[98,152,29]))["differing_axes"],
                         ["thickness"])

    def test_review_is_bound_to_matching_readings(self):
        rows = [dict(source="american_haverford", mm=[152.4,101.6,28.575]),
                dict(source="american_isac", mm=[154,109,136]),
                dict(source="ebl", mm=[154,109,136]), dict(source="cdli", mm=[159,106,30])]
        self.assertIsNone(qualify("P109969", rows, {}))
        rows[-1]["mm"][-1] = 29
        self.assertIn("13.6 cm", qualify("P109969", rows, {}))
        self.assertEqual([r.get("disputed_axis") for r in rows], [None, "thickness", "thickness", None])
        self.assertNotIn("status", rows[0])

    def test_part_scopes_and_qualified_cased_report(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            for source, value, details in [
                ("cdli", "33 × 30 × 15 mm", {}), ("ebl", "4.5 × 4.16 × 2.4 cm", {}),
                ("literature_pages", "45 × 41.6 mm, maximum thickness 24 mm, average edge thickness 13 mm",
                 dict(scan_id="babyloniantablet00pinc", printed_item="29", physical_notes="Possibly cased.")),
                ("other", "70 × 83 mm", {"measurement_scope":"envelope"})]:
                row = dict(source_id="P105740", source=source, status="confirmed", details=details,
                           object={"dimensions":value})
                write(folder/(source+".jsonl.gz"), [row])
            row, = audit(folder, defaultdict(Counter))
            self.assertNotIn("issues", row)
            self.assertNotIn("comparisons", row["details"])
            cdli, ebl, printed = row["details"]["readings"]
            self.assertIn("unspecified", cdli["part_note"])
            self.assertIn("unspecified", ebl["part_note"])
            self.assertEqual(printed["measured_part"], "probably cased object")
            self.assertIn("13 mm", printed["original"])

    def test_exclude_unmatched_or_historical_pairs(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            common = {"source_id":"P000001", "status":"confirmed"}
            for source, value, options in [
                ("cdli", "3 × 4 cm", {}), ("bdtns", "40×30", {}),
                ("other", "45 × 55 mm", {"status":"candidate"}),
                ("part", "20 × 48 mm", {"scope":"component"}),
                ("history", "30 × 40 mm", {"scope":"historical"})]:
                write(folder/(source+".jsonl.gz"), [dict(common, source=source,
                      object={"dimensions":value}, **options)])
            row, = audit(folder, defaultdict(Counter))
            first, bare = row["details"]["readings"]
            self.assertEqual((first["source"],first["mm"]),("cdli",[30,40]))
            self.assertEqual(bare["same_digits_as"], [0])
            self.assertNotIn("mm", bare)
            self.assertNotIn("issues", row)

    def test_changed_observation_invalidates_review(self):
        record = [{"source":"carmentis","mm":[18,245,45]}, {"source":"cdli","mm":[180,245,45]}]
        self.assertIn("Pinches", reviewed("P100890",record))
        record[0]["mm"][0] = 180
        self.assertIsNone(reviewed("P100890",record))

    def test_disputed_object_and_single_axis_are_distinct(self):
        for flags, axis in (({}, "width"), ({"disputed_mark":"LB.2779"}, None)):
            ebl = dict(source="ebl", mm=[155,12.8,32], **flags)
            rows = [ebl, dict(source="cdli", mm=[156,128]), dict(source="europe_melcom", mm=[156,128])]
            note = qualify("P368705", rows, {})
            self.assertIn("1.28 cm", note)
            self.assertEqual(ebl["status"], "candidate")
            self.assertEqual(ebl.get("disputed_axis"), axis)
            self.assertEqual("P543413" in note, bool(flags))
            self.assertTrue(all("status" not in other for other in rows[1:]))
