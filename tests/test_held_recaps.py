"""Small synthetic cases for the reviewed membership amendments."""

from copy import deepcopy
from unittest import TestCase

from maintenance import held_recaps
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class HeldRecapTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n"
                    b"1. 3(disz) udu\n"
                    b"2. [n] udu\n"
                    b"3. szunigin 5(disz) udu\n")
        b = self.builder = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.refs = []
        rows = []
        for n, value in enumerate(("3", None, "5"), 1):
            start = int(n == 3)
            row = b.anchor(n + 1, 0, start + 2)
            self.refs.append(row)
            term = b.anchor(n + 1, start, start + 1)
            item = dict(id=f"i{n}", designation=[b.anchor(n + 1, start + 1, start + 2)],
                        type_id="sheep", native_term_id="atf:udu")
            m = dict(id=f"m{n}", function="amount", subject_ref=item["id"], evidence=[row],
                     adopted=dict(dimension="count", components={"count": value}) if value else None,
                     expression=dict(terms=[dict(number=value, evidence=[term])]))
            self.record["entries"].append(dict(id=f"e{n}", kind="total" if n == 3 else "detail",
                                               part_id="tablet", items=[item], measurements=[m]))
            rows.append([n + 1, start, "atf:udu"])
        self.membership = dict(id="group", target_measurement_ref="m3", state="unresolved",
                               member_measurement_ids=None)
        self.record["entries"][-1]["membership"] = self.membership
        b.qualify([dict(record_id="m2", field="/adopted")], "unresolved", ["permitted_use"],
                  "The second amount is lost.", [self.refs[1]], null_reason="unreadable")
        self.claim = b.qualify([dict(record_id="group", field="/member_measurement_ids")],
                               "unresolved", ["meaning", "permitted_use"], "The second count is lost.",
                               self.refs, null_reason="unresolved")
        self.step = dict(state="complete", axis="count", claim=self.claim, rows=rows,
                         marker="szunigin", refs=self.refs, members=["m1", "m2"], target="m3",
                         text="Both sheep rows belong to the written summary. The second count is lost.")

    def apply(self, steps=None, original=None, prior=None):
        pins = dict(prior=prior or digest(encode(self.record)), steps=steps or [self.step])
        return held_recaps.repair(self.record, pins, original or self.raw)

    def rejected(self, step=None):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply([step] if step else None)
        self.assertEqual(self.record, old)

    def test_complete_scope_with_unknown_quantity(self):
        old = deepcopy(self.record)
        edit, = self.apply()
        self.assertEqual(self.record["entries"][:2], old["entries"][:2])
        self.assertEqual(self.record["qualifications"][0], old["qualifications"][0])
        self.assertEqual(self.membership["member_measurement_ids"], ["m1", "m2"])
        self.assertEqual(self.membership["state"], "complete")
        self.assertEqual(edit["assessment"], self.claim)
        q = local_index(self.record)[self.claim]
        self.assertEqual(q["support"], "well_supported")
        self.assertNotIn("null_reason", q)
        self.assertIn("permitted_use", q["impact"])
        self.assertEqual([(t["record_id"], t["field"]) for t in q["targets"]],
                         [("group", "/state"), ("group", "/member_measurement_ids"),
                          ("m1", "/adopted"), ("m2", "/expression"), ("m3", "/adopted")])

    def test_written_disagreement_is_preserved(self):
        second = local_index(self.record)["m2"]
        second["adopted"] = {"dimension": "count", "components": {"count": "4"}}
        second["expression"]["terms"][0]["number"] = "4"
        self.raw = self.raw.replace(b"[n]", b"4(disz)")
        self.record["document"]["source_version"] = RecordBuilder(
            "P999998", self.raw).record["document"]["source_version"]
        self.record["qualifications"].pop(0)
        self.record["reasoning"].pop(0)
        self.step["text"] = "Both sheep rows belong to the summary. Keep seven against the written five."
        self.apply()
        index = local_index(self.record)
        self.assertEqual([index[k]["adopted"]["components"]["count"] for k in ("m1", "m2", "m3")],
                         ["3", "4", "5"])
        self.assertEqual(self.membership["member_measurement_ids"], ["m1", "m2"])

    def test_partial_is_not_a_full_sum(self):
        rows = self.step["rows"]
        self.step.update(state="partial", members=["m2"], rows=rows[1:], unassigned=["m1"],
                         text="The opening amount has a competing use. Do not add it to the summary.")
        self.rejected(dict(self.step, state="complete"))
        self.rejected(dict(self.step, unassigned=[]))
        self.rejected(dict(self.step, unassigned=["m2"]))
        self.apply()
        self.assertEqual(self.membership["state"], "partial")
        self.assertEqual(self.membership["member_measurement_ids"], ["m2"])
        claim = local_index(self.record)[self.claim]
        self.assertIn({"record_id": "m1", "field": "/adopted"}, claim["targets"])

    def test_wrong_version_or_source(self):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply(prior="0" * 64)
        with self.assertRaises(ValueError):
            self.apply(original=self.raw.replace(b"udu", b"gu4"))
        self.assertEqual(self.record, old)

    def test_order_class_repetitions_and_evidence(self):
        for change in (dict(members=["m1", "m1"]), dict(members=["m1", "m3"]),
                       dict(members=["m2", "m1"]), dict(target="m1"), dict(claim="other"),
                       dict(marker="sze-bi"), dict(marker="zi-ga"), dict(axis="mass"),
                       dict(text=" "), dict(state="unresolved"), dict(refs=self.refs[1:]),
                       dict(premises=["other"]), dict(unassigned=["m2"])):
            with self.subTest(change=change):
                self.rejected(dict(self.step, **change))
        with self.assertRaises(ValueError):
            self.apply([self.step, self.step])
        self.record["relations"].append(dict(id="repeat", type="repeated_representation",
                                             members=["m1", "m2"]))
        self.rejected()
        self.record["relations"][-1]["members"] = ["e1", "e2"]
        self.rejected()

    def test_wrong_kind_basis_part_or_native_class(self):
        index = local_index(self.record)
        for key, path, value in (("e1", "kind", "total"), ("m2", "function", "rate"),
                                 ("e1", "part_id", "envelope"), ("i1", "native_term_id", "atf:gu4"),
                                 ("m2", "subject_ref", "i1"), ("group", "state", "partial")):
            with self.subTest(key=key, path=path):
                prior = index[key][path]
                index[key][path] = value
                self.rejected()
                index[key][path] = prior

    def test_ambiguous_mixed_or_shared_claim(self):
        index = local_index(self.record)
        q = index[self.claim]
        q["support"] = "ambiguous"
        self.rejected()
        q["support"] = "unresolved"
        q["alternatives"] = {"options": [{"id": "candidate"}]}
        self.rejected()
        q.pop("alternatives")
        q["targets"].append({"record_id": "m2", "field": "/adopted"})
        self.rejected()
        q["targets"].pop()
        self.record["qualifications"][0]["reasoning_ref"] = q["reasoning_ref"]
        self.rejected()

    def test_item_note_is_limited_to_the_written_control(self):
        claim = self.builder.qualify([dict(record_id="i3", field="/type_id")],
                                     "well_supported", ["meaning"],
                                     "Sheep recap with open membership.", self.refs)
        patch = dict(claim=claim, old="Sheep recap with open membership.",
                     new="The summary explicitly labels the class as sheep.")
        self.rejected(dict(self.step, item_note=dict(patch, old="Different prior note.")))
        self.rejected(dict(self.step, item_note=dict(patch, claim=self.claim)))
        self.step["item_note"] = patch
        edit, = self.apply()
        self.assertEqual(local_index(self.record)[edit["item_note"]]["text"], patch["new"])
