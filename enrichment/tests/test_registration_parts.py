"""Checked lettered registrations and source-specific lookup spellings."""
import unittest

from enrichment.acquire import bm, bm_components
from enrichment.identifiers import extra_labels, inventory_scope
from enrichment.objects import sections
from enrichment.reconcile import Cautions


class ComponentTests(unittest.TestCase):
    def setUp(self):
        self.pid = "P340550"
        self.key = "W_1914-0406-256-a"
        self.acc = "1914,0406.256.A"
        self.links = ({"109353": {self.pid}}, {"WCT127758": {self.pid}},
                      {(self.pid, self.key): {"bdtns"}}, set())
        self.tables = {
            "WCT127758": {"bigno": ["109353"], "regno": ["1914,0406.256"]},
            "WCT127759": {"bigno": ["109353,a"], "regno": ["1914,0406.256.a"],
                          "Object type": ["tablet case"]}}
        self.pair = dict(pid=self.pid, number="109353", registration="1914,0406.256",
                         bdtns="068626", combined=True, reported="1914,0406.256+a",
                         ebl_accession=True, ebl_component=False)

    def reports(self):
        return list(bm_components.paired_components(self.tables, self.links, {}, {}, [self.pair]))

    def test_graph_requires_both_identifiers_and_a_supported_role(self):
        part, = self.reports()
        self.assertEqual(part["object"]["museum_no"], "109353,a")
        self.assertEqual(part["details"]["scope"], "component")
        self.assertNotIn("relations", part)
        self.pair["combined"] = False
        disputed, = self.reports()
        self.assertEqual(disputed["status"], "candidate")
        self.pair["combined"] = True
        self.tables["WCT127759"]["regno"] = ["1914,0406.257.a"]
        self.assertFalse(self.reports())
        self.tables["WCT127759"]["regno"] = ["1914,0406.256.a"]
        self.tables["WCT127759"]["Object type"] = ["tablet"]
        self.assertFalse(self.reports())
        del self.tables["WCT127759"]
        self.assertFalse(self.reports())
        self.tables["WCT127758"]["PX_physical_description"] = ["Tablet in unopened case."]
        scoped, = self.reports()
        self.assertEqual(scoped["status"], "asserted")
        self.assertNotIn("object", scoped)
        self.assertNotIn("identifiers", scoped)

    def test_only_the_ebl_accession_is_narrowed(self):
        part, = self.reports()
        cautions = Cautions()
        cautions.register(part)
        row = dict(source="ebl", source_id=self.pid, status="confirmed",
                   object=dict(museum_no="BM.109353", accession_no=self.acc))
        for field, literal, expected in (("accession_no", self.acc, "component"),
                                         ("accession_no", self.pair["reported"], "record"),
                                         ("museum_no", "BM.109353", "record"),
                                         ("accession_no", "1914,0406.257.A", "record")):
            self.assertEqual(inventory_scope(row, field, literal, "record", cautions), expected)
        record = dict(evidence=[dict(id=1, source="ebl", status="confirmed", data=row)],
                      identifiers=[dict(evidence_id=1, scheme="ebl", value="BM.109353",
                                        status="confirmed", scope="record")],
                      aliases=[dict(evidence_id=1, field="accession_no", value=self.acc,
                                    status="confirmed", scope="component")])
        obj = sections(record)["object"]
        self.assertEqual(obj["accession_no"][0]["scope"], "component")
        self.assertNotIn("scope", obj["museum_no"][0])

    def test_envelope_names_and_rejections(self):
        self.assertEqual(list(bm_components.statements("Clay envelope for tablet 14864.")),
                         [("case_of", "14864")])
        self.assertEqual(list(bm_components.statements("Not the envelope for tablet 14864.")),
                         [("rejected_envelope", "14864")])

    def test_components_do_not_spread_to_other_fragment_labels(self):
        checked = Cautions()
        pid, key, acc = "P202323", "BM.21003.A", "1895,1017.1043.A"
        row = dict(source="ebl", source_id=pid, details=dict(objects={
            key: dict(museum_no=key, accession_no=acc),
            "Sp-II.1003": dict(museum_no="Sp-II.1003", accession_no="Sp-II.1003")}))
        checked.components.add((pid, "ebl", key))
        self.assertEqual(inventory_scope(row, "museum_no", key, "record", checked), "component")
        self.assertEqual(inventory_scope(row, "accession_no", acc, "record", checked), "record")
        checked.components.add((pid, "bm", "W_1895-1017-1043-a"))
        self.assertEqual(inventory_scope(row, "accession_no", acc, "record", checked), "component")
        for field in ("museum_no", "accession_no"):
            self.assertEqual(inventory_scope(row, field, "Sp-II.1003", "record", checked), "record")
        self.assertEqual(inventory_scope(row, "museum_no", key, "historical", checked), "historical")
        bare = dict(source="ebl_search", source_id=pid,
                    object=dict(museum_no="BM.21003", accession_no="1895,1017.1043"))
        self.assertEqual(inventory_scope(bare, "accession_no", "1895,1017.1043", "record", checked),
                         "record")

    def test_istanbul_l_requires_a_source_or_collection(self):
        checked = Cautions()
        b = dict(source="bdtns", source_id="P133507", status="confirmed",
                 object=dict(museum_no="L 09848", collection="Istanbul Archaeological Museum, Istanbul, Turkey"))
        self.assertIn(("istanbul_inventory", "Ist L 09848", "confirmed", "record"),
                      list(extra_labels(b, checked)))
        for mark, collection in (("L 1175", "Laval"), ("L 1175", None),
                                 ("L 03912*", b["object"]["collection"])):
            self.assertFalse(list(extra_labels(dict(b, object=dict(museum_no=mark, collection=collection)), checked)))
        historical = dict(source="edition_nsgu", source_id="P133621", status="confirmed",
                          details=dict(historical_museum_no=dict(value="L 9009")))
        self.assertIn(("istanbul_inventory", "Ist L 9009", "asserted", "historical"),
                      list(extra_labels(historical, checked)))


