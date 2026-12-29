"""Short seal legends require source and carrier checks before review."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from enrichment.acquire.edition_audit import compare, seal_formula
from enrichment.acquire.reviewed import seal_comparisons
from enrichment.common import ROOT, read, write
from enrichment.reconcile import Cautions


class SealEditions(unittest.TestCase):
    def test_formula_is_a_screen_only(self):
        a = [["al-la"], ["dub-sar"], ["dumu", "ku5-da"], ["nu-banda3"]]
        b = [["lu2-ulu3"], ["dumu", "bi2-du11-ga"]]
        self.assertEqual(compare(a, b)["comparison"], "variant")
        self.assertEqual(seal_formula(a, b), ["dumu"])
        self.assertEqual(seal_formula(a, b + [["dub-sar"]]), ["dub-sar", "dumu"])
        self.assertEqual(seal_formula(a, [["other", "name"]]), [])
        for control in ([["dumu"]], [["dumu", "dub-sar"]], [["dumu", "ku5-da"]], a):
            self.assertIsNone(seal_formula(a, control))

    def test_changed_sources_do_not_activate_review(self):
        p, carrier, symbol = "P458149", "P202272", "S005439"
        def replay(**params):
            get = params.get
            audit = dict(source_id=p, details=dict(comparison="variant", member_sha256="member",
                project="epsd2/admin/ur3", seal_screen=dict(symbol=symbol, registered_sha256="seal")))
            ids = [dict(scheme="cdli_seal", value=symbol)]
            link = dict(kind="impressed_on", target=carrier, status="confirmed", reciprocal=True,
                        link_id=get("event", 110735), symbol=symbol)
            now = dict(source_id=p, identifiers=ids, relations=[link],
                       details=dict(inscription=dict(profile=dict(numbered_sha256=get("current", "lines")))))
            old = dict(source_id=p, identifiers=ids, details=dict(atf=dict(numbered_sha256=get("old", "lines"))))
            base = [dict(source_id=p, details=dict(registered_sha256=get("seal", "seal"),
                                                 atf=dict(numbered_sha256="lines"))),
                    dict(source_id=carrier, details=dict(registered_sha256=get("carrier", "tablet")))]
            item = dict(link_id=110735, comparison=get("comparison", "same_normalized_sequence"),
                        target=p, matching_ordinals=[1], status=get("status", "confirmed"),
                        symbol=get("symbol", symbol))
            sections = dict(source_id=carrier, url="carrier",
                            details=dict(registered_sha256="tablet", observations=[item]))
            with TemporaryDirectory() as path:
                root = Path(path)
                for name, rows in (("edition_audit", [audit]), ("girsu", base),
                                   ("seal_sections", [sections]), ("cdli", [now]), ("history", [old])):
                    write(root / (name + ".jsonl.gz"), rows)
                return list(seal_comparisons(root))
        record, = replay()
        self.assertEqual(record["issues"][0]["link_id"], 110735)
        checks = Cautions()
        checks.register(record)
        row = dict(source_id=p, source="oracc", status="asserted")
        self.assertEqual(checks.resource(row, dict(project="epsd2/admin/ur3")), "candidate")
        self.assertEqual(checks.resource(row, dict(project="etcsri")), "asserted")
        for change in (dict(event=1), dict(old="other"), dict(current="other"), dict(seal="other"),
                       dict(carrier="other"), dict(comparison="not_identical"), dict(status="candidate"),
                       dict(symbol="S000001")):
            with self.subTest(change=change):
                self.assertEqual(replay(**change), [])

    def test_registered_composite_and_other_editions_stay_distinct(self):
        audit = {r["source_id"]:r["details"] for r in read(ROOT / "evidence/edition_audit.jsonl.gz")}
        screened = {pid for pid, row in audit.items() if "seal_screen" in row}
        self.assertTrue({"P458149", "P456826", "P455039", "P464026"} <= screened)
        self.assertTrue(screened.isdisjoint({"P454744", "P454858", "P457441", "P511401", "P511547",
                                             "P455838", "P519626"}))
        self.assertEqual(audit["P519626"]["comparison"], "low_overlap")
        self.assertEqual(audit["P456826"]["seal_screen"]["shared_forms"], ["dub-sar", "dumu"])
        linked = next(r for r in read(ROOT / "evidence/oracc.jsonl.gz") if r["source_id"] == "P458399")
        relation, = linked["relations"]
        self.assertEqual((relation["target"], relation["status"]), ("Q004423", "candidate"))
        self.assertEqual([r.get("status") for r in linked["resources"] if r.get("target") == "Q004423"],
                         ["candidate"] * 3)
        self.assertEqual(linked["issues"][0]["exemplar"], "P145132")
