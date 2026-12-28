from copy import deepcopy
from unittest import TestCase

from maintenance import field_losses
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class FieldLossTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. 1(iku) GAN2\n2. 1(iku) GAN2 su3\n"
                    b"$ rest broken\n@column 2\n1. a-tu engar\n2. 1(iku) GAN2\n3. a-sza3 tur\n")
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        a, b, c, d, e = [editor.anchor(n, 0, count) for n, count in [(3, 2), (4, 3), (7, 2), (8, 2), (9, 2)]]
        for k, ev in (("person", c), ("place", e)):
            r["mentions"].append(dict(id=k, kind=k, evidence=[ev], part_id="part"))
        for k, ev in (("a", a), ("b", b), ("d", d)):
            place = dict(id="l" + k, ref="place", role="reference_location", evidence=[e])
            who = dict(id="p" + k, ref="person", role="associated_person", evidence=[c])
            r["entries"].append(dict(id=k, kind="detail", part_id="part", evidence=[ev], places=[place],
                                     participants=[who], measurements=[dict(id="m" + k)]))
        farmer = dict(id="pc", ref="person", role="associated_person", evidence=[c])
        r["entries"].append(dict(id="c", kind="group", part_id="part", evidence=[a, b, c], participants=[farmer]))
        r["relations"].append(dict(id="office", type="title", subject_id="person", value=dict(code="farmer")))
        r["relations"].append(dict(id="field", type="unclassified", native_label="a-sza3 tur",
                                   evidence=[e], scope_refs=["a", "b", "d"]))
        self.step = dict(loss=5, links=[[k, "places", "l" + k, "place"] for k in ("a", "b")],
                         relation="field", group=None, lines=[3, 4, 8, 9], text="Possible field extension.")
        self.pin()

    def pin(self):
        self.step.pop("pin", None)
        self.step["prior"] = digest(encode(self.record))
        self.step["pin"] = digest(encode(self.step))

    def reject(self):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            field_losses.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record, old)

    def test_paired_field_references(self):
        last = deepcopy(self.record["entries"][2])
        field_losses.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record["entries"][2], last)
        self.assertEqual(self.record["relations"][-1]["scope_refs"], ["d"])
        self.assertTrue(all(e["places"][0]["ref"] is None for e in self.record["entries"][:2]))
        q, = self.record["qualifications"]
        self.assertFalse(q["alternatives"]["exhaustive"])
        option, = q["alternatives"]["options"]
        self.assertEqual(option["assignments"], [
            dict(target=dict(record_id="l" + k, field="/ref"), value="place") for k in ("a", "b")])
        self.reject()

    def test_standalone_field(self):
        self.record["relations"][-1]["scope_refs"].pop()
        self.pin()
        field_losses.repair(self.record, [self.step], self.raw)
        self.assertNotIn("scope_refs", self.record["relations"][-1])

    def test_farmer_remains_with_caption(self):
        self.step.update(group="c", relation=None, lines=[3, 4, 7], text="Possible farmer.",
                         links=[[k, "participants", "p" + k, "person"] for k in ("a", "b")])
        self.pin()
        field_losses.repair(self.record, [self.step], self.raw)
        group = self.record["entries"][-1]
        self.assertEqual(group["evidence"], group["participants"][0]["evidence"])
        self.assertEqual(group["participants"][0]["ref"], "person")
        self.assertTrue(all(e["participants"][0]["ref"] is None for e in self.record["entries"][:2]))

    def test_changed_plan(self):
        self.step["links"].pop()
        self.reject()

    def test_unchanged_boundary_required(self):
        self.step["loss"] = 6
        self.pin()
        self.reject()

    def test_wrong_side(self):
        self.step["links"].append(["d", "places", "ld", "place"])
        self.pin()
        self.reject()

    def test_other_scope(self):
        self.record["relations"][-1]["scope_refs"].reverse()
        self.pin()
        self.reject()
