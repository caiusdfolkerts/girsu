from copy import deepcopy
from unittest import TestCase

from maintenance import caption_mentions
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CaptionMentionsTest(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Test\n1. 5(disz) sila3 lu2 kin-gi4-a i3-la-lum\n"
                    b"2. giri3 i3-la-lum\n3. e2-duru5 du-du\n4. ugula nam-gi-na\n")
        b = RecordBuilder("P999999", self.raw)
        self.r = b.record
        self.a = b.anchor(2, 2, 5)
        person = b.anchor(2, 4, 5)
        other = b.anchor(3, 1, 2)
        title = b.anchor(2, 2, 4)
        house, dudu = b.anchor(4, 0, 2), b.anchor(4, 1, 2)
        heading, officer = b.anchor(5, 0, 2), b.anchor(5, 1, 2)
        for k, kind, text, ev in [
            ("m1", "unnamed_role_holder", "lu2 kin-gi4-a i3-la-lum", self.a),
            ("m2", "person", "i3-la-lum", person), ("m3", "person", "i3-la-lum", other),
            ("m4", "institution", "e2-duru5 du-du", house), ("m5", "person", "du-du", dudu),
            ("m6", "person", "nam-gi-na", officer)
        ]:
            b.add("mentions", dict(id=k, kind=kind, part_id="tablet", literal=text,
                                   search_form=text, evidence=[ev]))
        b.add("entries", dict(id="e1", part_id="tablet", evidence=[self.a], kind="detail",
            measurements=[dict(id="amount", function="amount")],
            participants=[dict(id="party", role="beneficiary", ref="m1", evidence=[self.a])]))
        b.add("entries", dict(id="e2", part_id="tablet", evidence=[heading], kind="group"))
        b.add("relations", dict(id="office", type="title", subject_id="m1", scope_refs=["e1"],
            value=dict(code="messenger", native_term="lu2 kin-gi4-a"), evidence=[title]))
        b.add("relations", dict(id="house", type="unclassified", subject_id="e1", object_id="m4",
            native_label="e2-duru5 du-du", evidence=[house]))
        b.add("relations", dict(id="supervisor", type="title", subject_id="m6",
            value=dict(code="overseer", native_term="ugula"), evidence=[heading]))
        b.add("relations", dict(id="label", type="unclassified", subject_id="e2",
            native_label="ugula nam-gi-na", evidence=[heading]))
        q = b.qualify([dict(record_id="party", field="/ref")], "well_supported", ["meaning"],
                      "The messenger caption is secure.", [self.a])
        q2 = b.qualify([dict(record_id="m4", field="/kind")], "well_supported", ["meaning"],
                       "The household is named.", [house])
        self.steps = [
            dict(mode="messenger", person="m2", host="e1", origin="party", mark=self.a,
                 line=2, name="i3-la-lum", title="office", caption="lu2 kin-gi4-a i3-la-lum",
                 words="5(disz) sila3 lu2 kin-gi4-a i3-la-lum".split(), claims=[q],
                 reason="The name is part of the posting in either reading."),
            dict(mode="nominal", person="m5", host="m4", origin="m4", mark=house, line=4,
                 name="du-du", caption="e2-duru5 du-du", words=["e2-duru5", "du-du"],
                 claims=[q2], reason="The household bears this name.", head="e2-duru5"),
            dict(mode="scope", person="m6", host="e2", origin="label", mark=heading, line=5,
                 name="nam-gi-na", caption="ugula nam-gi-na", words=["ugula", "nam-gi-na"],
                 claims=[], attribute="supervisor", reason="The heading is its entire scope.")
        ]

    def apply(self):
        for step in self.steps:
            step["pin"] = caption_mentions.binding(self.r, step)
        return caption_mentions.repair(self.r, self.steps, self.raw)

    def test_connections_remain_distinct(self):
        before = deepcopy(self.r)
        added, nominal, scoped = self.apply()
        ix = local_index(self.r)
        self.assertEqual(self.r["mentions"], before["mentions"])
        self.assertEqual(ix["e1"]["measurements"], before["entries"][0]["measurements"])
        self.assertEqual(ix["party"]["role"], "beneficiary")
        self.assertEqual(ix[added["id"]]["ref"], "m2")
        self.assertEqual(ix[added["id"]]["role"], "associated_person")
        self.assertEqual(ix[nominal["id"]]["object_id"], "m4")
        self.assertEqual(ix[nominal["id"]]["type"], "nominal_association")
        self.assertEqual(ix[scoped["id"]]["scope_refs"], ["e2"])
        self.assertNotIn("participants", ix["e2"])
        with self.assertRaises(ValueError):
            self.apply()

    def test_nearby_homonym(self):
        self.steps[0]["person"] = "m3"
        with self.assertRaises(ValueError):
            self.apply()

    def test_unrelated_office(self):
        local_index(self.r)["office"]["scope_refs"] = ["e2"]
        with self.assertRaises(ValueError):
            self.apply()

    def test_no_partial_edits_on_late_rejection(self):
        self.steps[2]["host"] = "e1"
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, before)

    def test_held_role(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            self.apply()
