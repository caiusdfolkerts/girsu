from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import panel_applications as replay
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode
from maintenance.validator import local_index


class CaptionExtensionTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. a\n2. b\n3. c\n4. giri3 d\n"
        b = RecordBuilder("P999998", self.raw)
        ev = b.anchor(5, 0, 2)
        ref = b.mention("person", [b.anchor(5, 1, 2)], "body", "d")
        for i in range(1, 4):
            link = dict(id=f"link{i}", ref=ref, role="intermediary", evidence=[ev])
            b.record["entries"].append(dict(id=f"e{i}", participants=[link]))
        targets = [dict(record_id=k, field="/role") for k in ("link1", "link2")]
        key = b.qualify(targets, "ambiguous", ["meaning"], "Earlier extension uncertain.", [ev])
        self.r = b.record
        self.ix = ix = local_index(self.r)
        self.q = ix[key]
        self.step = dict(claim=key, near=["link3"], extensions=["link1", "link2"],
                         role="intermediary", ref=ref, anchors=[ev], reason="The earlier pair may share the caption.",
                         lines=[[5, ["giri3", "d"]]], prior=digest(encode([self.q, ix[self.q["reasoning_ref"]]])))
        self.pin = (digest(encode(self.r)), [deepcopy(self.step)])

    def apply(self, renew=False):
        pin = (digest(encode(self.r)), [self.step]) if renew else self.pin
        with patch.object(replay, "decisions", return_value={"P999998": pin}):
            replay.repair(self.r, [self.step], self.raw)

    def test_one_extension_leaves_near_link_alone(self):
        before = deepcopy(self.ix["link3"])
        self.apply()
        self.assertEqual(self.ix["link3"], before)
        self.assertIsNone(self.ix["link1"]["ref"])
        self.assertIsNone(self.ix["link2"]["ref"])
        option, = self.q["alternatives"]["options"]
        self.assertEqual(option["assignments"], [
            dict(target=dict(record_id=k, field="/ref"), value=before["ref"]) for k in ("link1", "link2")])

    def test_changed_caption_or_plan(self):
        self.step["extensions"].pop()
        self.assertRaisesRegex(ValueError, "changed predecessor", self.apply)
        self.step["extensions"].append("link2")
        self.ix["link3"]["ref"] = "other"
        before = encode(self.r)
        self.assertRaisesRegex(ValueError, "common caption", self.apply, True)
        self.assertEqual(before, encode(self.r))


class FarmerPanelTests(TestCase):
    def setUp(self):
        self.b = RecordBuilder("P110305", b"&P110305 = Example\n1. a\n")
        self.r = self.b.record
        self.text = dict(ev50="1(disz)# [x]", ev53="2(disz) gu4-gesz#", ev54="su-ga nu-banda3-gu4",
                         ev55="lugal-da?-e engar#", ev56="ugula ur-mes nu-banda3-gu4")
        self.r["entries"] = [dict(id=f"entry{i}") for i in range(1, 5)]
        self.entry = dict(id="entry5", kind="detail", part_id="part1", evidence=list(self.text),
                          items=[dict(id="item7", type_id=None), dict(id="item8", type_id="ox")],
                          measurements=[dict(id=f"measure{i}", function="amount", subject_ref=f"item{i}",
                                             adopted=dict(components=dict(count=str(i - 6)))) for i in (7, 8)],
                          participants=[dict(id="link13", ref="m8", role="associated_person"),
                                        dict(id="link14", ref="m3", role="supervisor")],
                          dates=[dict(id="link15", ref="date1", role="document_date")])
        self.r["entries"].append(self.entry)
        self.r["relations"] = [dict(id="rel15", subject_id="entry5", evidence=["ev54"])] + [
            dict(id=k, scope_refs=[f"entry{i}" for i in range(1, 8)]) for k in ("rel24", "rel25")]
        self.r["qualifications"] = [
            dict(id="q12", support="well_supported", reasoning_ref="reason12",
                 targets=[dict(record_id="link14", field="/ref")]),
            dict(id="q15", targets=[dict(record_id="link13", field="/ref")], support="ambiguous", impact=["meaning"])]
        self.r["reasoning"] = [dict(id="reason12")]

    def split(self):
        return replay._split(self.r, local_index(self.r), self.text,
                             dict(block="Same supervisory block.", support="Farmer on the reverse."), self.b)

    def test_exact_counts_move_once(self):
        old = deepcopy(self.entry)
        targets, values, event = self.split()
        row = self.r["entries"][4]
        self.assertEqual(row["measurements"] + self.entry["measurements"], old["measurements"])
        self.assertEqual(row["items"] + self.entry["items"], old["items"])
        self.assertEqual(self.entry["participants"], old["participants"])
        self.assertIsNone(row["participants"][0]["ref"])
        self.assertEqual(row["participants"][1]["ref"], "m3")
        self.assertEqual(row["dates"][0]["ref"], "date1")
        self.assertEqual(values, ["m8", "associated_person", [event["split"], "entry5"]])
        self.assertEqual(targets[-1], dict(record_id="rel15", field="/scope_refs"))

    def test_changed_count_rejected_before_split(self):
        self.entry["measurements"][0]["adopted"]["components"]["count"] = "2"
        before = encode(self.r)
        self.assertRaisesRegex(ValueError, "head counts", self.split)
        self.assertEqual(before, encode(self.r))
