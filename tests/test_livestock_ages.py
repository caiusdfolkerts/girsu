from copy import deepcopy
from unittest import TestCase

from maintenance import livestock_ages
from maintenance.author import RecordBuilder
from maintenance.validator import _witness, line_tokens, local_index


class LivestockAgeTests(TestCase):
    def make_case(self, ox=False):
        sid = "P110741" if ox else "P132763"
        words = "gu4-gesz sag-gu4 2(disz)-sze3" if ox else "udu lu2-[iri] 1(disz) 1/2(disz) sila3-[ta]"
        self.raw = f"&{sid} = Example\n1. 1(disz) {words}\n".encode()
        editor = RecordBuilder(sid, self.raw)
        self.r = editor.record
        name = editor.anchor(2, 1, 4 if ox else 3)
        tag = editor.native_unit([name])
        self.item = dict(id="item1", type_id="ox" if ox else "sheep", designation=[name],
                         native_term_id=tag, attributes={"age_class": dict(value=tag, evidence=[name])})
        self.entry = dict(id="entry1", kind="detail", items=[self.item], measurements=[])
        self.r["entries"].append(self.entry)
        if ox:
            tail = editor.anchor(2, 2, 4)
            self.r["relations"].append(dict(id="rel294", type="unclassified", subject_id="entry1",
                evidence=[tail], native_label=editor.literal([tail]), value=dict(native_term=editor.literal([tail]))))
            editor.qualify([dict(record_id="rel294", field="/value")], "well_supported",
                           ["meaning"], "The sag phrase names the target.", [name])
            status, claim, rel = None, None, "rel294"
        else:
            self.entry["measurements"].append(dict(id="rate1", function="rate", adopted=dict(population_ref="item1")))
            claim = editor.qualify([dict(record_id="item1", field=f)
                                    for f in ("/type_id", "/attributes/age_class/value")],
                                   "well_supported", ["meaning"], "The sheep class uses the supplied iri.", [name])
            status, rel = "lu2-[iri]", None
        self.step = ["item1", "entry1", 2, 1, editor.literal([name]), status, claim, rel]

    def apply_review(self):
        _, lines = _witness(self.r["document"], self.raw)
        pin = livestock_ages._binding(self.r, local_index(self.r), self.step, line_tokens(lines[1]))
        livestock_ages.repair(self.r, [self.step + [pin]], self.raw)

    def rejected(self):
        expected = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply_review()
        self.assertEqual(self.r, expected)

    def test_target_remains_an_independent_relation(self):
        self.make_case(ox=True)
        expected = deepcopy(self.r)
        del local_index(expected)["item1"]["attributes"]
        self.apply_review()
        self.assertEqual(self.r, expected)

    def test_detached_target(self):
        self.make_case(ox=True)
        self.r["relations"][0]["subject_id"] = "entry2"
        self.rejected()

    def test_distinct_sheep_descriptor_preserves_marks_and_scope(self):
        self.make_case()
        before = deepcopy(self.r["reasoning"])
        self.apply_review()
        self.assertEqual(self.r["reasoning"], before)
        self.assertEqual(self.r["qualifications"][0]["targets"], [
            dict(record_id="item1", field=f) for f in ("/type_id", "/attributes/status/value")])
        self.assertEqual(set(self.item["attributes"]), {"status"})
        status = self.item["attributes"]["status"]
        self.assertEqual(status["value"], "atf:lu2-%5Biri%5D")
        self.assertEqual(local_index(self.r)[status["evidence"][0]]["spans"],
                         [dict(line=2, token_start=2, token_end=3)])

    def test_disputed_class(self):
        self.make_case()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.rejected()

    def test_competing_status(self):
        self.make_case()
        self.item["attributes"]["status"] = dict(value="atf:su-ga", evidence=["other"])
        self.rejected()

    def test_rate_for_another_subject(self):
        self.make_case()
        self.entry["measurements"][0]["adopted"]["population_ref"] = "item2"
        self.rejected()
