from copy import deepcopy
from unittest import TestCase

from maintenance import document_genres as genres
from maintenance.author import RecordBuilder


class DocumentGenreTests(TestCase):
    def build(self, sid, lines, claim=None, phrase=None):
        header = f"&{sid} = test\n#atf: lang sux\n@tablet\n@obverse\n"
        self.raw = (header + "".join(f"{i - 4}. {lines[i][1]}\n" if i in lines else "$ blank space\n"
                                     for i in range(5, max(lines) + 1))).encode()
        b = RecordBuilder(sid, self.raw, document_type="other")
        b.coverage("complete")
        self.r = r = b.record
        for n, (k, words) in lines.items():
            b.add("evidence", dict(id=k, spans=[dict(line=n, token_start=0, token_end=len(words.split()))]))
        if claim:
            r["qualifications"].append(dict(id=claim, targets=[dict(record_id="d1", field="/document_type")],
                                            support="well_supported", reasoning_ref="reason", impact=["meaning"]))
            r["reasoning"].append(dict(id="reason", text=phrase, evidence_refs=[k for k, _ in lines.values()]))
        return r

    def letter(self):
        r = self.build("P134206", {5: ("ev1", "ur-{d}nansze-ra"), 6: ("ev2", "u3-na-a-du11"),
                                   11: ("ev3", "he2-na-ab-szum2-mu")},
                       "q5", "Actual letter address/formula and prospective commands.")
        r["entries"].append(dict(id="entry1", action=dict(id="action1", state="intended")))
        self.plan = [genres._plan(r, self.raw)]

    def agreement(self):
        r = self.build("P129801", {
            5: ("ev1", "2(disz) 1/2(disz) gin2 ku3-babbar"),
            6: ("ev2", "ku3 ur5-ra masz-bi 1(u) gin2 1(disz) gin2 ga2-ga2-dam"),
            9: ("ev4", "nig2-{d}ba-ba6 szu ba-ti"), 11: ("ev6", "su-su-dam"),
            13: ("ev7", "mu lugal i3-pa3"), 14: ("ev18", "igi a-ba-da-di ma2-lah5-sze3"),
            15: ("ev21", "igi ur-{d}en-ki x-x-sze3"), 17: ("ev24", "igi lugal#?-x-sze3"),
            18: ("ev26", "igi# masz#-tur ku3#?-dim2#?-sze3#")})
        for i, phrase in [(1, "connected loan and repayment"), (7, "silver as loan principal"),
                          (10, "witness role")]:
            r["qualifications"].append(dict(id=f"q{i}", support="well_supported", impact=["meaning"],
                                            reasoning_ref=f"r{i}", targets=[dict(record_id="e1", field="/kind")]))
            r["reasoning"].append(dict(id=f"r{i}", text=phrase))
        witnesses = [dict(id=f"l{j}", role="witness") for j in range(4)]
        r["entries"].extend([dict(id="e1", participants=witnesses,
                                  action=dict(type="receipt", state="source_asserts_completed")),
                             dict(id="e2", action=dict(type="obligation", state="owed"))])
        r["relations"].append(dict(id="rel2", scope_refs=["e1", "e2"]))
        self.plan = [genres._plan(r, self.raw)]

    def reject(self, raw=None):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            genres.repair(self.r, self.plan, raw or self.raw)
        self.assertEqual(self.r, old)

    def test_letter_changes_only_the_document_index(self):
        self.letter()
        expected = deepcopy(self.r)
        expected["document"]["document_type"] = "letter"
        genres.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r, expected)
        self.reject()

    def test_legal_record_reuses_assessment(self):
        r = self.build("P128445", {5: ("case", "di til-la"), 10: ("confirm", "ba-na-gi-in")},
                       "q4", "Whole completed legal-case/confirmation memorandum.")
        self.plan = [genres._plan(r, self.raw)]
        edit, = genres.repair(r, self.plan, self.raw)
        self.assertEqual(edit["assessment"], "q4")
        self.assertEqual(r["document"]["document_type"], "legal_record")
        self.assertEqual(len(r["qualifications"]), 1)

    def test_unsettled_genre_or_no_command(self):
        self.letter()
        self.r["qualifications"][0]["support"] = "ambiguous"
        self.reject()
        self.letter()
        self.r["entries"][0]["action"]["state"] = "stated"
        self.reject()

    def test_stale_witness_or_plan(self):
        self.letter()
        self.reject(self.raw.replace(b"u3-na-a-du11", b"u3-na-du11"))
        self.plan[0]["result"] = "account"
        self.reject()

    def test_agreement_has_separate_genre_assessment(self):
        self.agreement()
        entries = deepcopy(self.r["entries"])
        genres.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.r["entries"], entries)
        self.assertEqual(self.r["document"]["document_type"], "legal_record")
        self.assertEqual(self.r["qualifications"][-1]["targets"], [dict(record_id="d1", field="/document_type")])

    def test_loan_requires_assessed_oath_and_witnesses(self):
        self.agreement()
        self.r["relations"][0]["scope_refs"].pop()
        self.reject()
        self.agreement()
        self.r["entries"][0]["participants"].pop()
        self.reject()
        self.agreement()
        self.r["qualifications"][0]["support"] = "unresolved"
        self.reject()
