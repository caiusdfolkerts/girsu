from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import amendments, caption_only, feed_replay
from maintenance.author import RecordBuilder
from maintenance.storage import canonical, digest, encode
from maintenance.validator import local_index


class CaptionTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. szunigin [...]\n"
                    b"2. szunigin ansze 2(disz)\n3. [gub]-ba-am3\n4. [...]\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        self.plan = dict(positions=[], claims=[], notes=[], removed=[])
        for n, mode, words in [(2, "gap", "szunigin [...]"), (3, "subject", "szunigin ansze 2(disz)"),
                               (4, "caption", "[gub]-ba-am3"), (5, "hold", "[...]")]:
            refs = [b.anchor(n, 0, len(words.split()))]
            item = b.item("donkey" if n == 3 else "unclassified", refs)
            m = dict(id=f"measure{n}", subject_ref=item["id"], function="amount", adopted=None,
                     evidence=refs, expression=dict(id=f"expr{n}", rule="unresolved",
                         terms=[dict(id=f"term{n}", number=None, unit=None, op="add", evidence=refs)]))
            entry = b.add("entries", dict(kind="subtotal", evidence=refs, items=[item], measurements=[m]))
            b.add("relations", dict(type="unclassified", subject_id=entry, evidence=refs,
                                    native_label=words, value=dict(code="unclassified", native_term=words)))
            old = dict(record_id=m["id"], field="/adopted")
            claim = b.qualify([old], "unresolved", ["meaning"], "No recoverable amount.", refs,
                              null_reason="unreadable")
            self.plan["positions"].append(dict(entry=entry, subject=item["id"], measure=m["id"],
                                               line=n, words=words, anchors=refs, mode=mode,
                                               unreadable=False))
            if mode != "hold":
                self.plan["removed"].extend([m["id"], f"term{n}", f"expr{n}"])
                if mode != "subject":
                    self.plan["removed"].append(item["id"])
                changes = dict(id=claim, remove=[old])
                if mode == "gap":
                    changes["add"] = [dict(record_id=entry, field=path)
                                      for path in ("/items", "/measurements")]
                elif mode == "subject":
                    changes.update(add=[dict(record_id=item["id"], field="/type_id")],
                                   values=dict(support="well_supported"), omit=["null_reason"])
                else:
                    changes = dict(id=claim, retire=True)
                    reason = local_index(self.record)[claim]["reasoning_ref"]
                    self.plan["removed"].extend([claim, reason])
                    self.plan["notes"].append(dict(id=reason, retire=True))
                self.plan["claims"].append(changes)
        self.plan["removed"].sort()
        self.plan["basis"] = caption_only.basis(self.record, local_index(self.record), self.plan)
        expected = deepcopy(self.record)
        gap, subject, caption, held = expected["entries"]
        gap.update(items=None, measurements=None)
        del subject["measurements"], caption["items"], caption["measurements"]
        q = expected["qualifications"]
        q[0]["targets"] = self.plan["claims"][0]["add"]
        q[1].update(targets=self.plan["claims"][1]["add"], support="well_supported")
        q[1].pop("null_reason")
        q.pop(2)
        expected["reasoning"].pop(2)
        self.plan["result"] = digest(encode(["P999998", caption_only.final_claims(
            local_index(expected), self.plan)]))
        self.seal()

    def seal(self):
        self.plan.pop("seal", None)
        self.plan["seal"] = digest(encode(self.plan))

    def apply(self):
        return caption_only.repair(self.record, self.plan, self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_caption_gap_class_and_held_position_remain_distinct(self):
        prior = deepcopy(self.record)
        self.apply()
        gap, subject, caption, held = self.record["entries"]
        self.assertIsNone(gap["items"])
        self.assertIsNone(gap["measurements"])
        self.assertEqual(self.record["qualifications"][0]["null_reason"], "unreadable")
        self.assertEqual(self.record["qualifications"][0]["targets"], [
            dict(record_id=gap["id"], field=path) for path in ("/items", "/measurements")])
        self.assertEqual(subject["items"], prior["entries"][1]["items"])
        self.assertNotIn("measurements", subject)
        self.assertNotIn("items", caption)
        self.assertNotIn("measurements", caption)
        self.assertEqual(held, prior["entries"][3])
        self.assertEqual(self.record["qualifications"][-1], prior["qualifications"][-1])
        self.assertEqual(self.record["relations"], prior["relations"])
        self.assertEqual(self.record["document"]["evidence"], prior["document"]["evidence"])
        self.assertEqual(self.record["qualifications"][1]["targets"], [
            dict(record_id=subject["items"][0]["id"], field="/type_id")])

    def test_surviving_number_or_unit_blocks_retirement(self):
        term = local_index(self.record)["term3"]
        for field, value in [("number", "2"), ("unit", "count")]:
            with self.subTest(field=field):
                term[field] = value
                self.plan["basis"] = caption_only.basis(self.record, local_index(self.record), self.plan)
                self.seal()
                self.rejected()
                term[field] = None

    def test_competing_claim_and_external_premise_block_retirement(self):
        claim = self.record["qualifications"][0]
        claim["alternatives"] = {"exhaustive": False, "options": []}
        self.plan["basis"] = caption_only.basis(self.record, local_index(self.record), self.plan)
        self.seal()
        self.rejected()
        del claim["alternatives"]
        self.plan["basis"] = caption_only.basis(self.record, local_index(self.record), self.plan)
        self.seal()
        self.record["reasoning"][-1]["premise_refs"] = [self.plan["claims"][2]["id"]]
        self.rejected()

    def test_wrong_line_or_retired_set_is_atomic(self):
        pos = self.plan["positions"][2]
        pos["line"] = 3
        self.seal()
        self.rejected()
        pos["line"] = 4
        self.plan["removed"].append(self.record["entries"][3]["id"])
        self.plan["basis"] = caption_only.basis(self.record, local_index(self.record), self.plan)
        self.seal()
        self.rejected()


class FeedTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. 2(disz) gu4 1(disz) sila3-ta\n"
                    b"2. nig2-ar3 sze-bi\n3. 1(ban2) duh ge6\n4. sza3-gal gu4 ur-ba-gara2\n"
                    b"5. szunigin 2(disz) gu4\n6. szunigin 1(ban2) sze gur\n")
        b = RecordBuilder("P999998", self.raw)
        self.record = b.record
        heading = b.anchor(5, 0, 2)
        close = b.anchor(7, 0, 1)
        ground = b.anchor(3, 0, 2)
        purpose = b.add("purposes", dict(category="other", native_term="sza3-gal gu4",
                                         entity_refs=[], evidence=[heading]))
        for n, key, kind, word, end, size in [
                (2, "ox", "detail", 1, 2, 4), (3, "mill", "detail", 0, 1, 2),
                (4, "bran", "detail", 1, 3, 3), (6, "tally", "subtotal", 2, 3, 3),
                (7, "closing", "total", 2, 3, 4)]:
            item = b.item("ox" if key in ("ox", "tally") else "unclassified", [b.anchor(n, word, end)])
            refs = [b.anchor(n, 0, size)]
            amount = None if key == "mill" else dict(dimension="count" if key in ("ox", "tally")
                                                     else "capacity", components={"count": "2"}
                                                     if key in ("ox", "tally") else {"ban2": "1"})
            m = dict(id=f"measure{n}", subject_ref=item["id"], function="amount", adopted=amount, evidence=refs)
            entry = dict(id=key, kind=kind, items=[item], measurements=[m], evidence=refs)
            if key == "bran":
                entry["purposes"] = [b.link(purpose, "purpose", [heading])]
            b.add("entries", entry)
        b.qualify([dict(record_id="measure3", field="/adopted")], "unresolved",
                  ["meaning"], "Only a technical caption survives.", [ground])
        b.add("relations", dict(id="repeated", type="repeated_representation",
                                 members=["measure2", "measure6"], evidence=[b.anchor(6, 0, 3)]))
        self.step = dict(base=digest(encode(self.record)), evidence=[], close="closing", dark="bran",
                         ox=["ox"], technical=["mill"], tally="tally", heading=heading,
                         closing=close, ground=ground, purpose=purpose, purpose_change=True,
                         duplicate=False, hosts=["ox", "mill", "bran", "tally"],
                         amounts=["measure4", "measure7"], context_items=[], paired=[],
                         count_repeats=[["repeated", ["measure2", "measure6"]]],
                         ox_text="The named cattle-feed panel includes the local material caption.",
                         close_text="Keep the closing grain and other quantities separate.")
        self.bind()

    def bind(self):
        self.step.pop("binding", None)
        self.step["binding"] = digest(encode(self.step))

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            feed_replay.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record, before)

    def test_cattle_feed_and_closing_scope_preserve_held_amount(self):
        before = deepcopy(self.record)
        feed_replay.repair(self.record, [self.step], self.raw)
        i = local_index(self.record)
        self.assertEqual(i[self.step["purpose"]]["category"], "animal_feed")
        self.assertEqual(i["rel_ox_panel"]["scope_refs"], ["ox", "mill", "tally"])
        self.assertEqual(i["rel_feed_close"]["scope_refs"], self.step["hosts"])
        self.assertEqual(self.record["entries"], before["entries"])
        self.assertEqual(self.record["qualifications"][0], before["qualifications"][0])
        self.assertIsNone(i["measure3"]["adopted"])
        self.assertEqual(i["q_heads_repeated"]["targets"], [
            dict(record_id=k, field="/adopted") for k in ("measure2", "measure6")])
        self.assertEqual(i["q_feed_close"]["targets"][1:], [
            dict(record_id=k, field="/adopted") for k in ("measure4", "measure7")])
        self.rejected()

    def test_displaced_heading_incomplete_scope_and_new_operand_rejected(self):
        prior = deepcopy(self.step)
        for change in (dict(heading=prior["ground"]), dict(hosts=["ox", "tally"]),
                       dict(amounts=["measure3"]), dict(count_repeats=[["repeated", ["measure2", "measure4"]]])):
            with self.subTest(change=change):
                self.step = {**prior, **change}
                self.bind()
                self.rejected()

    def test_successor_binds_exact_predecessor_after_document_replacement(self):
        raw = encode(self.record)
        key = ("P999998", digest(raw))
        with patch.object(amendments, "plans",
                          return_value={key: {"feed_replay": (feed_replay.repair, [self.step])}}):
            new, edits = amendments.successor(raw, self.raw)
        doc = canonical(new)["document"]
        self.assertEqual(doc["revision"], 2)
        self.assertEqual(doc["supersedes"], dict(source_id=key[0], revision=1,
                                                bytes=len(raw), sha256=key[1]))
        self.assertIn("feed_replay", edits)
        self.assertEqual(doc["important_uncertainty"], [self.record["qualifications"][0]["id"]])
