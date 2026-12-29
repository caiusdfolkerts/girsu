from copy import deepcopy
from unittest import TestCase

from maintenance import journey_panels as jp
from maintenance.author import RecordBuilder


class JourneyPanels(TestCase):
    def make(self, road=False, split=False, suffix="sze3"):
        word = "szuszin{ki}-" + suffix
        clause = word + " du-ni"
        if split:
            words = "kasz ninda i3 sza3-iri dida ninda lu2-gi-na " + clause
        else:
            words = "ninda " + ("kaskal-sze3 " if road else "") + "lu2-gi-na " + clause
        self.raw = f"&P999998 = Example\n1. {words}\n".encode()
        b = RecordBuilder("P999998", self.raw)
        pos = len(words.split()) - 2
        site = b.anchor(2, pos, pos + 1)
        route = b.anchor(2, pos, pos + 2)
        party = b.anchor(2, pos - 1, pos)
        row = b.anchor(2, 0, pos + 2)
        who = b.mention("person", [party], "part1", "lu2-gi-na")
        where = b.mention("place", [site], "part1", "szuszin{ki}")
        purpose = dict(id="purpose1", category="travel_provision", entity_refs=[],
                       native_term="kaskal-sze3" if road else clause,
                       evidence=[b.anchor(2, 1, 2) if road else route])
        self.r = b.record
        self.r["document"]["purposes"].append(purpose)
        self.e = dict(id="entry1", kind="detail", part_id="part1", evidence=[row],
                      items=[dict(id="item1", native_term_id="atf:ninda")],
                      measurements=[dict(id="amount1", evidence=[row])],
                      participants=[b.link(who, "beneficiary", [party])])
        self.r["entries"].append(self.e)
        self.e["purposes"] = [b.link("purpose1", "purpose", purpose["evidence"])]
        self.host = dict(id="entry2", part_id="part1", kind="detail", evidence=[row],
                         participants=[b.link(who, "beneficiary" if split else "associated_person", [party])])
        self.r["entries"].append(self.host)
        self.host["places"] = [b.link(where, "destination" if suffix == "sze3" else "origin", [route])]
        if split:
            self.r["relations"].append(dict(id="rel1", type="unclassified", subject_id="entry2",
                                            native_label="sza3-iri", evidence=[b.anchor(2, 3, 4)]))
            self.e["items"].insert(0, dict(id="item2", native_term_id="atf:dida"))
            self.host["measurements"] = [dict(id="amount2", evidence=[row])]
            self.host["items"] = [dict(id=f"item{i}", native_term_id="atf:" + name)
                                  for i, name in enumerate(("kasz", "ninda", "i3"), 3)]
        self.step = dict(host="entry2", entries=["entry1"], place=where, party=who, purpose="purpose1",
                         line=2, clause=clause)

    def plan(self):
        return [dict(self.step, pin=jp.binding(self.r, self.step))]

    def reject(self):
        prior = deepcopy(self.r)
        with self.assertRaises(ValueError):
            jp.repair(self.r, self.plan(), self.raw)
        self.assertEqual(self.r, prior)

    def test_journey_reference_only(self):
        for mode in (dict(road=True), dict(suffix="ta"), dict(split=True)):
            self.make(**mode)
            old = deepcopy(self.host)
            jp.repair(self.r, self.plan(), self.raw)
            link, = self.e["places"]
            self.assertEqual((link["ref"], link["role"]), (self.step["place"], "reference_location"))
            self.assertEqual(self.host, old)
            targets = self.r["qualifications"][-1]["targets"]
            self.assertEqual(len(targets), 3 if mode.get("split") else 2)
            self.reject()

    def test_other_party_or_purpose(self):
        self.make()
        self.host["participants"][0]["role"] = "source"
        self.reject()
        self.make()
        self.r["document"]["purposes"][0]["category"] = "other"
        self.reject()
        self.make()
        self.e["participants"][0]["ref"] = self.step["place"]
        self.reject()

    def test_disputed_or_previously_scoped(self):
        self.make()
        self.r["qualifications"].append(dict(targets=[dict(record_id=self.step["party"], field="/kind")],
                                              support="ambiguous", reasoning_ref="purpose1"))
        self.reject()
        self.make()
        self.r["relations"].append(dict(id="rel1", subject_id="entry2", scope_refs=["entry1"]))
        self.reject()
        self.make(split=True)
        self.r["relations"].clear()
        self.reject()
        self.make()
        self.host["places"][0]["role"] = "origin"
        self.reject()
