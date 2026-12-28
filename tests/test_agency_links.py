from copy import deepcopy
from unittest import TestCase

from maintenance import agency_links
from maintenance.author import RecordBuilder


class AgencyLinks(TestCase):
    def make(self, dual=False):
        self.raw = (b"&P999998 = Example\n1. ki ba-zi-ta\n2. mu a-tu-sze3\n"
                    b"3. kiszib3 ur-mes\n4. szu ba-ti\n")
        b = RecordBuilder("P999998", self.raw)
        cue, doc, verb = b.anchor(3, 0, 2), b.anchor(4, 0, 2), b.anchor(5, 0, 2)
        actor = b.mention("person", [b.anchor(4, 1, 2)], "part1", "ur-mes")
        party = b.mention("person", [b.anchor(3, 1, 2)], "part1", "a-tu")
        self.r = b.record
        self.links = [
            dict(id="link1", ref="m3", role="source", evidence=[b.anchor(2, 0, 2)]),
            dict(id="link2", ref=actor, role="recipient", evidence=[doc, verb]),
            dict(id="link3", ref=party, role="beneficiary", evidence=[cue])]
        self.r["entries"].append(dict(id="entry1", kind="detail", part_id="part1",
                                 participants=self.links,
                                 action=b.action("receipt", "source_asserts_completed", [verb])))
        b.qualify([dict(record_id="d1", field="/document_type")], "well_supported",
                  ["meaning"], "Ur-Mes receives on behalf of A-tu.", [cue, doc, verb])
        self.step = dict(source="P999998", agency=[["entry1", "link2", "link3", None]], document=None)
        if dual:
            self.links.append(dict(id="link4", ref=actor, role="unclassified",
                                   native_label="kiszib3", evidence=[doc]))
            self.step["document"] = [4, ["link4"], "Kiszib3 names Ur-Mes in this receipt."]

    def pin(self):
        return [dict(self.step, pin=agency_links._pin(self.r, self.step))]

    def reject(self, plan):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            agency_links.repair(self.r, plan, self.raw)
        self.assertEqual(self.r, old)

    def test_receipt_and_distinct_documentary_party(self):
        self.make(True)
        plan = self.pin()
        agency_links.repair(self.r, plan, self.raw)
        rel, marker = self.r["relations"]
        self.assertEqual((rel["type"], rel["subject_id"], rel["object_id"]),
                         ("on_behalf_of", "m1", "m2"))
        self.assertEqual((marker["native_label"], marker["subject_id"], marker["scope_refs"]),
                         ("kiszib3", "m1", ["entry1"]))
        self.assertEqual([p["role"] for p in self.r["entries"][0]["participants"]],
                         ["source", "recipient", "document_party"])
        self.reject(plan)

    def test_direction_and_independent_party(self):
        self.make()
        self.step["agency"][0][1] = "link1"
        self.reject(self.pin())
        self.make()
        self.links[2]["evidence"].extend(self.links[1]["evidence"])
        self.reject(self.pin())
        self.make()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject(self.pin())

    def test_existing_relation_and_damaged_name(self):
        self.make()
        a, b = self.links[1:]
        b["role"] = "document_party"
        rel = dict(id="rel1", type="on_behalf_of", subject_id=a["ref"], object_id=b["ref"],
                   scope_refs=["entry1"], evidence=a["evidence"] + b["evidence"])
        self.r["relations"].append(rel)
        self.step["agency"][0][-1] = "rel1"
        self.r["qualifications"][0]["targets"] = [
            dict(record_id="link3", field="/ref"), dict(record_id="rel1", field="/object_id")]
        plan = self.pin()
        rel["subject_id"] = None
        self.reject(plan)
        self.reject(self.pin())
        rel["subject_id"] = a["ref"]
        agency_links.repair(self.r, plan, self.raw)
        self.assertEqual(self.r["relations"], [rel])
        self.assertEqual(self.r["qualifications"][0]["targets"],
                         [dict(record_id="rel1", field="/object_id")])

    def test_wrong_documentary_party_is_atomic(self):
        self.make(True)
        self.links[-1]["ref"] = "m2"
        self.reject(self.pin())

    def test_application_does_not_name_the_imprinter(self):
        self.raw = b"&P999998 = Example\n1. mu a-tu-sze3\n2. kiszib3 ur-mes ib2-ra\n"
        b = RecordBuilder("P999998", self.raw)
        cue, doc = b.anchor(2, 0, 2), b.anchor(3, 0, 3)
        party = b.mention("person", [b.anchor(2, 1, 2)], "part1", "a-tu")
        name = b.mention("person", [b.anchor(3, 1, 2)], "part1", "ur-mes")
        self.r = b.record
        self.r["entries"].append(dict(id="entry1", kind="detail", part_id="part1",
            participants=[dict(id="link1", ref=name, role="document_party", evidence=[doc]),
                          dict(id="link2", ref=party, role="beneficiary", evidence=[cue])],
            action=b.action("other", "source_asserts_completed", [doc])))
        b.qualify([dict(record_id="link2", field="/role")], "well_supported",
                  ["meaning"], "Seal applied on behalf of A-tu.", [cue, doc])
        self.step = dict(source="P999998", document=None,
                         agency=[["entry1", "link1", "link2", dict(application="q1")]])
        agency_links.repair(self.r, self.pin(), self.raw)
        rel, = self.r["relations"]
        self.assertEqual(rel["object_id"], party)
        self.assertIsNone(rel["subject_id"])
        q = self.r["qualifications"][-1]
        self.assertEqual(q["null_reason"], "not_written")
        self.assertEqual(q["targets"], [dict(record_id=rel["id"], field="/subject_id")])
        self.assertEqual(self.r["document"]["important_uncertainty"], [q["id"]])
