from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import feeding_panels as fp
from maintenance.author import RecordBuilder
from maintenance.storage import digest
from maintenance.validator import local_index


class FeedingPanelTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = Example\n#atf: lang sux\n@tablet\n@obverse\n"
                    b"1. 1(disz) udu\n2. sze-bi 1(disz) lu2-ma2-gan\n"
                    b"3. 1(disz) udu\n4. sze-bi 1(disz) lu2-dingir-[ra]\n"
                    b"5. 1(disz) udu\n6. sze-bi 1(disz) an-ne2\n"
                    b"7. 1(disz) udu\n8. sze-bi 1(disz) {d}nanna-si-sa2\n"
                    b"9. mu us2-sa bad3 mar-tu ba-du3\n")
        editor = RecordBuilder("P999998", self.raw)
        editor.add("dates", dict(year_formula="mu us2-sa bad3 mar-tu ba-du3"), "date")
        for i, name in enumerate(("lu2-ma2-gan", "lu2-dingir-ra", "an-ne2", "{d}nanna-si-sa2")):
            anchor = editor.anchor(6 + 2 * i, 2, 3)
            key = editor.mention("person", [anchor], "part", name)
            link = editor.link(key, "associated_person", [anchor])
            editor.add("entries", dict(participants=[link]), "entry")
            if i == 1:
                editor.qualify([dict(record_id=key, field="/search_form"),
                                dict(record_id=link["id"], field="/ref")],
                               "ambiguous", ["meaning"], "Supplied ra.", [anchor])
        self.record = editor.record
        self.peer = self.raw.replace(b"999998", b"999997").replace(b"[ra]", b"ra")
        self.plan = dict(local=[6, 8, 10, 12, 13],
                         readings=[dict(slot=2, claim="q1", text="The second caption repeats.")])
        self.bind(self.peer)

    def bind(self, peer):
        version = dict(encoding="utf-8", bytes=len(peer), sha256=digest(peer))
        self.witness = {("P999997", digest(peer)): peer}
        self.plan["witnesses"] = [["P999997", version, list(self.plan["local"])]]
        self.plan["pin"] = fp.binding(self.record, local_index(self.record), self.plan)

    def apply(self):
        with patch.object(fp, "_sources", return_value=self.witness):
            return fp.repair(self.record, self.plan, self.raw)

    def test_scoped_support_preserves_party(self):
        old = deepcopy(self.record)
        change, = self.apply()
        ix = local_index(self.record)
        self.assertEqual(self.record["entries"], old["entries"])
        self.assertEqual(self.record["mentions"], old["mentions"])
        self.assertEqual(ix["q1"]["support"], "well_supported")
        self.assertEqual(ix["q1"]["reading_marks"][0]["condition"], "restored")
        self.assertEqual(ix["reason1"]["supporting_evidence_refs"], change["witnesses"])
        self.assertEqual(self.record["supporting_sources"][0]["source_id"], "P999997")
        with self.assertRaises(ValueError):
            self.apply()

    def test_other_caption_year_and_marked_parallel_rejected(self):
        for word, altered in ((b"lu2-ma2-gan", b"lu2-dingir-ra"),
                              (b"lu2-dingir-ra", b"lu2-dingir-[ra]"),
                              (b"bad3", b"e2"), (b"sze-bi", b"sze")):
            self.bind(self.peer.replace(word, altered))
            before = deepcopy(self.record)
            with self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(before, self.record)

    def test_drift_and_missing_witness_rejected(self):
        pristine = deepcopy(self.record)
        for key, update in (("link2", dict(role="recipient")), ("m2", dict(search_form=None)),
                            ("reason1", dict(text="Another premise."))):
            self.record = deepcopy(pristine)
            local_index(self.record)[key].update(update)
            with self.assertRaises(ValueError):
                self.apply()
        self.record = pristine
        self.witness.clear()
        with self.assertRaises(ValueError):
            self.apply()

    def hold_key(self):
        ix = local_index(self.record)
        ix["m2"]["search_form"] = None
        q = ix["q1"]
        q["targets"] = q["targets"][:1]
        q.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[
            dict(id="opt", assignments=[dict(target=q["targets"][0], value="lu2-dingir-ra")])]))
        self.plan["readings"][0]["adopt"] = "lu2-dingir-ra"
        self.bind(self.peer)

    def test_independent_comparison_supersedes_one_hold(self):
        self.hold_key()
        old = deepcopy(self.record)
        self.apply()
        ix = local_index(self.record)
        self.assertEqual(self.record["entries"], old["entries"])
        self.assertEqual(ix["m2"]["search_form"], "lu2-dingir-ra")
        self.assertNotIn("alternatives", ix["q1"])
        self.assertNotIn("null_reason", ix["q1"])
        self.assertEqual(ix["q1"]["support"], "well_supported")
        self.assertIn("evidence_dependence", ix["q1"]["impact"])

    def test_no_override_of_distinct_or_multiple_options(self):
        self.hold_key()
        option = local_index(self.record)["q1"]["alternatives"]["options"]
        option[0]["assignments"][0]["value"] = "lu2-dingir"
        self.bind(self.peer)
        with self.assertRaises(ValueError):
            self.apply()
        option[0]["assignments"][0]["value"] = "lu2-dingir-ra"
        option.append(dict(id="opt2", assignments=[dict(target=option[0]["assignments"][0]["target"],
                                                        value="lu2-dingir")]))
        self.bind(self.peer)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertIsNone(local_index(self.record)["m2"]["search_form"])
