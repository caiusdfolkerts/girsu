from copy import deepcopy
from unittest import TestCase

from maintenance import lost_beneficiaries as lb
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class LostBeneficiaryTests(TestCase):
    def fixture(self, ration=False, tail="[...]"):
        if ration:
            lines = ["4(asz) 4(barig) sza3-gal erin2", "3(barig) 4(ban2) sza3-gal " + tail,
                     "1(asz) 1(ban2) sza3-gal he2-dab5", "ur-sa6-ga engar", "ugula ur-dun"]
        else:
            lines = ["1(barig) ur-e2-an-na", "1(barig) " + tail,
                     "1(barig) lu2-gi-na", "sze szuku#-ra sza3-gu4"]
        self.raw = ("&P111159 = test\n#atf: lang sux\n@tablet\n@reverse\n"
                    + "".join(f"{i}. {z}\n" for i, z in enumerate(lines, 1))).encode()
        b = RecordBuilder("P111159", self.raw, document_type="account")
        r = self.record = b.record
        for line in (5, 6, 7):
            words = lines[line - 5].split()
            ref = b.anchor(line, 0, len(words))
            measure = dict(id=f"v{line}", subject_ref=f"i{line}", function="amount",
                           adopted=dict(dimension="capacity", components=(
                               {5: {"gur": "4", "barig": "4"}, 6: {"barig": "3", "ban2": "4"},
                                7: {"gur": "1", "ban2": "1"}}[line] if ration else {"barig": "1"})))
            e = dict(id=f"e{line}", part_id="tablet", kind="detail", evidence=[ref],
                     items=[dict(id=f"i{line}", type_id="barley")], measurements=[measure])
            r["entries"].append(e)
            if line == 6:
                text = ("The provisioned group after sza3-gal is lost." if ration
                        else "An allowance before a lost party name.")
                q = b.qualify([dict(record_id="e6", field="/kind")], "unresolved",
                              ["meaning", "permitted_use"], text, [ref])
            else:
                r["mentions"].append(dict(id=f"m{line}", part_id="tablet", literal=words[-1],
                                          kind="collective" if ration else "person",
                                          evidence=[b.anchor(line, len(words) - 1, len(words))]))
                e["participants"] = [dict(id=f"p{line}", role="beneficiary", ref=f"m{line}", evidence=[ref])]
        if ration:
            for n, role, start in ((8, "associated_person", 0), (9, "supervisor", 1)):
                r["mentions"].append(dict(id=f"m{n}", part_id="tablet", kind="person",
                                          literal=lines[n - 5].split()[start], evidence=[b.anchor(n, start, start + 1)]))
                for i in [1, 2]:
                    r["entries"][i].setdefault("participants", []).append(
                        dict(id=f"p{i}{n}", role=role, ref=f"m{n}", evidence=[b.anchor(n, 0, 2)]))
        self.plan = dict(mode="ration" if ration else "allowance", rows=[[6, "e6", q]],
                         peers=[[5, "e5"], [7, "e7"]], context=[[i, t] for i, t in enumerate(lines[3:], 8)],
                         basis="The neighboring allowances place the beneficiary here.")
        self.plan["pin"] = lb.binding(r, self.plan)
        self.x = local_index(r)

    def reject(self, repin=True, raw=None):
        if repin:
            self.plan["pin"] = lb.binding(self.record, self.plan)
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            lb.repair(self.record, self.plan, raw or self.raw)
        self.assertEqual(self.record, before)

    def test_loss_and_inference_are_independent(self):
        for ration in (False, True):
            self.fixture(ration)
            before = deepcopy(self.record)
            step, = lb.repair(self.record, self.plan, self.raw)
            x = local_index(self.record)
            for k in ("mentions", "relations"):
                self.assertEqual(self.record[k], before[k])
            party = x[step["link"]]
            self.assertEqual(party, dict(id=step["link"], ref=None, role="beneficiary", evidence=x["e6"]["evidence"]))
            self.assertEqual(x["e6"]["participants"], before["entries"][1].get("participants", []) + [party])
            self.assertEqual(x["e6"]["measurements"], before["entries"][1]["measurements"])
            self.assertEqual(x["e6"]["kind"], "detail")
            hold, basis = x[step["claim"]], x[step["role_claim"]]
            self.assertEqual(hold["targets"], [dict(record_id=step["link"], field="/ref")])
            self.assertEqual(hold["null_reason"], "unreadable")
            self.assertEqual(hold["support"], "unresolved")
            sign, = hold["reading_marks"]
            self.assertEqual(sign["condition"], "unreadable")
            offset = 3 if ration else 1
            self.assertEqual(x[sign["evidence_ref"]]["spans"],
                             [dict(line=6, token_start=offset, token_end=offset + 1)])
            self.assertEqual(basis["support"], "well_supported")
            self.assertEqual(basis["targets"], [dict(record_id=step["link"], field="/role")])
            self.reject()

    def test_changed_name_or_quantity(self):
        for tail in ("ur-mes", "lu2-[...]", "1(ban2) [...]"):
            self.fixture(tail=tail)
            self.reject()
        self.fixture()
        self.x["v6"]["adopted"] = None
        self.reject()
        self.fixture()
        self.x["v6"]["adopted"]["components"]["barig"] = "2"
        self.reject()

    def test_scope_and_competing_links(self):
        self.fixture()
        self.x["e6"]["participants"] = [self.x["p5"]]
        self.reject()
        self.fixture(ration=True)
        self.x["p19"]["ref"] = "m8"
        self.reject()
        self.fixture()
        self.x["p5"]["role"] = "source"
        self.reject()
        self.fixture()
        self.x["e6"]["kind"] = "total"
        self.reject()

    def test_unrelated_or_wider_hold(self):
        self.fixture()
        self.x["reason1"]["text"] = "Possible recap with no sum marker."
        self.reject()
        self.fixture()
        self.x["q1"]["targets"].append(dict(record_id="v6", field="/adopted"))
        self.reject()
        self.fixture()
        self.x["q1"]["alternatives"] = dict(exhaustive=False, options=[])
        self.reject()
        self.fixture()
        self.record["qualifications"].append(dict(id="q2", reasoning_ref="reason1", support="unresolved",
                                                 targets=[dict(record_id="e6", field="/participants")]))
        self.reject()

    def test_predecessor_and_plan_binding(self):
        self.fixture()
        self.reject(raw=self.raw + b"\n")
        self.plan["basis"] = "Changed assessment."
        self.reject(repin=False)
        self.fixture()
        self.plan["context"][0][1] = "changed"
        self.reject()
        self.fixture()
        self.plan["rows"] *= 2
        self.reject()
