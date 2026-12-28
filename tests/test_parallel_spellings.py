from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import parallel_spellings as ps
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import line_tokens, local_index, source_lines


def panel(raw):
    rows = [line_tokens(line) for line in source_lines(raw)[4:9]]
    return [list(range(5, 10)), digest(encode(rows))]


class ParallelSpellingTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 2(disz) {uruda}ha-zi\n2. ba-la2\n3. ki na-[ba-sa6-ta]\n"
                    b"4. ur-szu-ga-lam-ma\n5. szu ba-[ti]\n")
        editor = RecordBuilder("P999998", self.raw)
        anchor = editor.anchor(7, 1, 2)
        key = editor.mention("person", [anchor], "part", "na-ba-sa6")
        link = editor.link(key, "source", [anchor])
        editor.add("entries", dict(evidence=[editor.anchor(5, 0, 2)], participants=[link]), "entry")
        editor.qualify([dict(record_id=key, field="/search_form"),
                        dict(record_id=link["id"], field="/ref"),
                        dict(record_id=link["id"], field="/role")],
                       "ambiguous", ["meaning"], "Supplied signs.", [anchor])
        self.record = editor.record
        self.peer = (self.raw.replace(b"999998", b"999997").replace(b"2(disz)", b"3(disz)")
                     .replace(b"[", b"").replace(b"]", b""))
        self.plan = dict(context=panel(self.raw),
                         order=["ba-la2", "ki na-ba-sa6-ta", "ur-szu-ga-lam-ma", "szu ba-ti"],
                         readings=[dict(claim="q1", mention="m1", key="na-ba-sa6", ending="-ta",
                                        reason="The name pair recurs after ba-la2.",
                                        local="The posting points to the designation after ki.",
                                        dependent="The same ki clause supports the restored source ending.")])
        self.bind(self.peer)

    def pin(self):
        self.plan["pin"] = ps.binding(self.record, local_index(self.record), self.plan)

    def bind(self, peer):
        version = dict(encoding="utf-8", bytes=len(peer), sha256=digest(peer))
        self.witness = {("P999997", digest(peer)): peer}
        self.plan["peers"] = [["P999997", version, panel(peer)]]
        self.pin()

    def apply(self):
        with patch.object(ps, "_sources", return_value=self.witness):
            return ps.repair(self.record, self.plan, self.raw)

    def rejected(self):
        prior = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, prior)

    def test_marked_source_has_its_own_comparison(self):
        prior = deepcopy(self.record)
        edit, = self.apply()
        ix = local_index(self.record)
        self.assertEqual(self.record["entries"], prior["entries"])
        self.assertEqual(self.record["mentions"], prior["mentions"])
        self.assertEqual(ix["q1"]["support"], "well_supported")
        self.assertEqual(ix["q1"]["targets"], [dict(record_id="m1", field="/search_form")])
        self.assertEqual(ix["q1"]["reading_marks"][0]["condition"], "restored")
        self.assertEqual(ix["reason1"]["supporting_evidence_refs"], edit["witnesses"])
        link, role = (ix[k] for k in edit["attachments"])
        self.assertEqual(link["support"], "well_supported")
        self.assertEqual(role["targets"], [dict(record_id="link1", field="/role")])
        self.assertEqual(role["support"], "well_supported")
        self.assertEqual(role["reading_marks"], ix["q1"]["reading_marks"])
        self.assertNotIn("supporting_evidence_refs", ix[link["reasoning_ref"]])
        self.assertEqual(ix[role["reasoning_ref"]]["supporting_evidence_refs"], edit["witnesses"])
        self.assertEqual(self.record["document"]["important_uncertainty"], [])
        self.rejected()

    def test_rebound_comparison_requires_intact_name_and_order(self):
        for old, new in ((b"na-ba-sa6-ta", b"na-[ba-sa6]-ta"), (b"ba-la2", b"ba-zi-ir"),
                         (b"ur-szu-ga-lam-ma", b"ur-ba-gara2"), (b"na-ba-sa6-ta", b"na-ba-sa6"),
                         (b"ki na-ba-sa6-ta\n4. ur-szu-ga-lam-ma",
                          b"ki ur-szu-ga-lam-ma-ta\n4. na-ba-sa6")):
            self.bind(self.peer.replace(old, new))
            self.rejected()

    def test_missing_duplicate_and_drifted_witness(self):
        self.witness.clear()
        self.rejected()
        self.bind(self.peer)
        self.plan["peers"].append(deepcopy(self.plan["peers"][0]))
        self.pin()
        self.rejected()
        self.bind(self.peer)
        self.plan["peers"][0][-1][-1] = "changed"
        self.pin()
        self.rejected()

    def test_scope_and_competing_claims_rejected(self):
        pristine = deepcopy(self.record)
        for key, update in (("link1", dict(role="recipient")), ("m1", dict(search_form=None)),
                            ("reason1", dict(text="Another reason.")), ("q1", dict(support="unresolved"))):
            self.record = deepcopy(pristine)
            local_index(self.record)[key].update(update)
            self.rejected()
        self.record = pristine
        self.record["qualifications"].append(dict(local_index(self.record)["q1"], id="q_extra"))
        self.pin()
        self.rejected()

    def test_cannot_drop_dependent_scope_or_replace_proposal(self):
        step = self.plan["readings"][0]
        prior = step.pop("dependent")
        self.pin()
        self.rejected()
        step["dependent"] = prior
        step["key"] = "na-ba-sa6-ta"
        self.pin()
        self.rejected()
