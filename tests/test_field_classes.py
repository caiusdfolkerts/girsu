from copy import deepcopy
from unittest import TestCase

from maintenance import field_classes
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FieldClassTests(TestCase):
    def setUp(self):
        self.raw = b"&P102006 = test\n#atf: lang sux\n@tablet\n@obverse\n1. 2(esze3) GAN2 bala-a 1(asz)-ta\n"
        b = RecordBuilder("P102006", self.raw, document_type="account")
        num, head, cap = b.anchor(5, 0, 1), b.anchor(5, 1, 2), b.anchor(5, 2, 3)
        self.r = b.record
        self.item = dict(id="item1", type_id="land", native_term_id="atf:GAN2", designation=[head])
        self.other = dict(id="item2", type_id="barley", native_term_id=None, designation=None)
        self.m = dict(id="measure1", subject_ref="item1", function="amount", evidence=[num],
                      adopted=dict(dimension="area", components={"esze3": "2"}, standard_ref=None))
        self.rate = dict(id="measure2", subject_ref="item2", function="rate", adopted=None,
                         evidence=[b.anchor(5, 3, 4)])
        self.e = dict(id="entry1", kind="detail", items=[self.item, self.other],
                      measurements=[self.m, self.rate])
        self.r["entries"].append(self.e)
        self.rel = dict(id="rel1", type="unclassified", subject_id="entry1", evidence=[cap],
                        native_label="bala-a", value=dict(code="unclassified", native_term="bala-a"))
        self.r["relations"].append(self.rel)
        self.step = dict(entry="entry1", item="item1", head=head, caption=cap,
                         relation="rel1", line=5, offset=2, term="bala-a")
        self.bind()

    def bind(self):
        self.step["pin"] = field_classes.binding(local_index(self.r), self.step)

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            field_classes.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_only_lexical_status(self):
        old = deepcopy(self.r)
        edit, = field_classes.repair(self.r, [self.step], self.raw)
        self.assertEqual(edit["id"], "item1")
        self.assertEqual(self.item.pop("attributes"),
                         dict(status=dict(value="atf:bala-a", evidence=[self.step["caption"]])))
        self.assertEqual(self.r, old)

    def test_caption_disputed(self):
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
                                             targets=[dict(record_id="rel1", field="/value")]))
        self.reject()

    def test_changed_source_or_caption(self):
        self.reject(self.raw.replace(b"bala-a", b"bala-a#"))
        self.rel["subject_id"] = "entry2"
        self.bind()
        self.reject()

    def test_rate_or_second_field(self):
        self.step["item"] = "item2"
        self.reject()
        self.step["item"] = "item1"
        self.other["type_id"] = "land"
        self.bind()
        self.reject()

    def test_derived_or_existing(self):
        self.m["derivation"] = {"id": "recipe1"}
        self.bind()
        self.reject()
        self.m.pop("derivation")
        self.item["attributes"] = dict(status=dict(value="atf:bala-a", evidence=[self.step["caption"]]))
        self.bind()
        self.reject()

    def test_attachment_scope(self):
        self.rel["scope_refs"] = ["entry2"]
        self.bind()
        self.reject()

    def test_duplicates_and_reanchor(self):
        with self.assertRaises(ValueError):
            field_classes.repair(self.r, [self.step, self.step], self.raw)
        self.assertNotIn("attributes", self.item)
        self.step["reanchor"] = True
        self.reject()

    def test_bound_and_local(self):
        self.rate["function"] = None
        self.reject()
        self.rate["function"] = "rate"
        self.step["offset"] = 3
        self.reject()
