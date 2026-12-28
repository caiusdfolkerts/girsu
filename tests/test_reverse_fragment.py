from copy import deepcopy
from unittest import TestCase

from maintenance import reverse_fragment
from maintenance.storage import digest
from maintenance.validator import local_index


class ReverseFragmentTests(TestCase):
    def setUp(self):
        self.raw = b"&P114582 = Example\n1. 6(gesz2) udu\n1. 9(gesz2) [...] 6(gesz2) [...]\n"
        spans = [(4, 2, 1, 2), (20, 3, 0, 1), (21, 3, 1, 2),
                 (22, 3, 2, 3), (23, 3, 3, 4), (24, 3, 0, 4)]
        ev = [dict(id=f"ev{n}", spans=[dict(line=line, token_start=a, token_end=b)])
              for n, line, a, b in spans]
        doc = dict(source_id="P114582", source_version=dict(bytes=len(self.raw), sha256=digest(self.raw)),
                   evidence=ev, important_uncertainty=["q6", "q7", "q8"])
        terms = [dict(id=f"term{n}", number=value, unit="count")
                 for n, value in enumerate(("540", None, "360", None), 9)]
        measure = dict(id="measure6", adopted=None, subject_ref="item6", expression=dict(terms=terms))
        entry = dict(id="entry6", items=[dict(id="item6", type_id=None)], measurements=[measure])
        claims, reasons = [], []
        for n in (6, 7, 8):
            target = (dict(record_id="measure6", field="/adopted") if n == 6 else
                      dict(record_id="item6", field="/type_id"))
            claims.append(dict(id=f"q{n}", targets=[target], support="unresolved",
                               null_reason="not_written" if n == 7 else "unreadable",
                               impact=["meaning"], reasoning_ref=f"reason{n}"))
            reasons.append(dict(id=f"reason{n}", text=f"Previous assessment {n}.",
                                evidence_refs=["ev24", "ev4"] if n == 7 else ["ev24"],
                                premise_refs=[]))
        self.r = dict(document=doc, entries=[entry], qualifications=claims, reasoning=reasons)
        self.plan = [dict(claim="q8", binding=reverse_fragment._binding(self.r, local_index(self.r)),
                          text="The two surviving numerals do not determine the subject.")]

    def apply(self):
        return reverse_fragment.repair(self.r, self.plan, self.raw)

    def test_merge_only_the_two_identical_target_holds(self):
        old = deepcopy(self.r)
        edit, = self.apply()
        self.assertEqual(edit["id"], "q8")
        self.assertEqual(self.r["entries"], old["entries"])
        self.assertEqual(self.r["qualifications"], old["qualifications"][::2])
        self.assertEqual(self.r["reasoning"][1]["evidence_refs"], ["ev24", "ev4"])
        self.assertEqual(self.r["document"]["important_uncertainty"], ["q6", "q8"])
        self.assertEqual(edit["withdrawn"]["qualification"], old["qualifications"][1])
        self.assertEqual(edit["before"], old["reasoning"][2])

    def test_changed_earlier_repair_and_numeric_value_fail_closed(self):
        for key in ("reason7", "term9"):
            with self.subTest(key=key):
                self.setUp()
                obj = local_index(self.r)[key]
                if key == "reason7":
                    obj["text"] = "Different earlier repair."
                else:
                    obj["number"] = "600"
                before = deepcopy(self.r)
                with self.assertRaises(ValueError):
                    self.apply()
                self.assertEqual(before, self.r)

    def test_shared_hold_or_modified_witness_is_rejected(self):
        self.r["reasoning"].append(dict(id="unused", premise_refs=["q7"]))
        with self.assertRaises(ValueError):
            self.apply()
        self.setUp()
        self.raw = self.raw.replace(b"udu", b"udu#")
        with self.assertRaises(ValueError):
            self.apply()
