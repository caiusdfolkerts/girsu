from copy import deepcopy
from unittest import TestCase

from maintenance import panel_minima
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class PanelMinimaTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = test\n@tablet\n1. 1(disz) udu\n$ broken\n2. 2(disz) udu\n3. ur-mes\n"
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"] = [dict(id="p", kind="tablet", line_ranges=[dict(start=2, end=7)])]
        d["evidence"] = [dict(id=k, spans=[dict(line=n, token_start=0, token_end=t)])
                         for k, n, t in (("prior", 3, 2), ("near", 5, 2), ("name", 6, 1))]
        self.record["mentions"] = [dict(id="m1", kind="person", literal="ur-mes",
                                        search_form="ur-mes", part_id="p", evidence=["name"])]
        self.record["entries"] = [
            dict(id="e1", kind="detail", part_id="p", evidence=["prior"]),
            dict(id="e2", kind="detail", part_id="p", evidence=["near"]),
            dict(id="e3", kind="group", part_id="p", evidence=["name"],
                 action=dict(id="a", type="status", state="stated", evidence=["name"]),
                 participants=[dict(id="p1", ref="m1", role="associated_person", evidence=["name"])])]
        self.rel = dict(id="r1", type="unclassified", subject_id="e3", scope_refs=["e2"],
                        native_label="ur-mes", evidence=["name"])
        self.record["relations"] = [self.rel]
        target = dict(record_id="r1", field="/scope_refs")
        options = [dict(id="o1", assignments=[dict(target=target, value=["e2"])]),
                   dict(id="o2", assignments=[dict(target=target, value=["e1", "e2"])])]
        self.record["qualifications"] = [
            dict(id="q1", support="well_supported", targets=[target], reasoning_ref="why1"),
            dict(id="q2", support="ambiguous", targets=[target], reasoning_ref="why2",
                 alternatives=dict(exhaustive=False, options=options))]
        self.record["reasoning"] = [
            dict(id="why1", text="The nearest detail stands with the name.", evidence_refs=["near", "name"]),
            dict(id="why2", text="The break leaves the wider scope open.", evidence_refs=["prior", "name"])]
        self.step = dict(relation="r1", secure="q1", disputed="q2", postings=["e2"],
                         party="p1", person="m1", role="associated_person", line=6, caption="ur-mes",
                         reason="The nearer detail is associated with the closing name.")
        self.pin()

    def pin(self):
        self.step["prior"] = digest(encode(self.record))

    def apply(self):
        return panel_minima.repair(self.record, [self.step], self.raw)

    def rejected(self):
        before = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, before)

    def test_only_the_local_minimum(self):
        before = deepcopy(self.record)
        added, = self.apply()
        self.assertEqual(added["entry"], "e2")
        self.assertNotIn("participants", self.record["entries"][0])
        self.assertEqual(self.record["entries"][1]["participants"][0]["ref"], "m1")
        self.assertEqual(self.record["relations"], before["relations"])
        self.assertEqual(self.record["qualifications"][:2], before["qualifications"])
        self.rejected()

    def test_changed_source_and_pin(self):
        self.raw += b"4. extra\n"
        self.rejected()
        self.raw = self.raw.removesuffix(b"4. extra\n")
        self.record["document"]["revision"] += 1
        self.rejected()

    def test_minimum_must_have_independent_support(self):
        self.record["qualifications"][0]["support"] = "ambiguous"
        self.pin()
        self.rejected()

    def test_option_excluding_nearer_posting(self):
        self.record["qualifications"][1]["alternatives"]["options"][1]["assignments"][0]["value"] = ["e1"]
        self.pin()
        self.rejected()

    def test_competing_role_and_duplicate(self):
        self.record["entries"][2]["participants"][0]["role"] = "supervisor"
        self.pin()
        self.rejected()
        self.record["entries"][2]["participants"][0]["role"] = "associated_person"
        self.record["entries"][1]["participants"] = [dict(id="p2", ref="m1", role="associated_person")]
        self.pin()
        self.rejected()

    def test_earlier_scope_and_wrong_caption(self):
        self.step["postings"] = ["e1", "e2"]
        self.rejected()
        self.step["postings"] = ["e2"]
        self.step["caption"] = "ur-nig2"
        self.rejected()
