from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import roster_spellings as rs
from maintenance.author import RecordBuilder
from maintenance.storage import digest
from maintenance.validator import local_index


class RosterSpellingTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 2(disz) sila3 ninda ur-{d}da#-[mu]\n2. 2(disz) sila3 ur3-re-ba-[du7]\n"
                    b"3. 1(disz) sila3 lu2-sa6-ga\n4. ga2-nun-da tusz-a-me\n")
        editor = RecordBuilder("P999998", self.raw)
        for i, value in enumerate(("ur-{d}da-mu", "ur3-re-ba-du7")):
            anchor = editor.anchor(5 + i, 3 - i, 4 - i)
            key = editor.mention("person", [anchor], "part", None)
            link = editor.link(key, "associated_person", [anchor])
            editor.add("entries", dict(participants=[link]), "entry")
            slot = dict(record_id=key, field="/search_form")
            editor.qualify([slot], "ambiguous", ["meaning"], "Supplied ending.", [anchor])
            editor.record["qualifications"][-1].update(
                null_reason="unresolved", alternatives=dict(exhaustive=False, options=[
                    dict(id=f"opt{i}", assignments=[dict(target=slot, value=value)])]))
        self.record = editor.record
        self.peer = (self.raw.replace(b"999998", b"999997").replace(b"da#-[mu]", b"da-mu")
                     .replace(b"[du7]", b"du7"))
        lines = [5, 6, 7, 8]
        self.plan = dict(source="P999997", panels=[[lines, lines, ["lu2-sa6-ga", "ga2-nun-da tusz-a-me"]]],
                         readings=[dict(mention="m1", claim="q1", panel=0, parallel_line=5,
                                        text="The opening name is intact in the comparison.")])
        self.bind(self.peer)

    def bind(self, peer):
        self.plan["version"] = dict(encoding="utf-8", bytes=len(peer), sha256=digest(peer))
        self.witness = {("P999997", digest(peer)): peer}
        self.plan["pin"] = rs.binding(self.record, local_index(self.record), self.plan)

    def apply(self):
        with patch.object(rs, "_sources", return_value=self.witness):
            return rs.repair(self.record, self.plan, self.raw)

    def reject(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_scoped_support_preserves_party_and_companion_hold(self):
        before = deepcopy(self.record)
        change, = self.apply()
        ix = local_index(self.record)
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(ix["m1"]["search_form"], "ur-{d}da-mu")
        self.assertEqual(ix["q1"]["support"], "well_supported")
        self.assertNotIn("alternatives", ix["q1"])
        self.assertNotIn("null_reason", ix["q1"])
        self.assertEqual([x["condition"] for x in ix["q1"]["reading_marks"]], ["damaged", "restored"])
        self.assertEqual(ix["reason1"]["supporting_evidence_refs"], [change["comparison"]])
        self.assertEqual(self.record["supporting_sources"][0]["source_id"], "P999997")
        for key in ("m2", "q2", "reason2"):
            self.assertEqual(ix[key], local_index(before)[key])
        self.reject()

    def test_active_spelling_keeps_marks(self):
        ix = local_index(self.record)
        q = ix["q1"]
        q.pop("alternatives")
        q.pop("null_reason")
        ix["m1"]["search_form"] = "ur-{d}da-mu"
        marks = [dict(condition=c, evidence_ref=ix["m1"]["evidence"][0]) for c in ("damaged", "restored")]
        q["reading_marks"] = deepcopy(marks)
        self.bind(self.peer)
        before = deepcopy(self.record)
        self.apply()
        self.assertEqual(self.record["mentions"], before["mentions"])
        self.assertEqual(q["reading_marks"], marks)
        self.assertEqual(q["support"], "well_supported")

    def test_wrong_neighbor_or_inexact_name_rejected(self):
        for word, altered in ((b"lu2-sa6-ga", b"lu2-sa6-ga-ta"), (b"ga2-nun-da", b"ga2-nun"),
                              (b"da-mu", b"da-[mu]"), (b"da-mu", b"da-mu-ta")):
            self.bind(self.peer.replace(word, altered))
            self.reject()

    def test_distinct_or_multiple_options_rejected(self):
        options = local_index(self.record)["q1"]["alternatives"]["options"]
        options[0]["assignments"][0]["value"] = "ur-{d}da"
        self.bind(self.peer)
        self.reject()
        options.append(dict(id="other", assignments=deepcopy(options[0]["assignments"])))
        options[0]["assignments"][0]["value"] = "ur-{d}da-mu"
        self.bind(self.peer)
        self.reject()

    def test_bad_second_reading_cannot_apply_first(self):
        self.plan["readings"].append(dict(mention="m2", claim="q2", panel=0, parallel_line=5,
                                          text="The second name repeats."))
        self.bind(self.peer)
        self.reject()

    def test_drift_and_missing_witness_rejected(self):
        pristine = deepcopy(self.record)
        for key, update in (("link1", dict(role="recipient")), ("m1", dict(search_form="ur")),
                            ("reason1", dict(text="Another premise."))):
            self.record = deepcopy(pristine)
            local_index(self.record)[key].update(update)
            self.reject()
        self.record = pristine
        self.witness.clear()
        self.reject()
