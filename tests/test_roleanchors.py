import unittest
from copy import deepcopy

from maintenance import roleanchors
from maintenance.author import RecordBuilder
from maintenance.validator import _witness, local_index


class RoleAnchorTests(unittest.TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = witness\n1. 1(disz) tug2\n2. ki ur-{d}nin-sun2-ka i3-gal2-la\n"
                    b"3. kiszib3 lu2-gi-na\n@seal 1\n1. lu2-gi-na\n2. dumu da-da\n")
        self.record = RecordBuilder("P999998", self.raw).record
        d = self.record["document"]
        d["parts"] = [dict(id="p", kind="tablet", parent_id=None,
                           line_ranges=[dict(start=1, end=5)]),
                      dict(id="seal", kind="seal", parent_id=None,
                           line_ranges=[dict(start=5, end=8)])]
        for key, line, start, end in (("goods", 2, 0, 2), ("custody", 3, 0, 3),
                                      ("holder", 3, 1, 2), ("caption", 4, 0, 2),
                                      ("party", 4, 1, 2), ("legend", 6, 0, 1)):
            d["evidence"].append(dict(id=key, spans=[dict(line=line, token_start=start, token_end=end)]))
        self.record["mentions"] = [
            dict(id="m1", kind="person", literal="ur-{d}nin-sun2-ka", search_form="ur-{d}nin-sun2",
                 part_id="p", evidence=["holder"]),
            dict(id="m2", kind="person", literal="lu2-gi-na", search_form="lu2-gi-na",
                 part_id="p", evidence=["party"]),
            dict(id="m3", kind="person", literal="lu2-gi-na", search_form="lu2-gi-na",
                 part_id="seal", evidence=["legend"])]
        self.record["relations"] = [dict(id="r", type="seal_owner", subject_id="m3",
                                         object_id="seal", evidence=["legend"])]
        self.host = dict(id="e", kind="detail", part_id="p", evidence=["goods"],
                         action=dict(id="a", type="custody", state="stated", evidence=["custody"]),
                         participants=[dict(id="l1", role="custodian", ref="m1", evidence=["goods"]),
                                       dict(id="l2", role="unclassified", native_label="kiszib3",
                                            ref="m2", evidence=["caption"])])
        self.record["entries"] = [self.host]
        self.index = local_index(self.record)
        _, self.lines = _witness(d, self.raw)
        self.plan = [roleanchors.describe(self.record, self.index, self.lines, "e", "l1", "replace")]

    def apply(self):
        return roleanchors.repair(self.record, self.plan, self.raw)

    def rejected(self):
        expected = deepcopy(self.record)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.record, expected)

    def test_exact_custody_clause_replaces_goods_citation(self):
        before = deepcopy(self.record)
        result, = self.apply()
        self.assertEqual(result["prior"]["evidence"], ["goods"])
        self.assertEqual(result["result"]["evidence"], ["custody"])
        self.assertEqual(self.host["participants"][0], result["result"])
        self.assertEqual(self.record["document"], before["document"])
        self.assertEqual(self.record["mentions"], before["mentions"])
        self.rejected()

    def test_keep_posting_and_intern_missing_clause_once(self):
        self.raw = b"&P999998 = witness\n1. 1(disz) tug2\n2. ugula lu2-gi-na\n"
        self.record = RecordBuilder("P999998", self.raw).record
        self.record["document"]["parts"] = [dict(id="p", kind="tablet", parent_id=None,
                                                 line_ranges=[dict(start=1, end=4)])]
        self.record["document"]["evidence"] = [
            dict(id="goods", spans=[dict(line=2, token_start=0, token_end=2)]),
            dict(id="name", spans=[dict(line=3, token_start=1, token_end=2)])]
        self.record["mentions"] = [dict(id="m1", kind="person", literal="lu2-gi-na",
                                        search_form="lu2-gi-na", part_id="p", evidence=["name"])]
        self.host = dict(id="e", kind="detail", part_id="p", evidence=["goods"],
                         participants=[dict(id="l1", role="supervisor", ref="m1", evidence=["goods"])])
        self.record["entries"] = [self.host]
        self.index = local_index(self.record)
        _, self.lines = _witness(self.record["document"], self.raw)
        self.plan = [roleanchors.describe(self.record, self.index, self.lines, "e", "l1", "retain")]
        edit, = self.apply()
        self.assertEqual(edit["added"]["spans"], [dict(line=3, token_start=0, token_end=2)])
        self.assertEqual(self.host["participants"][0]["evidence"], ["goods", edit["added"]["id"]])
        self.rejected()

    def test_reject_contested_or_already_anchored(self):
        self.record["qualifications"] = [dict(id="q", support="ambiguous",
                                             targets=[dict(record_id="l1", field="/role")])]
        self.rejected()
        self.record["qualifications"] = []
        self.host["participants"][0]["evidence"] = ["holder"]
        self.rejected()

    def test_reject_different_party_or_witness(self):
        self.host["participants"][0]["ref"] = "m2"
        self.rejected()
        self.host["participants"][0]["ref"] = "m1"
        self.index["m1"]["part_id"] = "seal"
        self.rejected()

    def test_reject_duplicate_and_changed_plan(self):
        self.plan *= 2
        self.rejected()
        self.plan.pop()
        self.plan[0]["clause"] = "ki ur-{d}nin-sun2-ka"
        self.rejected()

    def test_reject_wrong_original(self):
        self.raw += b"3. extra\n"
        self.rejected()

    def test_body_party_keeps_legend_distinct(self):
        self.plan = [roleanchors.seal_step(self.record, self.index, self.lines, 4)]
        original = deepcopy(self.record)
        link, marker = self.apply()
        self.assertEqual(link["result"]["role"], "document_party")
        self.assertNotIn("native_label", link["result"])
        self.assertEqual(marker["result"]["subject_id"], "m2")
        self.assertEqual(marker["result"]["scope_refs"], ["e"])
        self.assertEqual(marker["result"]["native_label"], "kiszib3")
        self.assertEqual(self.record["mentions"], original["mentions"])
        self.assertEqual(self.record["relations"][0], original["relations"][0])
        self.assertEqual(len(self.record["relations"]), 2)
        self.rejected()

    def test_reject_different_legend_or_existing_marker(self):
        self.plan = [roleanchors.seal_step(self.record, self.index, self.lines, 4)]
        self.index["m3"]["search_form"] = "lu2-gi-na-ta"
        self.rejected()
        self.index["m3"]["search_form"] = "lu2-gi-na"
        self.record["relations"].append(dict(id="old", type="unclassified", native_label="kiszib3",
                                             subject_id="m2", scope_refs=["e"], evidence=["caption"]))
        self.rejected()

    def test_reject_held_marker_scope(self):
        self.plan = [roleanchors.seal_step(self.record, self.index, self.lines, 4)]
        self.record["qualifications"] = [dict(id="q", support="unresolved",
                                             targets=[dict(record_id="e", field="/participants")])]
        self.rejected()
