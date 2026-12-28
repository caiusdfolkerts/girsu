from copy import deepcopy
from unittest import TestCase

from maintenance import carried_materials as carried
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class CarriedMaterialTests(TestCase):
    def setUp(self):
        clauses = {
            5: ("ev6", "1(barig) 1(disz) 1/2(disz) sila3 5(disz) gin2 i3-nun"),
            6: ("ev29", "[...]-am3"),
            7: ("ev30", "[...] UD"),
            8: ("ev13", "1(barig) 2(disz) [... sila3 ...]-ta#-am3"),
            10: ("ev18", "3(disz) 1(u) gin2# [...]-ta-am3"),
            20: ("ev14", "la2-ia3 1(ban2) 4(disz) sila3 gin2 i3"),
        }
        raw = "&P207488 = fixture\n#atf: lang sux\n@tablet\n@obverse\n"
        raw += "".join(f"{n - 4}. {clauses[n][1]}\n" if n in clauses else "$ blank space\n" for n in range(5, 21))
        self.raw = raw.encode()
        builder = RecordBuilder("P207488", self.raw)
        for n, (ref, words) in clauses.items():
            builder.add("evidence", dict(id=ref, spans=[dict(line=n, token_start=0, token_end=len(words.split()))]))
        builder.add("evidence", dict(id="ev5", spans=[dict(line=5, token_start=6, token_end=7)]))
        self.r = r = builder.record
        item = dict(id="item2", type_id="oil", native_term_id="atf:i3-nun", designation=["ev5"])
        term = dict(id="term4", op="add", unit=None, number=None, evidence=["ev13"])
        m = dict(id="measure2", function="rate", adopted=None, subject_ref="item2",
                 expression=dict(id="expr2", rule="native_vector", terms=[term]), evidence=["ev13"])
        r["entries"].extend([dict(id="entry2", items=[item], measurements=[m], evidence=["ev13"]),
                             dict(id="entry3", items=[dict(id="item3", type_id=None)])])
        r["qualifications"].append(dict(id="q2", support="unresolved", null_reason="unresolved",
            impact=["meaning"], reasoning_ref="note", targets=[dict(record_id="measure2", field="/adopted")]))
        r["reasoning"].append(dict(id="note", evidence_refs=["ev6", "ev13", "ev14"],
                                   text="The opening and balance support the dairy-fat context."))
        self.ix = local_index(r)
        self.plan = carried._plan(r, self.raw)

    def reject(self, raw=None):
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            carried.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, before)

    def test_context_is_visible_without_releasing_the_rate(self):
        before = deepcopy(self.r)
        carried.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["qualifications"][:-1], before["qualifications"])
        self.assertEqual(self.r["qualifications"][-1]["targets"], [
            dict(record_id="item2", field="/type_id"), dict(record_id="measure2", field="/subject_ref")])
        self.assertIn("ev29", self.r["reasoning"][-1]["evidence_refs"])
        self.reject()

    def test_skip_reinterpreted_gap_or_neighbor(self):
        self.ix["item3"]["type_id"] = "oil"
        self.reject()
        self.ix["item3"]["type_id"] = None
        self.ix["note"]["text"] = "The material is unknown."
        self.reject()

    def test_reject_stale_source_and_plan(self):
        self.reject(self.raw + b" ")
        self.plan[0]["rows"][0][3] = 10
        self.reject()

    def test_reject_competing_material_target(self):
        self.ix["q2"]["targets"].append(dict(record_id="item2", field="/type_id"))
        self.reject()

    def test_reject_changing_inferred_material_into_a_rate(self):
        self.ix["measure2"]["adopted"] = {"numerator": {"components": {"barig": "1"}}}
        self.reject()
