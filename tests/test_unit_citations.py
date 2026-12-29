"""An explicit unit belongs in the term citation even if a larger span includes it."""
from copy import deepcopy
from unittest import TestCase

from maintenance import unit_citations
from maintenance.author import RecordBuilder
from maintenance.validator import local_index, publication


class UnitCitations(TestCase):
    def fixture(self, line="5(asz) 3(barig) sze gur", *, owner=True):
        original = f"&P999998 = Example\n1. {line}\n".encode()
        b = RecordBuilder("P999998", original, "Example", "inventory")
        part = b.add("parts", dict(kind="tablet", parent_id=None,
                                  line_ranges=[dict(start=2, end=3)]))
        first = b.anchor(2, 0, 1)
        pos = line.split().index("3(barig)")
        small = b.anchor(2, pos, pos + 1)
        clause = b.anchor(2, 0, len(line.split()))
        b.quantity_panel(part, "detail", [clause], [
            dict(type_id="barley", designation=[b.anchor(2, 2, 3)],
                 rule="native_vector", dimension="capacity", adopt=True,
                 evidence=[clause] if owner else [first, small],
                 terms=[b.term([first], "gur"), b.term([small], "barig")])])
        b.coverage("complete")
        return b

    def test_postposed_sign_with_and_without_enclosing_citation(self):
        for owner in (False, True):
            with self.subTest(owner=owner):
                b = self.fixture(owner=owner)
                before = deepcopy(b.record)
                plan = list(unit_citations.candidates(b.record, b.original))
                self.assertEqual(len(plan), 1)
                self.assertEqual(plan[0][2:], [2, 3, not owner])
                self.assertTrue(any("cite the written unit" in err
                                    for err in publication.errors(b.record, b.original)))
                edit, = unit_citations.repair(b.record, plan, b.original)
                self.assertEqual(b.literal([edit["evidence"]]), "gur")
                self.assertFalse(list(unit_citations.candidates(b.record, b.original)))
                b.build()
                changed = local_index(b.record)
                self.assertEqual(changed[edit["id"]]["evidence"].pop(), edit["evidence"])
                if not owner:
                    self.assertEqual(changed[edit["measurement"]]["evidence"].pop(), edit["evidence"])
                self.assertEqual(b.record["document"]["evidence"].pop()["id"], edit["evidence"])
                self.assertEqual(b.record, before)

    def test_adjacent_unit_reuses_existing_anchor(self):
        b = self.fixture("5(asz) gur sze 3(barig)")
        ref = b.anchor(2, 1, 2)
        plan = list(unit_citations.candidates(b.record, b.original))
        old = deepcopy(b.record["document"]["evidence"])
        with self.assertRaisesRegex(ValueError, "changed unit citation"):
            unit_citations.repair(b.record, [[*plan[0][:3], 3, False]], b.original)
        edit, = unit_citations.repair(b.record, plan, b.original)
        self.assertEqual(edit["evidence"], ref)
        self.assertEqual(b.record["document"]["evidence"], old)
        b.build()

    def test_do_not_extend_an_uncertain_or_unrelated_term(self):
        for line in ("5(asz) 3(barig) sze gur#", "5(asz) 3(barig) sze [gur]",
                     "5(asz) 3(barig) sze gur gur", "5(asz) 3(barig) sze 1(asz) gur",
                     "5(asz) 3(barig) sze x gur", "5(asz) 3(barig) sze"):
            with self.subTest(line=line):
                b = self.fixture(line)
                self.assertFalse(list(unit_citations.candidates(b.record, b.original)))
        b = self.fixture()
        m = b.record["entries"][0]["measurements"][0]
        term = m["expression"]["terms"][0]
        for field, value in (("unit", "atf:gur"), ("unit_evidence", term["evidence"]),
                             ("deleted", True), ("number", "6"), ("op", "subtract")):
            before = term.copy()
            term[field] = value
            self.assertFalse(list(unit_citations.candidates(b.record, b.original)))
            term.clear()
            term.update(before)
        b.record["qualifications"] = [dict(id="q", support="ambiguous", targets=[
            dict(record_id=m["id"], field="/adopted")])]
        self.assertFalse(list(unit_citations.candidates(b.record, b.original)))
