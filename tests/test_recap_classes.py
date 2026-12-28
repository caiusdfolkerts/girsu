from copy import deepcopy
from unittest import TestCase

from maintenance import recap_classes
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class RecapClassTests(TestCase):
    def setUp(self):
        self.original = (b"&P999998 = Example\n"
                         b"1. 3(disz) udu 2(disz) sila3\n"
                         b"2. [n] udu 2(disz) sila3\n"
                         b"3. szunigin 5(disz) udu 2(disz) sila3\n")
        b = RecordBuilder("P999998", self.original)
        self.record = b.record
        refs = []
        for n, value in enumerate(("3", None, "5"), 1):
            start = int(n == 3)
            amount = b.anchor(n + 1, start, start + 1)
            animal = b.anchor(n + 1, start + 1, start + 2)
            norm = b.anchor(n + 1, start + 2, start + 4)
            refs.extend([amount, animal, norm])
            item = dict(id=f"item{n}", designation=[animal], type_id="sheep", native_term_id="atf:udu")
            count = dict(id=f"m{n}", function="amount", subject_ref=item["id"],
                         adopted=dict(dimension="count", components={"count": value}) if value else None,
                         evidence=[amount], expression=dict(terms=[dict(evidence=[amount])]))
            rate = dict(id=f"rate{n}", function="rate",
                        adopted=dict(population_ref=item["id"], numerator={"sila3": "2"},
                                     denominator={"count": "1"}))
            self.record["entries"].append(dict(id=f"entry{n}", part_id="tablet",
                kind="total" if n == 3 else "detail", items=[item], measurements=[count, rate]))
        self.guard = b.qualify([dict(record_id=k, field="/adopted") for k in ("m1", "m2", "m3")],
                               "well_supported", ["permitted_use", "evidence_dependence"],
                               "Do not add the control to its contributors.", refs)
        self.step = dict(target="m3", members=["m1", "m2"], state="complete",
                         lines=[2, 3, 4], marker="szunigin", classes=["udu"], guard=self.guard,
                         refs=refs, text="Both first rows share the rate of the final sheep control.")

    def apply(self, steps=None, original=None, prior=None):
        plan = dict(prior=prior or digest(encode(self.record)), steps=steps or [self.step])
        return recap_classes.repair(self.record, plan, original or self.original)

    def test_complete_scope_with_held_count(self):
        before = deepcopy(self.record)
        edit, = self.apply()
        host = self.record["entries"][-1]
        self.assertEqual(host["membership"]["member_measurement_ids"], ["m1", "m2"])
        self.assertEqual(self.record["entries"][:2], before["entries"][:2])
        self.assertEqual(host["measurements"], before["entries"][-1]["measurements"])
        self.assertIsNone(self.record["entries"][1]["measurements"][0]["adopted"])
        q = self.record["qualifications"][-1]
        self.assertEqual(q["id"], edit["assessment"])
        self.assertEqual([x["record_id"] for x in q["targets"]][-3:], ["m1", "m2", "m3"])
        self.assertFalse(q.get("reading_marks"))

    def test_extend_existing_partial_assessment(self):
        self.step.update(state="partial", reuse=True)
        edit, = self.apply()
        self.assertTrue(edit["extended"])
        q, = self.record["qualifications"]
        self.assertEqual(q["id"], self.guard)
        self.assertEqual([x["field"] for x in q["targets"][-2:]], ["/state", "/member_measurement_ids"])

    def test_changes_rejected_before_writing(self):
        before = deepcopy(self.record)
        for change in (dict(members=["m1", "m1"]), dict(members=["m1", "m3"]),
                       dict(members=["m2", "m1"]), dict(members=["rate1", "m2"]),
                       dict(lines=[2, 4, 3]), dict(marker="sze-bi"), dict(classes=["gu4"]),
                       dict(refs=self.step["refs"][3:]), dict(reuse=True),
                       dict(mixed_rates=True), dict(state="unresolved")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.apply([dict(self.step, **change)])
            self.assertEqual(self.record, before)
        with self.assertRaises(ValueError):
            self.apply([self.step, self.step])
        self.assertEqual(self.record, before)

    def test_wrong_version_or_original(self):
        with self.assertRaises(ValueError):
            self.apply(prior="0" * 64)
        with self.assertRaises(ValueError):
            self.apply(original=self.original.replace(b"udu", b"gu4"))
        self.assertNotIn("membership", self.record["entries"][-1])

    def test_wrong_scope_rate_or_guard(self):
        first = self.record["entries"][0]
        first["part_id"] = "envelope"
        with self.assertRaises(ValueError):
            self.apply()
        first["part_id"] = "tablet"
        first["measurements"][1]["adopted"]["numerator"] = {"sila3": "1"}
        with self.assertRaises(ValueError):
            self.apply()
        first["measurements"][1]["adopted"]["numerator"] = {"sila3": "2"}
        self.record["qualifications"][0]["impact"] = ["meaning"]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertNotIn("membership", self.record["entries"][-1])

    def test_explicit_mixed_control(self):
        rows = self.record["entries"]
        rows[0]["measurements"][1]["adopted"]["numerator"] = {"sila3": "1"}
        rows[2]["measurements"].pop()
        with self.assertRaises(ValueError):
            self.apply()
        self.step["mixed_rates"] = True
        edit, = self.apply()
        self.assertEqual(edit["members"], ["m1", "m2"])

    def test_scope_and_promoted_detail(self):
        entry = self.record["entries"][-1]
        entry["kind"] = "detail"
        self.original = self.original.replace(b"szunigin", b"sze-bi")
        self.record["document"]["source_version"] = RecordBuilder(
            "P999998", self.original).record["document"]["source_version"]
        self.step.update(reclass=True, marker="sze-bi")
        with self.assertRaises(ValueError):
            self.apply()
        self.step["scope"] = "rel1"
        scope = dict(id="rel1", subject_id="entry3", scope_refs=["entry1", "entry3"],
                     evidence=entry["measurements"][0]["evidence"])
        self.record["relations"].append(scope)
        with self.assertRaises(ValueError):
            self.apply()
        scope["scope_refs"].insert(1, "entry2")
        edit, = self.apply()
        self.assertEqual(edit["prior"], "detail")
        self.assertEqual(entry["kind"], "total")
        self.assertEqual(self.record["qualifications"][-1]["targets"][2],
                         dict(record_id="entry3", field="/kind"))
