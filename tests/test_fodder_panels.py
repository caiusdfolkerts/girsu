from copy import deepcopy
from unittest import TestCase

from maintenance import fodder_panels
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FodderPanelTest(TestCase):
    def setUp(self):
        body = []
        for party in ("lu2-kal-la", "ur-{d}ba-ba6"):
            body += ["2(disz) udu ba-szim 1(disz) 1/2(disz) sila3-ta",
                     "2(disz) udu ba-szim 1(disz) sila3-ta", "3(disz) udu 1(disz) sila3-ta",
                     "4(ban2) sze " + party]
        self.raw = ("&P999999 = Test\n#atf: lang sux\n@tablet\n@obverse\n" +
                    "".join(f"{n}. {v}\n" for n, v in enumerate(body, 1))).encode()
        b = RecordBuilder("P999999", self.raw)
        self.r, self.plan = b.record, []
        for i in (0, 4):
            rows = []
            for j in range(i, i + 3):
                ev = b.anchor(j + 5, 0, len(body[j].split()))
                rows.append(b.add("entries", dict(kind="detail", evidence=[ev],
                    measurements=[dict(function="amount"), dict(function="rate")] ), "entry"))
            n = i + 8
            line, mark, name = b.anchor(n, 0, 3), b.anchor(n, 1, 2), b.anchor(n, 2, 3)
            ref = b.add("mentions", dict(evidence=[name], kind="person", literal=body[i + 3].split()[-1]))
            links = [dict(id="link" + str(i), role="associated_person", ref=ref, evidence=[name])]
            if i:
                for j, k in enumerate(rows):
                    local_index(self.r)[k]["participants"] = [dict(links[0], id="party" + str(j))]
                links = []
            item = dict(id="item" + str(i), type_id="barley", designation=[mark])
            g = b.add("entries", dict(kind="detail", evidence=[line], participants=links, items=[item],
                     measurements=[dict(function="amount", subject_ref=item["id"])]), "entry")
            self.plan.append(dict(scope=rows, party=ref, line=n, grain=g, mark=mark, caption=line,
                                  reason="Separate local panels."))

    def apply(self):
        for s in self.plan:
            s["pin"] = fodder_panels.binding(self.r, s)
        return fodder_panels.repair(self.r, self.plan, self.raw)

    def test_existing_parties_and_entries_survive(self):
        before = deepcopy(self.r)
        edits = self.apply()
        self.assertEqual(self.r["entries"], before["entries"])
        self.assertEqual(self.r["mentions"], before["mentions"])
        for s, edit in zip(self.plan, edits, strict=True):
            z = local_index(self.r)[edit["id"]]
            self.assertEqual((z["subject_id"], z["scope_refs"]), (s["grain"], s["scope"]))
        with self.assertRaises(ValueError):
            self.apply()

    def test_same_quantity_across_panels(self):
        original = deepcopy(self.r)
        self.plan[1]["scope"][1] = self.plan[0]["scope"][1]
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(original, self.r)

    def test_changed_party(self):
        a, b = self.plan
        a["party"], b["party"] = b["party"], a["party"]
        with self.assertRaises(ValueError):
            self.apply()
