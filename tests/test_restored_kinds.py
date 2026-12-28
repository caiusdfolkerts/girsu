from copy import deepcopy
from unittest import TestCase

from maintenance import restored_kinds as kinds
from maintenance.author import RecordBuilder


class RestoredKindsTests(TestCase):
    def setup_reading(self, supplied="[dumu a2-zi-da]", separate=False):
        self.raw = ("&P206544 = test\n#atf: lang sux\n@tablet\n@obverse\n1. " + supplied + "\n").encode()
        b = RecordBuilder("P206544", self.raw, document_type="other")
        self.r = r = b.record
        b.add("evidence", dict(id="clause", spans=[dict(line=5, token_start=0, token_end=2)]))
        b.add("evidence", dict(id="name", spans=[dict(line=5, token_start=1, token_end=2)]))
        r["mentions"].append(dict(id="m4", kind="person", literal=supplied.split()[1],
                                  search_form=None, part_id="part2", evidence=["name"]))
        r["relations"].append(dict(id="rel3", type="child_of", object_id=None))
        endpoint = dict(record_id="rel3", field="/object_id")
        search = dict(record_id="m4", field="/search_form")
        targets = [endpoint]
        assignments = [dict(target=endpoint.copy(), value="m4")]
        options = [dict(id="yes", assignments=assignments)]
        if separate:
            options.append(dict(id="no", assignments=[dict(target=endpoint.copy(), value=None)]))
            r["qualifications"].append(dict(id="q1", targets=[search], support="unresolved",
                                            reasoning_ref="other"))
        else:
            targets.append(search)
            assignments.append(dict(target=search.copy(), value="a2-zi-da"))
        r["qualifications"].append(dict(id="q3", targets=targets, support="ambiguous",
                                        reasoning_ref="note", null_reason="unresolved",
                                        alternatives=dict(exhaustive=False, options=options)))
        r["reasoning"].append(dict(id="note", evidence_refs=["clause"], premise_refs=[],
                                   text="The parent phrase is wholly supplied."))
        self.step = dict(mention="m4", assessment="q3", kind="person", supply=[5, 0, 2, supplied],
                         basis="Only the proposed parent clause adds another person.")
        self.step["pin"] = kinds.binding(r, self.step)

    def reject(self, raw=None, repin=False):
        old = deepcopy(self.r)
        if repin:
            self.step["pin"] = kinds.binding(self.r, self.step)
        with self.assertRaises(ValueError):
            kinds.repair(self.r, [self.step], raw or self.raw)
        self.assertEqual(self.r, old)

    def test_kind_follows_existing_option(self):
        self.setup_reading()
        expected = deepcopy(self.r)
        expected["mentions"][0]["kind"] = None
        q = expected["qualifications"][0]
        target = dict(record_id="m4", field="/kind")
        q["targets"].append(target)
        q["alternatives"]["options"][0]["assignments"].append(dict(target=target, value="person"))
        expected["reasoning"][0]["text"] += " " + self.step["basis"]
        kinds.repair(self.r, [self.step], self.raw)
        self.assertEqual(self.r, expected)
        self.reject(repin=True)

    def test_explicit_null_parent_remains_null(self):
        self.setup_reading(separate=True)
        kinds.repair(self.r, [self.step], self.raw)
        first, second = self.r["qualifications"][-1]["alternatives"]["options"]
        self.assertEqual(first["assignments"][-1]["value"], "person")
        self.assertIsNone(second["assignments"][-1]["value"])
        self.assertEqual(self.r["qualifications"][0]["targets"], [dict(record_id="m4", field="/search_form")])

    def test_visible_name_or_active_reference(self):
        self.setup_reading("[dumu a2]-zi-da")
        self.reject()
        self.setup_reading()
        self.r["entries"].append(dict(id="e", participants=[dict(id="p", ref="m4")]))
        self.reject(repin=True)

    def test_independent_assessment_or_adopted_key(self):
        self.setup_reading()
        self.r["qualifications"].append(dict(id="q4", support="well_supported", reasoning_ref="r4",
                                              targets=[dict(record_id="m4", field="/kind")]))
        self.reject(repin=True)
        self.setup_reading()
        self.r["mentions"][0]["search_form"] = "a2-zi-da"
        self.reject(repin=True)

    def test_changed_source_basis_or_option(self):
        self.setup_reading()
        self.reject(raw=self.raw + b"\n")
        self.step["basis"] = "The new interpretation."
        self.reject()
        self.setup_reading(separate=True)
        self.r["qualifications"][-1]["alternatives"]["options"][1]["assignments"][0]["value"] = "m5"
        self.reject(repin=True)
