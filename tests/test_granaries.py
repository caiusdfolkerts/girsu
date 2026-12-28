"""Synthetic tests for the storehouse replay, independent of the corpus files."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index

from maintenance import granaries


class GranaryTests(TestCase):
    def setUp(self):
        self.sid = "P999999"
        self.prepare()

    def prepare(self, caption="i3-dub a-ba-al#-la-ta", kind="institution"):
        self.raw = (f"&{self.sid} = Test\n1. 1(asz) sze gur\n2. {caption}\n"
                    "3. szu ba-ti\n4. giri3# ugula# ur-{d}nansze\n").encode()
        b = RecordBuilder(self.sid, self.raw)
        self.r = b.record
        self.posting = b.anchor(2, 0, 3)
        self.store = b.anchor(3, 0, len(caption.split()))
        receipt = b.anchor(4, 0, 2)
        self.giri = b.anchor(5, 0, 3)
        self.mention = b.mention(kind, [self.store], "tablet", granaries.plain(caption))
        self.entry = dict(id="posting", part_id="tablet", kind="detail",
                          evidence=[self.posting],
                          action=dict(id="action", type="receipt",
                                      state="source_asserts_completed", evidence=[receipt]),
                          measurements=[dict(id="amount", function="amount",
                                             evidence=[self.posting])])
        self.link = dict(id="facility", ref=self.mention, evidence=[self.store],
                         role="unclassified", native_label=caption)
        if kind == "place":
            self.link.pop("native_label")
            self.link["role"] = "storage_location"
            self.entry["places"] = [self.link]
        else:
            self.entry["participants"] = [self.link]
        self.r["entries"].append(self.entry)
        self.step = dict(mode="source", key=self.mention, entry="posting",
                         link="facility", part="tablet", literal=caption,
                         search=granaries.plain(caption), reason="The outer -ta gives provenance.",
                         words=[[3, caption.split()]], evidence=[[self.store, caption]])
        self.plan = [self.step]
        self.builder = b

    def replay(self):
        decisions = {self.sid: (digest(encode(self.r)), deepcopy(self.plan))}
        with patch.object(granaries, "decisions", return_value=decisions):
            return granaries.repair(self.r, self.plan, self.raw)

    def rejected(self, message):
        prior = deepcopy(self.r)
        with self.assertRaisesRegex(ValueError, message):
            self.replay()
        self.assertEqual(self.r, prior)

    def test_source_and_search_keep_the_original_occurrence(self):
        self.plan.append(dict(self.step, mode="search"))
        edits = self.replay()
        ix = local_index(self.r)
        self.assertEqual(ix["facility"], dict(id="facility", ref=self.mention,
                                              role="source", evidence=[self.store]))
        self.assertEqual(ix[self.mention]["search_form"], "i3-dub a-ba-al-la")
        self.assertEqual(ix[self.mention]["literal"], self.step["literal"])
        self.assertEqual([x["mode"] for x in edits], ["source", "search"])
        self.assertEqual(len(self.r["qualifications"]), 2)

    def test_storage_and_origin_coexist(self):
        self.prepare(kind="place")
        self.step.update(mode="origin", old="storage_location")
        self.replay()
        places = self.r["entries"][0]["places"]
        self.assertEqual([p["role"] for p in places], ["storage_location", "origin"])
        self.assertEqual([p["ref"] for p in places], [self.mention, self.mention])

    def test_chain_keeps_the_held_name_and_original_caption(self):
        self.entry.pop("participants")
        self.step.update(mode="add", chain=["designation", "scope"], search=None)
        self.r["mentions"][0]["search_form"] = None
        self.r["entries"].append(dict(id="caption", kind="group", part_id="tablet",
                                      evidence=[self.store]))
        label = dict(type="unclassified", evidence=[self.store],
                     native_label=self.step["literal"])
        self.r["relations"] = [dict(label, id="designation", subject_id=self.mention,
                                    object_id="caption"),
                               dict(label, id="scope", subject_id="caption",
                                    scope_refs=["posting"])]
        self.builder.qualify([dict(record_id=self.mention, field="/search_form")],
                             "ambiguous", ["meaning"], "Name uncertain.", [self.store],
                             null_reason="unresolved")
        self.r["relations"][1]["scope_refs"] = ["caption"]
        self.rejected("detached caption")
        self.r["relations"][1]["scope_refs"] = ["posting"]
        old = deepcopy(self.r["relations"])
        self.replay()
        self.assertEqual(self.r["relations"], old)
        self.assertIsNone(self.r["mentions"][0]["search_form"])
        self.assertEqual(self.r["entries"][0]["participants"][0]["role"], "source")

    def test_new_store_is_bound_to_the_preexisting_statement(self):
        edge = dict(id="caption", subject_id="posting", type="unclassified",
                    native_label=self.step["literal"], evidence=[self.store])
        self.r["relations"].append(edge)
        self.step.update(mode="new", key="caption")
        self.rejected("changed unindexed caption")
        self.r["mentions"].clear()
        self.entry.pop("participants")
        edit, = self.replay()
        ix = local_index(self.r)
        self.assertEqual(ix[edit["added"]]["ref"], edit["mention"])
        self.assertEqual(ix[edit["mention"]]["evidence"], [self.store])
        self.assertEqual(self.r["relations"], [edge])

    def test_bare_caption_requires_a_bound_comparison(self):
        self.prepare("i3-dub a-sza3 iri-ul")
        self.link.pop("native_label")
        self.link["role"] = "source"
        other = b"&P999998 = Comparison\n1. i3-dub a-sza3 iri-ul-ta\n"
        version = dict(sha256=digest(other), bytes=len(other), encoding="utf-8")
        spans = [dict(line=2, token_start=0, token_end=3)]
        self.step.update(mode="bare", peers=[["P999998", version, spans, "wrong"]])
        with patch.object(granaries, "witnesses", return_value={("P999998", digest(other)): other}):
            self.rejected("comparison not bound")
            self.step["peers"][0][3] = "i3-dub a-sza3 iri-ul-ta"
            old = deepcopy(self.entry)
            self.replay()
        self.assertEqual(self.r["entries"][0], old)
        self.assertEqual(self.r["supporting_sources"][0]["source_version"], version)
        self.assertEqual(len(self.r["reasoning"][0]["supporting_evidence_refs"]), 1)

    def test_duplicate_requires_same_evidence_and_surviving_title(self):
        person = self.builder.mention("person", [self.builder.anchor(5, 2, 3)],
                                      "tablet", "ur-{d}nansze")
        keeper = dict(id="keeper", ref=person, role="intermediary", evidence=[self.giri])
        label = "giri3# ugula# ur-{d}nansze"
        copy = dict(keeper, id="copy", role="unclassified", native_label=label)
        self.entry["participants"].extend([keeper, copy])
        self.plan = [dict(mode="duplicate", key="copy", keep="keeper", entry="posting",
                          words=[[5, label.split()]], evidence=[[self.giri, label]],
                          reason="The surviving intermediary preserves the clause.")]
        self.rejected("nonredundant participant")
        self.r["relations"].append(dict(id="title", type="title", subject_id=person,
                                        evidence=[self.builder.anchor(5, 1, 2)],
                                        value=dict(code="overseer", native_term="ugula")))
        keeper["evidence"] = [self.builder.anchor(5, 2, 3)]
        self.rejected("nonredundant participant")
        keeper["evidence"] = [self.giri]
        self.replay()
        self.assertEqual(self.r["entries"][0]["participants"], [self.link, keeper])

    def test_unsettled_or_different_sources_fail_atomically(self):
        for caption in ("i3-dub a-ba-al-la", "i3-dub a-ba-al-la-ta?",
                        "i3-dub tul2-ta-ta"):
            with self.subTest(caption=caption):
                self.prepare(caption)
                self.rejected("absent or queried ablative")
        self.prepare()
        self.plan.append(dict(self.step, mode="search", words=[[2, ["1(asz)", "sze", "gur"]]]))
        self.rejected("changed scope")
        self.plan.pop()
        self.builder.qualify([dict(record_id="facility", field="/role")],
                             "ambiguous", ["meaning"], "Direction unresolved.", [self.store])
        self.rejected("competing endpoint")

    def test_pin_guards_the_witness_plan_and_predecessor(self):
        prior = deepcopy(self.r)
        pin = (digest(encode(self.r)), deepcopy(self.plan))
        with patch.object(granaries, "decisions", return_value={self.sid: pin}):
            for plan, raw in [(self.plan, self.raw + b" "), ([], self.raw)]:
                with self.assertRaises(ValueError):
                    granaries.repair(self.r, plan, raw)
                self.assertEqual(self.r, prior)
            granaries.repair(self.r, self.plan, self.raw)
            result = deepcopy(self.r)
            with self.assertRaises(ValueError):
                granaries.repair(self.r, self.plan, self.raw)
            self.assertEqual(self.r, result)