class StampSealTests(unittest.TestCase):
    def test_bm_26168_requires_corroborating_tablet_and_edition(self):
        route = "W_1898-0216-1222-a"
        row = ("P207074", "BM 026168", ["26168"], [route], "tablet & envelope", "")
        tables = {
            "WCO24545": {"bigno": ["26168"], "regno": ["1898,0216.1222"],
                         "Object type": ["stamp-seal"], "Production Period / Culture": ["Late Uruk"]},
            "WCT70132": {"bigno": ["26168,a"], "regno": ["1898,0216.1222.a"],
                         "Object type": ["tablet"], "Production Period / Culture": ["Third Dynasty of Ur"],
                         "PX_physical_description": ["Clay tablet. 10 columns."]}}
        witness = dict(details=dict(object_type="Tablet", linked_p_ids=[row[0]], cdli_external_key="054365"),
                       object=dict(museum_no="BM 026168+A", accession_no="1898,0216.1222+a"),
                       identifiers=[dict(scheme="bm", value=route)], url="urn:bdtns:054365",
                       publications=[dict(key="bdtns:B000958", reference="BM 026168a")])
        args = row, {"26168": {"WCO24545"}}, {route: {"WCT70132"}}, tables
        for others, status in (([witness], "confirmed"), ([], "candidate"),
                               ([dict(witness, publications=[])], "candidate")):
            conflict = bm.registration_conflict(*args, others)
            seal, tablet = bm.reconcile(*args, conflict)
            self.assertEqual((seal["status"], tablet["status"]), ("candidate", status))
            self.assertEqual(tablet["object"]["museum_no"], "26168,a")
            self.assertNotIn("cdli_accession_no", tablet["details"])
