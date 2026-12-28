from copy import deepcopy
from unittest import TestCase

from maintenance import component_support
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class ComponentSupportTests(TestCase):
    def fixture(self, token="2(asz)#"):
        self.original = f"&P999999 = Example\n1. 1(u) {token} 3(ban2) sze gur\n".encode()
        b = RecordBuilder("P999999", self.original, document_type="account")
        lot, digit = b.anchor(2, 0, 5), b.anchor(2, 1, 2)
        item = b.item("barley", [b.anchor(2, 3, 4)])
        terms = [b.term([b.anchor(2, 0, 1)], "gur"), b.term([digit], "gur"),
                 b.term([b.anchor(2, 2, 3)], "ban2")]
        m = b.quantity(item, terms, [lot], rule="native_vector", dimension="capacity", adopt=True)
        b.record["entries"].append(dict(id="entry", kind="detail", evidence=[lot],
                                        part_id="tablet", items=[item], measurements=[m]))
        self.term = m["expression"]["terms"][1]
        q = b.qualify([dict(record_id=self.term["id"], field="/number")],
                      "well_supported", ["meaning", "evidence_dependence"],
                      "The marked two contributes to twelve gur.", [digit])
        self.record = b.record
        self.measurement = m
        self.part = dict(measurement=m["id"], field="/adopted/components/gur",
                         operands=[dict(term=self.term["id"], signs=[[2, 1, token]])])
        self.step = dict(qualification=q, components=[self.part])
        self.pin()

    def pin(self):
        self.step["pin"] = component_support.binding(
            self.record["document"], local_index(self.record), self.step)

    def apply(self):
        return component_support.repair(self.record, [self.step], self.original)

    def test_only_the_component(self):
        for token in ("2(asz)#", "[2(asz)]", "2(asz)?", "2(asz)!"):
            self.fixture(token)
            old = deepcopy(self.record)
            edit, = self.apply()
            target = self.record["qualifications"][0]["targets"].pop()
            self.assertEqual(edit["appended"], [target])
            self.assertEqual(target, dict(record_id=self.measurement["id"],
                                          field="/adopted/components/gur"))
            self.assertEqual(self.record, old)

    def test_rate_has_distinct_axes(self):
        self.fixture()
        m = self.measurement
        m["function"] = "rate"
        m["adopted"] = dict(numerator=m["adopted"], population_ref="sheep",
                            denominator=dict(dimension="count", components={"count": "1"},
                                             standard_ref=None))
        self.part["field"] = "/adopted/denominator/components/count"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.part["field"] = "/adopted/numerator/components/gur"
        self.pin()
        edit, = self.apply()
        self.assertEqual(edit["appended"][0]["field"], self.part["field"])

    def test_no_extension_for_ambiguous_or_detached_readings(self):
        self.fixture()
        self.record["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.record["reasoning"][0]["evidence_refs"] = self.measurement["expression"]["terms"][0]["evidence"]
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        for token in ("2(asz)", "2(asz)-ta#", "2(asz)-[ta]"):
            self.fixture(token)
            with self.assertRaises(ValueError):
                self.apply()

    def test_no_stale_or_repeated_edits(self):
        self.fixture()
        self.original = self.original.replace(b"#", b"!")
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.record["reasoning"][0]["text"] = "Unrelated reading."
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.apply()
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()

    def test_native_value_and_operand_must_match(self):
        self.fixture()
        self.measurement["adopted"]["components"]["gur"] = "2"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.term["number"] = "3"
        self.measurement["adopted"]["components"]["gur"] = "13"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()
        self.fixture()
        self.term["deleted"] = True
        self.measurement["adopted"]["components"]["gur"] = "10"
        self.pin()
        with self.assertRaises(ValueError):
            self.apply()

    def test_wrong_unit_and_partial_application(self):
        self.fixture()
        self.step["components"].append(dict(self.part, field="/adopted/components/ban2"))
        self.pin()
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(old, self.record)
