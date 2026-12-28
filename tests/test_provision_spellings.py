from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import provision_spellings as ps
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import line_tokens, local_index, source_lines


class ProvisionSpellingTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. ninda-bi 1(ban2) 3(disz) sila3\n"
                    b"2. 2(disz) sila3 wa-mu\n3. 2(disz) sila3 ad#-[da-ri2]\n")
        editor = RecordBuilder("P999998", self.raw)
        ev = editor.anchor(7, 2, 3)
        m = editor.mention("person", [ev], "part", "ad-da-ri2")
        link = editor.link(m, "beneficiary", [ev])
        editor.add("entries", dict(participants=[link]), "entry")
        editor.qualify([dict(record_id=m, field="/search_form"),
                        dict(record_id=link["id"], field="/ref")],
                       "ambiguous", ["meaning", "evidence_dependence"],
                       "The last signs are supplied.", [ev])
        self.record = editor.record
        self.peer = self.raw.replace(b"999998", b"999997").replace(b"ad#-[da-ri2]", b"ad-da-ri2")
        self.step = dict(claim="q1", mention=m, key="ad-da-ri2", decision="affirm",
                         local=self.panel(self.raw), peers=[], reason="The name follows Wa-mu.",
                         attachment="A designation follows this allowance.")
        self.plan = dict(readings=[self.step])
        self.bind(self.peer)

    @staticmethod
    def panel(raw):
        words = [line_tokens(line) for line in source_lines(raw)[4:7]]
        return [[5, 6, 7], 7, 2, digest(encode(words))]

    def bind(self, *peers):
        self.witnesses = {}
        self.step["peers"] = []
        for raw in peers:
            sid = raw.split()[0].decode()[1:]
            self.witnesses[sid, digest(raw)] = raw
            version = dict(encoding="utf-8", bytes=len(raw), sha256=digest(raw))
            self.step["peers"].append([sid, version, self.panel(raw)])
        self.pin()

    def pin(self):
        self.plan["pin"] = ps.binding(self.record, local_index(self.record), self.plan)

    def apply(self):
        with patch.object(ps, "_sources", return_value=self.witnesses):
            return ps.repair(self.record, self.plan, self.raw)

    def reject(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_registration_reassesses_only_the_key(self):
        old = deepcopy(self.record)
        change, = self.apply()
        ix = local_index(self.record)
        self.assertEqual(ix["q1"]["support"], "well_supported")
        self.assertEqual(ix["reason1"]["supporting_evidence_refs"], change["witnesses"])
        self.assertEqual(ix["q1"]["targets"], [dict(record_id="m1", field="/search_form")])
        self.assertEqual([x["condition"] for x in ix["q1"]["reading_marks"]],
                         ["damaged", "restored"])
        self.assertEqual(ix[change["attachments"][0]]["targets"],
                         [dict(record_id="link1", field="/ref")])
        for key in ("entries", "mentions", "relations"):
            self.assertEqual(self.record[key], old[key])
        self.reject()

    def test_contrasting_order_preserves_candidate(self):
        self.step["decision"] = "hold"
        self.pin()
        self.reject()
        other = self.peer.replace(b"999997", b"145477").replace(b"ad-da-ri2", b"da-ri2-a")
        self.bind(other)
        self.reject()
        self.bind(self.peer, other)
        self.apply()
        ix = local_index(self.record)
        self.assertIsNone(ix["m1"]["search_form"])
        self.assertEqual(ix["link1"]["ref"], "m1")
        self.assertEqual(ix["q1"]["alternatives"]["options"][0]["assignments"],
                         [dict(target=dict(record_id="m1", field="/search_form"), value="ad-da-ri2")])
        self.assertEqual(len(ix["reason1"]["supporting_evidence_refs"]), 2)

    def test_drift_missing_duplicate_marked_and_wrong_context(self):
        self.witnesses.clear()
        self.reject()
        for bad in (b"da-ri2-a", b"ad#-da-ri2", b"ad-da-[ri2]"):
            self.bind(self.peer.replace(b"ad-da-ri2", bad))
            self.reject()
        self.bind(self.peer, self.peer)
        self.reject()
        self.bind(self.peer)
        self.step["peers"][0][2][0].reverse()
        self.pin()
        self.reject()
        self.bind(self.peer)
        self.step["peers"][0][2][1] = 6
        self.pin()
        self.reject()
        self.bind(self.peer)
        self.step["peers"][0][2][3] = "stale"
        self.pin()
        self.reject()
        self.bind(self.peer)
        local_index(self.record)["link1"]["role"] = "recipient"
        self.reject()
        self.pin()
        self.reject()

    def test_only_single_exact_held_spelling_can_be_adopted(self):
        ix = local_index(self.record)
        ix["m1"]["search_form"] = None
        q = ix["q1"]
        q["targets"] = q["targets"][:1]
        q.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[]))
        self.step["decision"] = "adopt"
        del self.step["attachment"]
        options = q["alternatives"]["options"]
        options.append(dict(id="opt", assignments=[dict(target=q["targets"][0], value="ad-da")]))
        self.pin()
        self.reject()
        options[0]["assignments"][0]["value"] = "ad-da-ri2"
        options.append(dict(options[0], id="opt2"))
        self.pin()
        self.reject()
        options.pop()
        self.pin()
        self.apply()
        new = local_index(self.record)
        self.assertEqual(new["m1"]["search_form"], "ad-da-ri2")
        self.assertNotIn("alternatives", new["q1"])
        self.assertNotIn("null_reason", new["q1"])
