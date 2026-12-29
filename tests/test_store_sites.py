"""Portable examples of site boundaries, retrieval and non-propagation."""
from copy import deepcopy
import unittest

from maintenance import store_sites as replay
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class StoreSiteTests(unittest.TestCase):
    def make(self, phrase="i3-dub a-sza3 du6-esz3-ta", split=False, role="origin"):
        lines = [phrase] if not split else phrase.split(" ", 1)
        self.raw = ("&P999998 = Example\n" + "".join(
            f"{j}. {row}\n" for j, row in enumerate(lines, 1))).encode()
        self.builder = b = RecordBuilder("P999998", self.raw)
        self.r = r = b.record
        ref = b.anchor(len(lines) + 1, 0 if split else 1, len(lines[-1].split()))
        name = phrase.split(" ", 1)[1].removesuffix("-ta")
        self.place = b.mention("place", [ref], "p1", name)
        self.link = b.link(self.place, role, [ref])
        self.entry = dict(id="e1", kind="detail", part_id="p1", evidence=[ref],
                          places=[self.link], items=[dict(id="item1", type_id="barley")])
        r["entries"].extend([self.entry, dict(id="e2", kind="detail", part_id="p1", evidence=[ref])])
        self.step = dict(line=2, words=[source_line.split() for source_line in lines], literal="\n".join(lines),
                         segments=[[n, 0, len(source_line.split())] for n, source_line in enumerate(lines, 2)],
                         inner=self.place, part="p1", search="i3-dub " + name,
                         rows=[["e1", self.link["id"], role]], basis=[], reason="Local granary.")

    def pin(self):
        return [dict(self.step, pin=replay.binding(self.r, self.step))]

    def reject(self, plan=None):
        original = deepcopy(self.r)
        with self.assertRaises(ValueError):
            replay.repair(self.r, plan or self.pin(), self.raw)
        self.assertEqual(self.r, original)

    def test_complete_site_and_one_inner_reference(self):
        self.make()
        ix = local_index(self.r)
        inner = deepcopy(ix[self.place])
        old = self.pin()
        event, = replay.repair(self.r, old, self.raw)
        x = local_index(self.r)
        self.assertEqual(x[self.place], inner)
        self.assertEqual(x[event["id"]]["search_form"], "i3-dub a-sza3 du6-esz3")
        self.assertEqual([(z["role"], z["ref"]) for z in x["e1"]["places"]],
                         [("origin", event["id"]), ("reference_location", self.place)])
        self.assertNotIn("places", x["e2"])
        self.assertNotIn("participants", x["e1"])
        self.reject(old)

    def test_reuse_reference_across_lines(self):
        self.make(split=True)
        other = self.builder.link(self.place, "reference_location", self.link["evidence"])
        self.entry["places"].append(other)
        self.step["rows"].append(["e1", other["id"], other["role"]])
        event, = replay.repair(self.r, self.pin(), self.raw)
        self.assertEqual(event["added"], [])
        self.assertEqual(local_index(self.r)[event["id"]]["literal"], "i3-dub\na-sza3 du6-esz3-ta")

    def test_storage_and_origin_share_one_store(self):
        self.make()
        link = self.builder.link(self.place, "storage_location", self.link["evidence"])
        self.entry["places"].append(link)
        self.step["rows"].append(["e1", link["id"], link["role"]])
        event, = replay.repair(self.r, self.pin(), self.raw)
        self.assertEqual(len(event["moved"]), 2)
        self.assertEqual(len(event["added"]), 1)

    def test_qualified_damage_does_not_add_direction(self):
        self.make("i3-dub# a-sza3 u2-ki-numun", role="storage_location")
        event, = replay.repair(self.r, self.pin(), self.raw)
        ix = local_index(self.r)
        mark, = ix[event["assessment"]]["reading_marks"]
        self.assertEqual(mark["condition"], "damaged")
        self.assertEqual(ix[mark["evidence_ref"]]["spans"], [dict(line=2, token_start=0, token_end=1)])
        self.assertEqual(ix[self.link["id"]]["role"], "storage_location")

    def test_missing_direction_bare_name_and_query(self):
        for phrase in ("i3-dub a-sza3 gibil", "i3-dub sig4-ta", "i3-dub? a-sza3 gibil-ta"):
            self.make(phrase)
            self.reject()
        self.make()
        self.step["search"] += "-ta"
        self.reject()

    def test_stored_grain_and_already_indexed_store(self):
        self.make()
        self.entry["items"][0]["attributes"] = dict(status=dict(value="atf:i3-dub"))
        self.reject()
        self.make()
        self.builder.mention("place", [self.builder.anchor(2, 0, 3)], "p1", self.step["search"])
        self.reject()

    def test_disputed_or_changed_attachment(self):
        self.make()
        plan = self.pin()
        self.link["role"] = "destination"
        self.reject(plan)
        self.reject()
        self.make()
        q = self.builder.qualify([dict(record_id=self.link["id"], field="/ref")],
                                 "ambiguous", ["meaning"], "Unsettled.", self.link["evidence"])
        self.step["basis"].append(q)
        self.reject()
