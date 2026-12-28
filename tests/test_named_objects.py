from copy import deepcopy
from unittest import TestCase

from maintenance import named_objects
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class NamedObjectTests(TestCase):
    def setUp(self):
        self.raw = b"&P999999 = Example\n1. ma2 ur-mes\n"
        b = RecordBuilder("P999999", self.raw)
        self.r = b.record
        anchor = b.anchor(2, 0, 2)
        who = b.mention("person", [b.anchor(2, 1, 2)], "tablet", "ur-mes")
        item = dict(id="item", type_id="unclassified", native_term_id="atf:ma2",
                    designation=[b.anchor(2, 0, 1)])
        link = dict(id="p", role="associated_person", ref=who, evidence=[anchor])
        self.entry = dict(id="e", kind="detail", items=[item], evidence=[anchor],
                          participants=[link], part_id="tablet")
        self.r["entries"].append(self.entry)
        self.step = dict(entry="e", links=["p"], head="ma2", name="ur-mes", person=who,
                         object="item", anchor=anchor, line=2, start=0, words=["ma2", "ur-mes"],
                         reason="The boat caption contains the isolated name.")
        self.pin()

    def pin(self):
        self.step["binding"] = named_objects.binding(self.r, local_index(self.r), self.step)

    def apply(self):
        return named_objects.repair(self.r, [self.step], self.raw)

    def test_attach_only_the_unquantified_boat(self):
        before = deepcopy(self.r)
        edit, = self.apply()
        rel = self.r["relations"].pop()
        self.assertEqual(rel, edit["result"])
        self.assertEqual(rel["type"], "nominal_association")
        self.assertEqual(rel["subject_id"], self.step["person"])
        self.assertEqual(rel["object_id"], "item")
        self.assertEqual(self.r, before)

    def test_reject_counted_object_and_duplicate(self):
        self.entry["measurements"] = [dict(id="amount", subject_ref="item")]
        with self.assertRaisesRegex(ValueError, "measured object"):
            self.apply()
        self.entry.pop("measurements")
        self.apply()
        with self.assertRaisesRegex(ValueError, "competing relation"):
            self.apply()

    def test_reject_changed_party_and_departure_from_caption(self):
        self.entry["participants"][0]["role"] = "recipient"
        self.pin()
        with self.assertRaisesRegex(ValueError, "changed role"):
            self.apply()
        self.step["anchor"] = self.entry["items"][0]["designation"][0]
        self.pin()
        with self.assertRaisesRegex(ValueError, "detached caption"):
            self.apply()
