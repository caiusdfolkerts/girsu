from copy import deepcopy
from unittest import TestCase

from maintenance import panel_losses
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class PanelLossTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. sza3-bi-ta\n2. a-gesztin-na\n"
                    b"$ n lines broken\n3'. 3(barig) [...]\n4'. u2 dumu-gu4-gur\n"
                    b"5'. 1(esze3) GAN2\n$ (9 lines lost)\n6'. a-sza3 du6#-[...]\n7'. ur-AN-[...]\n")
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        a, b, c, d, e, f, g = [editor.anchor(n, 0, count) for n, count in
                                [(3, 1), (4, 1), (6, 2), (7, 2), (8, 2), (10, 2), (11, 1)]]
        postings = ["a", "b", "c"]
        for key, ev in zip(postings, (a, b, c)):
            r["entries"].append(dict(id=key, kind="detail", evidence=[ev], part_id="part",
                                     items=[dict(id="item" + key, type_id="barley")]))
        for key, label, ev in (("open", "sza3-bi-ta", a), ("worker", "u2 dumu-gu4-gur", d)):
            r["entries"].append(dict(id=key, kind="group", evidence=[ev], part_id="part"))
            r["relations"].append(dict(id="rel" + key, type="unclassified", native_label=label,
                                       subject_id=key, evidence=[ev], scope_refs=postings + [key]))
        r["entries"][-1]["items"] = [dict(id="person", type_id="personnel")]
        r["mentions"] = [dict(id="field", literal="a-sza3 du6#-[...]", evidence=[f]),
                         dict(id="name", literal="ur-AN-[...]", evidence=[g])]
        r["entries"].append(dict(id="land", kind="detail", evidence=[e], part_id="part",
                                 items=[dict(id="plot", type_id="land")],
                                 measurements=[dict(id="area", adopted=dict(components={"esze3": "1"}))],
                                 places=[dict(id="loc", role="reference_location", ref="field", evidence=[f])],
                                 participants=[dict(id="who", role="beneficiary", ref="name", evidence=[g])]))
        self.grain = dict(mode="grain", key="open", loss=5, marker="$ n lines broken", postings=postings,
                          scopes=[["relopen", ["a", "b", "open"]], ["relworker", ["c", "worker"]]],
                          candidate="worker", grounds=[3, 4, 6, 7], changes=[], text="The opening is uncertain.")
        self.land = dict(mode="land", key="land", loss=9, marker="$ (9 lines lost)", place="loc",
                         people=["who"], house=None, grounds=[8, 10, 11], changes=[],
                         text="The original parcel cannot be identified.")
        self.pin()

    def pin(self):
        for step in (self.grain, self.land):
            step.pop("pin", None)
            step["prior"] = digest(encode(self.record))
            step["pin"] = digest(encode(step))

    def reject(self, plan):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            panel_losses.repair(self.record, plan, self.raw)
        self.assertEqual(self.record, before)

    def test_worker_stays_with_surviving_posting(self):
        before = deepcopy(self.record)
        panel_losses.repair(self.record, [self.grain], self.raw)
        self.assertEqual(self.record["entries"], before["entries"])
        opening, worker, held = self.record["relations"]
        self.assertEqual(opening["scope_refs"], ["a", "b", "open"])
        self.assertEqual(worker["scope_refs"], ["c", "worker"])
        self.assertIsNone(held["object_id"])
        self.assertEqual(held["subject_id"], "open")
        q, = self.record["qualifications"]
        self.assertFalse(q["alternatives"]["exhaustive"])
        self.assertEqual(q["alternatives"]["options"][0]["assignments"], [
            dict(target=dict(record_id=held["id"], field="/object_id"), value="worker")])
        self.reject([self.grain])

    def test_field_and_person_survive_without_an_amount(self):
        old = deepcopy(self.record["entries"][-1])
        panel_losses.repair(self.record, [self.land], self.raw)
        host, fragment = self.record["entries"][-2:]
        self.assertEqual(host["measurements"], old["measurements"])
        self.assertNotIn("measurements", fragment)
        for k in ("places", "participants"):
            self.assertNotIn(k, host)
            self.assertEqual(fragment[k], old[k])
        held = self.record["relations"][-1]
        self.assertIsNone(held["subject_id"])
        self.assertEqual(held["scope_refs"], [fragment["id"]])
        self.assertNotIn("alternatives", self.record["qualifications"][0])

    def test_new_crossing_rejected(self):
        self.grain["scopes"][0][1].insert(2, "c")
        self.pin()
        self.reject([self.grain])

    def test_changed_witness(self):
        self.raw = self.raw.replace(b"lines broken", b"lines erased")
        self.reject([self.grain])

    def test_later_failure_leaves_record_intact(self):
        self.land["marker"] = "$ (8 lines lost)"
        self.pin()
        self.reject([self.grain, self.land])

    def test_changed_plan(self):
        self.grain["text"] = "Changed."
        self.reject([self.grain])

    def test_different_person(self):
        self.record["mentions"][-1]["literal"] = "ab-ba"
        self.pin()
        self.reject([self.land])
