from copy import deepcopy
from unittest import TestCase

from maintenance import royal_contexts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class RoyalContextTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n1. {d}nansze\n2. szul-gi\n3. lugal uri5{ki}-ma\n"
                    b"4. e2 szesz-szesz-gar-ra-ka-ni\n5. mu-na-du3\n")
        b = RecordBuilder("P999998", self.raw)
        self.r = b.record
        name, king, title, house, verb = [b.anchor(j, 0, 2 if j in (4, 5) else 1) for j in range(2, 7)]
        bene = b.mention("deity", [name], "pt", "{d}nansze")
        actor = b.mention("person", [king], "pt", "szul-gi")
        term = b.literal([house])
        temple = b.mention("institution", [house], "pt", term)
        office = b.add("relations", dict(type="title", subject_id=actor, evidence=[title],
                       value=dict(code="unclassified", native_term=b.literal([title]))))
        link = b.link(temple, "document_party", [house])
        entry = b.add("entries", dict(part_id="pt", participants=[b.link(bene, "beneficiary", [name]), link],
                      action=dict(id="act", type="other", native_label="mu-na-du3",
                                  state="source_asserts_completed", evidence=[verb])))
        q = b.qualify([dict(record_id="act", field="/type")], "well_supported", ["meaning"],
                      "The inscription says that the king built the temple.", [name, king, house, verb])
        self.ur = dict(key=office, bearer=actor, place=None, line=4)
        self.house = dict(key=entry, beneficiary=bene, house=temple, term=term, line=5,
                          claims=[q], link=link["id"], restore=None, purpose=None)

    def test_title_and_temple(self):
        title, clause = royal_contexts.repair(self.r, [self.ur, self.house], self.raw)
        ix = local_index(self.r)
        self.assertEqual(ix[title["place"]]["search_form"], "uri5{ki}")
        self.assertEqual(ix[title["affiliation"]]["scope_refs"], [self.ur["key"]])
        self.assertEqual(ix[self.house["link"]]["role"], "unclassified")
        self.assertEqual(ix[self.house["link"]]["native_label"], self.house["term"])
        self.assertEqual(ix[clause["purpose"]]["entity_refs"], [clause["house"], self.house["beneficiary"]])
        self.assertNotIn("places", ix[self.house["key"]])
        for step in (self.ur, self.house):
            with self.assertRaises(ValueError):
                royal_contexts.repair(deepcopy(self.r), [step], self.raw)

    def test_reject_different_clause_or_scope(self):
        for step in (dict(self.ur, line=3), dict(self.ur, bearer=self.house["beneficiary"]),
                     dict(self.house, term="e2"), dict(self.house, line=4),
                     dict(self.house, beneficiary=self.ur["bearer"]), dict(self.house, claims=[])):
            with self.assertRaises(ValueError):
                royal_contexts.repair(deepcopy(self.r), [step], self.raw)
        with self.assertRaises(ValueError):
            royal_contexts.repair(self.r, [self.house], self.raw + b"\n")
        ix = local_index(self.r)
        ix[self.house["claims"][0]]["support"] = "ambiguous"
        with self.assertRaises(ValueError):
            royal_contexts.repair(self.r, [self.house], self.raw)
