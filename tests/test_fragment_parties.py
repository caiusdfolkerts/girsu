from copy import deepcopy
from unittest import TestCase

from maintenance import fragment_parties as fp
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FragmentPartiesTests(TestCase):
    def setup_case(self, house="[e2 {d}]nin-gesz-zi-da", fragment="[...]-ga", held=False):
        self.raw = ("&P111159 = test\n#atf: lang sux\n@tablet\n@reverse\n1. "
                    + house + "\n2. " + fragment + "\n").encode()
        b = RecordBuilder("P111159", self.raw, document_type="other")
        self.r = r = b.record
        a = b.anchor(5, 0, len(house.split()))
        z = b.anchor(6, 0, len(fragment.split()))
        r["mentions"] = [
            dict(id="m1", kind="institution", part_id="part1", literal=house, evidence=[a],
                 search_form=None if held else "e2 {d}nin-gesz-zi-da"),
            dict(id="m2", kind=None, part_id="part1", literal=fragment, evidence=[z], search_form=None)]
        r["entries"].append(dict(id="e", part_id="part1", evidence=[a],
                                 participants=[dict(id="p", role="document_party", ref="m2", evidence=[z])]))
        key = dict(record_id="m1", field="/search_form")
        option = dict(id="opt", assignments=[dict(target=key.copy(), value="e2 {d}nin-gesz-zi-da")])
        extra = (dict(alternatives=dict(exhaustive=False, options=[option]), null_reason="unresolved")
                 if held else {})
        q1 = b.qualify([key], "ambiguous" if held else "well_supported", ["meaning"],
                       "The head of the house name is supplied.", [a], **extra)
        q2 = b.qualify([dict(record_id="m2", field=f) for f in ("/kind", "/search_form")],
                       "unresolved", ["meaning"], "Only a fragment survives.", [z], null_reason="unreadable")
        self.plan = [
            dict(mode="candidate" if held else "supported", mention="m1", assessment=q1, line=5,
                 literal=house, context=[[5, house.split()]], basis="Only the supplied sign gives a house."),
            dict(mode="fragment", mention="m2", assessment=q2, line=6, link="p", entry="e",
                 literal=fragment, context=[[5, house.split()], [6, fragment.split()]],
                 basis="The isolated ending gives no separate party or documentary attribution.")]
        self.pin()

    def pin(self):
        for step in self.plan:
            step["pin"] = fp.binding(self.r, step)

    def reject(self, raw=None, repin=True):
        if repin:
            self.pin()
        before = deepcopy(self.r)
        with self.assertRaises(ValueError):
            fp.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, before)

    def test_exact_trace_and_supported_house_survive(self):
        self.setup_case()
        old = deepcopy(self.r)
        edits = fp.repair(self.r, self.plan, self.raw)
        x = local_index(self.r)
        self.assertEqual(self.r["mentions"], old["mentions"])
        self.assertEqual(x["q1"]["targets"][-1], dict(record_id="m1", field="/kind"))
        self.assertEqual(x["q2"], old["qualifications"][1])
        q = x[edits[1]["assessment"]]
        self.assertEqual(q["null_reason"], "unreadable")
        self.assertEqual(q["targets"], [dict(record_id="p", field=f) for f in ("/ref", "/role")])
        self.assertEqual(x["p"], dict(old["entries"][0]["participants"][0], ref=None, role=None))
        self.reject()

    def test_existing_candidate_remains_open(self):
        self.setup_case(held=True)
        fp.repair(self.r, self.plan, self.raw)
        x = local_index(self.r)
        self.assertIsNone(x["m1"]["kind"])
        self.assertIsNone(x["m1"]["search_form"])
        opts = x["q1"]["alternatives"]
        self.assertFalse(opts["exhaustive"])
        self.assertEqual(opts["options"][0]["assignments"][-1],
                         dict(target=dict(record_id="m1", field="/kind"), value="institution"))

    def test_visible_markers_and_intact_head(self):
        for fragment in ("kiszib3 [...]", "nig2-ka9 [...]", "ur-mes"):
            self.setup_case(fragment=fragment)
            self.reject()
        self.setup_case(house="e2 {d}nin-gesz-zi-[da]")
        self.reject()

    def test_independent_assessment_or_attribution(self):
        self.setup_case()
        local_index(self.r)["q2"]["targets"].append(dict(record_id="p", field="/role"))
        self.reject()
        self.setup_case()
        self.r["relations"].append(dict(id="rel", subject_id="m2", object_id="m1"))
        self.reject()
        self.setup_case()
        local_index(self.r)["m2"]["kind"] = "person"
        self.reject()
        self.setup_case()
        local_index(self.r)["q1"]["targets"].append(dict(record_id="m1", field="/kind"))
        self.reject()

    def test_changed_context_basis_or_prior_choice(self):
        self.setup_case()
        self.reject(raw=self.raw + b"\n")
        self.plan[1]["context"][0][1] = ["kiszib3"]
        self.reject()
        self.setup_case()
        self.plan[1]["basis"] = "Changed review."
        self.reject(repin=False)
        self.setup_case(held=True)
        local_index(self.r)["q1"]["alternatives"]["exhaustive"] = True
        self.reject()

    def test_house_class_independent_of_unresolved_key(self):
        self.setup_case(house="[e2] uru11{ki}", fragment="iti sze-sag11-ku5")
        x = local_index(self.r)
        self.r["document"]["document_type"] = "account"
        x["m1"]["search_form"] = None
        x["q1"].update(support="unresolved", null_reason="unresolved")
        x["p"].update(ref="m1", evidence=x["m1"]["evidence"])
        self.r["qualifications"].append(dict(id="q3", support="well_supported", reasoning_ref="note",
            targets=[dict(record_id="d1", field="/document_type")], impact=["meaning"]))
        self.r["reasoning"].append(dict(id="note", evidence_refs=x["m1"]["evidence"] + x["m2"]["evidence"],
            premise_refs=[], text="The closing institutional caption and date support the account reading."))
        self.plan[0].update(mode="heading", heading="q3", context=self.plan[1]["context"])
        self.plan.pop()
        self.pin()
        self.r["reasoning"][-1]["evidence_refs"].pop()
        self.reject()
        self.r["reasoning"][-1]["evidence_refs"].extend(x["m2"]["evidence"])
        self.pin()
        old = deepcopy(x["q1"])
        edit, = fp.repair(self.r, self.plan, self.raw)
        x = local_index(self.r)
        self.assertIsNone(x["m1"]["search_form"])
        self.assertEqual(x["q1"], old)
        claim = x[edit["assessment"]]
        self.assertEqual(claim["targets"], [dict(record_id="m1", field="/kind")])
        mark, = claim["reading_marks"]
        self.assertEqual(mark["condition"], "restored")
        self.assertEqual(x[mark["evidence_ref"]]["spans"], [dict(line=5, token_start=0, token_end=1)])
