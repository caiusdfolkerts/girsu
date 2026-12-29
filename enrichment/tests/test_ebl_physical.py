"""Direct descriptions and older eBL query snapshots in the same record."""
from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

from enrichment.acquire import ebl, ebl_index
from enrichment.objects import sections
from enrichment.tests.test_ebl import fragment
from enrichment.tests.test_objects import evidence, identifier


class PhysicalDescriptions(unittest.TestCase):
    def test_explicit_form_precedes_incidental_tablet(self):
        examples = {
            "Bulla. Tag for tablet basket.": "bulla",
            "Label or tag in form of a cuneiform tablet in portrait format.": "label or tag in tablet form",
            "Clay tablet. Label from a tablet basket.": "tablet basket label",
            "Clay docket with two lines.": "docket",
            "Cylinder seal. Two figures.": "cylinder seal",
            "Two clay tablets each inscribed.": "two tablets",
            "Large fragment of a multi-column tablet.": "tablet fragment",
            "Upper half of a tablet.": "upper half of tablet",
            "Clay tablet. Case of 123; fragment; sealed.": "tablet case fragment",
            "Clay tablet. Wood; fragment of case; sealed": "tablet case fragment",
            "Clay tablet; envelope": "envelope",
            "Tablet with fragment from an envelope.": "tablet with envelope fragment",
            "Part of a clay tablet in part of a case with inscription.": "part of tablet in part of case",
            "Clay tablet. Letter, nu-tag-tag.": "tablet",
            "Tablet. The envelope of this tablet is LB 0270.": "tablet",
            "Tablet. Not case of tablet 123.": "tablet",
        }
        for description, kind in examples.items():
            with self.subTest(description=description):
                self.assertEqual(ebl.physical_facts(description)["object_type"], kind)
        obj = ebl.physical_facts("Clay docket or sealing impressed with two seals.")
        self.assertEqual((obj["object_type"], obj["object_type_status"]), ("docket or sealing", "candidate"))

    def test_observations_do_not_imply_other_carriers_or_destruction(self):
        facts = ebl.physical_facts
        self.assertEqual(facts("Fragment, plano-convex."), {"preservation": ["fragment"]})
        self.assertEqual(facts("Rectangular, a label"), {"object_remarks": "label"})
        self.assertEqual(facts("Tablet. Part of the envelope is attached to the tablet."),
                         dict(object_type="tablet", object_remarks="part of envelope attached to tablet"))
        for description in ("Date, the year the king repaired the house.", "Date broken away.",
                            "Seal inscription lost.", "Record of destroyed hides.", "Missing.",
                            "Account of baked bread.", "The seal impression is nearly complete."):
            self.assertNotIn("preservation", facts(description), description)
        self.assertEqual(facts("Clay tablet. Written off")["object_remarks"], "written off")
        self.assertEqual(facts("Tablet; friable?; partially repaired.")["preservation"],
                         [dict(value="friable?", status="candidate"), "partially repaired"])
        self.assertEqual(facts("Clay tablet. Fragment (perhaps of case).")["object_type_status"], "candidate")

    def test_review_is_pinned_to_both_description_and_key(self):
        self.assertIn("upper reverse damaged", ebl._reviewed_conditions()["LB.467"][1])
        text = "Tablet. Private long description."
        row = sha256(text.encode()).hexdigest(), ["reverse damaged"]
        with patch.object(ebl, "_reviewed_conditions", return_value={"LB.1": row}):
            self.assertEqual(ebl.physical_facts(text, "LB.1")["preservation"], row[1])
            self.assertNotIn("preservation", ebl.physical_facts(text + " Changed.", "LB.1"))
            self.assertNotIn("preservation", ebl.physical_facts(text, "LB.2"))

    def test_condition_clauses_are_not_free_text_matches(self):
        self.assertEqual(ebl.physical_facts("Clay tablet; powdery; cracked.")["preservation"],
                         ["powdery", "cracked"])
        self.assertEqual(ebl.physical_facts("Tablet; flaking; loose fragments broken from object.")["preservation"],
                         ["flaking", "loose fragments broken from object"])
        self.assertNotIn("preservation", ebl.physical_facts("Tablet. Account of powdery grain."))

    def test_reviewed_description_keeps_registration_and_other_component_independent(self):
        a, b = "BM.1", "BM.1.A"
        date = dict(year=dict(value="15"))
        facts = dict(object_type="tablet fragments", preservation=["flaking"], material="clay")
        details = {"objects": {a: dict(facts, museum_no=a), b: dict(facts, museum_no=b)},
                   a: dict(date=date), b: dict(date=date)}
        warning = dict(kind="disputed_mark", provider="ebl", field="accession_no",
                       value="1901,0610.332.a", description_key=a, description_date=True)
        record = dict(evidence=[
            evidence(1, "ebl", scope="component", details=details),
            evidence(2, "ebl_search", object=dict(material="clay"), details=dict(date=date)),
            evidence(3, "inventory_review", issues=[warning, dict(warning, provider="ebl_search",
                                                                 description_date=False)])],
            identifiers=[identifier(i, "ebl", k, scope="component") for i, k in ((1, a), (1, b), (2, a))])
        entry = sections(record)
        for field in ("artifact_type", "preservation", "material", "date"):
            claims = entry["document" if field == "date" else "object"][field]
            self.assertEqual({x["component"]: x["status"] for x in claims}, {a: "candidate", b: "asserted"})
        self.assertTrue(all(x["status"] == "asserted" for x in entry["object"]["museum_no"]))
        record["evidence"][1]["data"]["details"] = dict(date=dict(year=dict(value="16")))
        self.assertTrue(any(x["value"] == "year 16" and x["status"] == "asserted"
                            for x in sections(record)["document"]["date"]))

    def test_supersession_is_per_key_and_term(self):
        key, other = "BM.1", "BM.2"
        row = fragment("P000001", "1")
        row["description"] = "Bulla. Tag for tablet basket; friable; repaired or cracked."
        direct = ebl.extract(row, key, {})
        self.assertEqual(ebl_index.selected(row, {}, {key}, "page")["facts"]["object"], direct["object"])
        old = dict(object_type="tablet", preservation=["friable", "repaired"])
        record = dict(evidence=[
            evidence(1, "ebl_search", object=old),
            evidence(2, "ebl", object=direct["object"], details={key: direct["details"]}),
            evidence(3, "ebl_search", object=old)],
            identifiers=[identifier(i, "ebl", k, scope="component")
                         for i, k in ((1, key), (2, key), (3, other))])
        before = deepcopy(record)
        obj = sections(record)["object"]
        self.assertEqual(record, before)
        self.assertEqual({(v["component"], v["value"]) for v in obj["artifact_type"]},
                         {(key, "bulla"), (other, "tablet")})
        observed = {(v["component"], v["value"]): v for v in obj["preservation"]}
        self.assertEqual(observed[key, "friable"]["evidence"], [1, 2])
        self.assertEqual(observed[key, "repaired or cracked"]["status"], "candidate")
        self.assertNotIn((key, "repaired"), observed)
        self.assertIn((other, "repaired"), observed)
        record["identifiers"][1]["status"] = "candidate"
        self.assertTrue(any(v["component"] == key and v["value"] == "repaired"
                            for v in sections(record)["object"]["preservation"]))

    def test_year_formula_and_case_condition_are_separate(self):
        keys = ["BM.1", "BM.2"]
        direct = {}
        for n, description in enumerate(("Tablet. Date, the year the king repaired the house.",
                                         "Clay tablet in case; case incomplete - corner missing; friable?.")):
            row = fragment("P000001", str(n + 1))
            row["description"] = description
            direct[keys[n]] = ebl.extract(row, keys[n], {})
        details = {key: v.get("details", {}) for key, v in direct.items()}
        details["objects"] = {key: v["object"] for key, v in direct.items()}
        record = dict(evidence=[
            evidence(1, "ebl", scope="component", details=details),
            evidence(2, "ebl_search", object=dict(preservation=["repaired"])),
            evidence(3, "ebl_search", object=dict(preservation=["incomplete", "friable"]))],
            identifiers=[identifier(i, "ebl", keys[n], scope="component")
                         for i, n in ((1, 0), (1, 1), (2, 0), (3, 1))])
        self.assertEqual({(v["component"], v["value"], v["status"])
                          for v in sections(record)["object"]["preservation"]},
                         {("BM.2", "case incomplete, corner missing", "asserted"),
                          ("BM.2", "friable?", "candidate")})
