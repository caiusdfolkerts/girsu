from copy import deepcopy
from unittest import TestCase

from maintenance import work_counterparts as work
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class WorkCounterpartTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999999 = Test\n1. 2(disz) gurusz\n2. 4(disz) gurusz\n"
                    b"3. a2-bi 7(disz) gurusz u4 1(disz)-sze3\n")
        b = RecordBuilder("P999999", self.raw, document_type="account")
        self.r = r = b.record
        refs = []
        for n, value in enumerate(["2", "4", "7"], 1):
            is_work = n == 3
            anchor = b.anchor(n + 1, 0, 5 if is_work else 2)
            refs.append(anchor)
            term = b.term([b.anchor(n + 1, int(is_work), int(is_work) + 1)], None)
            self.assertEqual(term["number"], value)
            m = dict(id=f"m{n}", evidence=[anchor], function="relative_work" if is_work else "amount",
                     expression=b.expression("entity_count", [term]),
                     adopted=dict(components={"count": value}, dimension="count", standard_ref=None))
            r["entries"].append(dict(id=f"e{n}", kind="detail", part_id="tablet",
                                     evidence=[anchor], measurements=[m]))
        claim = b.qualify([dict(record_id="m3", field="/adopted")], "well_supported", ["meaning"],
                          "The assessment closes the two preceding rows.", refs)
        self.step = dict(work="e3", basis=["e1", "e2"], relation="work_for_e3",
                         claims=[claim], evidence=refs, amounts=["m1", "m2", "m3"],
                         line=4, anchor=anchor, reason="Keep the written assessment as a separate figure.")

    def prior(self):
        self.step["relation"] = "prior"
        label = "a2-bi 7(disz) gurusz u4 1(disz)-sze3"
        self.r["relations"].append(dict(id="prior", type="unclassified", native_label=label,
                subject_id="e3", value=dict(code="unclassified", native_term=label),
                scope_refs=["e3"], evidence=[self.step["anchor"]]))

    def plan(self):
        return dict(rows=[self.step], pin=work.binding(self.r, [self.step]))

    def reject(self, plan=None, original=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            work.repair(self.r, plan or self.plan(), original or self.raw)
        self.assertEqual(self.r, old)

    def test_new_caption_keeps_figures(self):
        before = deepcopy(self.r)
        change, = work.repair(self.r, self.plan(), self.raw)
        self.assertEqual(change["basis"], ["e1", "e2"])
        self.assertEqual(self.r["relations"][0]["scope_refs"], change["basis"])
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["document"], before["document"])
        self.assertEqual(self.r["qualifications"][:-1], before["qualifications"])
        self.assertEqual(self.r["qualifications"][-1]["targets"],
                         [dict(record_id=change["id"], field="/scope_refs")])
        self.reject()

    def test_existing_self_scope(self):
        self.prior()
        before = deepcopy(self.r["relations"][0])
        work.repair(self.r, self.plan(), self.raw)
        self.assertEqual(self.r["relations"], [dict(before, scope_refs=["e1", "e2"])])

    def test_conflicting_reference(self):
        self.prior()
        self.r["relations"][0]["scope_refs"] = ["e2"]
        self.reject()
        self.step["relation"] = "work_for_e3"
        self.reject()

    def test_changed_qualification_and_value(self):
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()
        self.r["qualifications"][0]["support"] = "well_supported"
        local_index(self.r)["m3"]["adopted"]["components"]["count"] = "6"
        self.reject()

    def test_changed_order_or_reading(self):
        self.reject(original=self.raw + b" ")
        plan = self.plan()
        self.step["reason"] = "Changed."
        self.reject(plan)
        self.step["basis"].reverse()
        self.reject()
        self.step["amounts"][:2] = ["m2", "m1"]
        self.reject()
