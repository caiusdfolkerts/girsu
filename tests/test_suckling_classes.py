from copy import deepcopy
from unittest import TestCase

from maintenance import suckling_classes
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class SucklingClassTests(TestCase):
    def setUp(self):
        self.raw = b"&P109958 = test\n#atf: lang sux\n@tablet\n@obverse\n1. 2(asz@c) ab2 amar ga\n"
        b = RecordBuilder("P109958", self.raw, document_type="account")
        num, head, cap = b.anchor(5, 0, 1), b.anchor(5, 1, 2), b.anchor(5, 2, 4)
        self.r = b.record
        self.item = dict(id="item1", type_id="unclassified", native_term_id="atf:ab2", designation=[head])
        term = dict(id="term1", op="add", number="2", unit="count", evidence=[num])
        self.m = dict(id="measure1", subject_ref="item1", function="amount", evidence=[num],
                      adopted=dict(dimension="count", components={"count": "2"}, standard_ref=None),
                      expression=dict(id="expr1", rule="entity_count", terms=[term]))
        self.e = dict(id="entry1", kind="detail", items=[self.item], measurements=[self.m])
        self.r["entries"].append(self.e)
        self.rel = dict(id="rel1", type="unclassified", subject_id="entry1", evidence=[cap],
                        native_label="amar ga", value=dict(code="unclassified", native_term="amar ga"))
        self.r["relations"].append(self.rel)
        self.step = dict(entry="entry1", item="item1", measure="measure1", head=head,
                         caption=cap, relation="rel1", line=5)
        self.bind()

    def bind(self):
        self.step["pin"] = suckling_classes.binding(local_index(self.r), self.step)

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            suckling_classes.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_only_lexical_age_class_added(self):
        old = deepcopy(self.r)
        edit, = suckling_classes.repair(self.r, [self.step], self.raw)
        self.assertEqual(edit["id"], "item1")
        self.assertEqual(self.item.pop("attributes"),
                         dict(age_class=dict(value="atf:amar%20ga", evidence=[self.step["caption"]])))
        self.assertEqual(self.r, old)

    def test_disputed_attachment(self):
        self.r["qualifications"].append(dict(id="q1", support="ambiguous",
                                             targets=[dict(record_id="rel1", field="/value")]))
        self.reject()

    def test_shifted_caption(self):
        self.reject(self.raw.replace(b"amar ga", b"amar ga#"))
        self.rel["subject_id"] = "entry2"
        self.bind()
        self.reject()

    def test_several_animals_or_existing_age(self):
        self.e["items"].append(dict(id="item2", native_term_id="atf:gu4"))
        self.reject()
        self.e["items"].pop()
        self.item["attributes"] = dict(age_class=dict(value="2", evidence=[self.step["head"]]))
        self.bind()
        self.reject()

    def test_other_hold_or_rate(self):
        self.m["adopted"] = None
        self.bind()
        self.reject()
        self.m["function"] = "rate"
        self.bind()
        self.reject()

    def test_bound_and_unique(self):
        self.m["expression"]["terms"][0]["number"] = "3"
        self.reject()
        self.m["expression"]["terms"][0]["number"] = "2"
        with self.assertRaises(ValueError):
            suckling_classes.repair(self.r, [self.step, self.step], self.raw)
        self.assertNotIn("attributes", self.item)
