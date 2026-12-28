from copy import deepcopy
from unittest import TestCase

from maintenance import flock_captions
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FlockCaptionTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. szunigin 5(disz) gub-ba\n"
                    b"2. szunigin zi-ga\n3. a-tu na-gada\n4. sza3 gir2-su{ki}\n")
        b = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = b.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=7)])]
        first, second, name, place = [b.anchor(i, 0, 3 if i == 3 else 2) for i in range(3, 7)]
        person = b.mention("person", [b.anchor(5, 0, 1)], "tablet", "a-tu")
        r["entries"] = [
            dict(id="standing", part_id="tablet", kind="total", evidence=[first]),
            dict(id="issue", part_id="tablet", kind="total", evidence=[second]),
            dict(id="heading", part_id="tablet", kind="group", evidence=[name, place],
                 participants=[b.link(person, "associated_person", [name])])]
        self.step = dict(closing="heading", rows=[["standing", first], ["issue", second]],
                         caption=[name, place], existing=None, label="a-tu na-gada\nsza3 gir2-su{ki}",
                         text="The closing herder follows both recaps.")

    def pin(self):
        self.step["pin"] = flock_captions.binding(self.record, local_index(self.record), self.step)
        return [self.step]

    def test_scope_keeps_existing_entries(self):
        old = deepcopy(self.record)
        event, = flock_captions.repair(self.record, self.pin(), self.raw)
        self.assertEqual(self.record["entries"], old["entries"])
        rel, = self.record["relations"]
        self.assertEqual(rel["scope_refs"], ["standing", "issue"])
        self.assertEqual(rel["native_label"], self.step["label"])
        self.assertEqual(rel["subject_id"], "heading")
        claim, = self.record["qualifications"]
        self.assertEqual(claim["targets"], [dict(record_id=event["id"], field="/scope_refs")])
        self.assertEqual(claim["support"], "well_supported")
        with self.assertRaises(ValueError):
            flock_captions.repair(self.record, self.pin(), self.raw)

    def test_only_extend_the_identical_unscoped_caption(self):
        label = self.step["label"]
        self.step["existing"] = "old"
        prior = dict(id="old", subject_id="heading", type="unclassified",
                     native_label=label, evidence=self.step["caption"],
                     value=dict(code="unclassified", native_term=label))
        self.record["relations"] = [deepcopy(prior)]
        flock_captions.repair(self.record, self.pin(), self.raw)
        self.assertEqual(self.record["relations"], [dict(prior, scope_refs=["standing", "issue"])])

    def test_no_reordering_or_replacement(self):
        plan = self.pin()
        for change in (dict(text="different scope"), dict(caption=self.step["caption"][:1]),
                       dict(rows=list(reversed(self.step["rows"])))):
            with self.assertRaises(ValueError):
                flock_captions.repair(self.record, [dict(self.step, **change)], self.raw)
        for raw in (self.raw + b"\n", self.raw.replace(b"a-tu", b"a-ba")):
            with self.assertRaises(ValueError):
                flock_captions.repair(self.record, plan, raw)
        self.record["entries"][-1]["participants"][0]["role"] = "source"
        with self.assertRaises(ValueError):
            flock_captions.repair(self.record, plan, self.raw)
        self.assertFalse(self.record["relations"])

    def test_no_competing_scope_or_changed_sequence_even_with_new_digest(self):
        self.step["rows"].reverse()
        with self.assertRaises(ValueError):
            flock_captions.repair(self.record, self.pin(), self.raw)
        self.step["rows"].reverse()
        self.record["relations"].append(dict(id="other", subject_id="heading",
            type="unclassified", native_label="a-tu na-gada", scope_refs=["issue"],
            value=dict(code="unclassified", native_term="a-tu na-gada"),
            evidence=self.step["caption"][:1]))
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            flock_captions.repair(self.record, self.pin(), self.raw)
        self.assertEqual(self.record, old)
