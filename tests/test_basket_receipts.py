"""One workforce clause refers to the basket's documents."""

from copy import deepcopy
from unittest import TestCase

from maintenance import basket_receipts
from maintenance.author import RecordBuilder


class BasketReceiptTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n#atf: lang sux\n@object tag\n@obverse\n"
                    b"1. pisan-dub-ba\n2. sze erin2-e szu ti-a\n3. i3-gal2\n")
        b = RecordBuilder("P999998", self.raw)
        head, body, staff = b.anchor(5, 0, 1), b.anchor(6, 0, 4), b.anchor(6, 1, 2)
        b.record["mentions"].append(dict(id="m1", kind="collective", literal="erin2-e",
                                         part_id="part1", evidence=[staff]))
        self.link = dict(id="l", role="unclassified", native_label="szu ti-a", evidence=[body], ref="m1")
        self.action = dict(id="a", type="reference", state="stated", evidence=[head, body])
        self.item = b.item("barley", [b.anchor(6, 0, 1)])
        self.entry = dict(id="entry1", part_id="part1", action=self.action, evidence=[head, body],
                          items=[self.item], participants=[self.link, dict(id="l2", role="document_party")])
        b.record["entries"].append(self.entry)
        b.record["relations"].append(dict(id="rel1", subject_id="entry1", native_label="pisan-dub-ba"))
        b.qualify([dict(record_id="a", field="/type")], "well_supported", ["meaning"],
                  "The basket names its contents.", [head, body])
        self.record = b.record
        self.plan = [["separate", 6, "l", "The receipt describes the records in the basket."]]

    def reject(self):
        prior = deepcopy(self.record)
        with self.assertRaises(ValueError):
            basket_receipts.repair(self.record, self.plan, self.raw)
        self.assertEqual(self.record, prior)

    def test_move_only_receipt(self):
        old = deepcopy(self.action)
        basket_receipts.repair(self.record, self.plan, self.raw)
        origin, child = self.record["entries"]
        self.assertEqual(origin["action"], old)
        self.assertEqual([x["id"] for x in origin["participants"]], ["l2"])
        self.assertNotIn("items", origin)
        self.assertEqual(child["items"], [self.item])
        self.assertEqual(child["participants"][0]["role"], "recipient")
        self.assertEqual(child["action"]["state"], "referenced")
        self.assertEqual(self.record["relations"][0]["scope_refs"], [child["id"]])
        self.reject()

    def test_held_or_misplaced_clause(self):
        self.plan[0][1] = 7
        self.reject()
        self.plan[0][1] = 6
        self.record["qualifications"].append(dict(id="hold", support="ambiguous",
                                                 targets=[dict(record_id="l", field="/role")]))
        self.reject()

    def test_independent_predicate(self):
        self.action["type"] = "issue"
        self.reject()
