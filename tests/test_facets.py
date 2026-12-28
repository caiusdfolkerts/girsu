"""Small self-contained V1 fixtures for class distinctions and exclusions."""
from copy import deepcopy
import unittest
from maintenance import calf_facets, worker_facets
from maintenance.storage import digest
from maintenance.validator import local_index


def fixture(cattle=False):
    first = "ab2 amar ga" if cattle else "gurusz"
    second = "gu4 amar ga" if cattle else "dumu-munus"
    raw = f"&P000001 = test\n@tablet\n1. 1(disz) {first}\n2. 1(disz) {second}\n".encode()
    refs = [dict(id="ev1", spans=[dict(line=4, token_start=1, token_end=1 + len(second.split()))])]
    item = dict(id="item1", designation=["ev1"], native_term_id="atf:" + second.replace(" ", "%20"),
                type_id="unclassified" if cattle else "personnel")
    if cattle:
        refs.append(dict(id="ev2", spans=[dict(line=4, token_start=2, token_end=4)]))
        item["attributes"] = {"age_class": dict(value="atf:amar%20ga", evidence=["ev2"])}
    m = dict(id="measure1", subject_ref="item1", function="amount",
             adopted=dict(dimension="count", components={"count": "1"}, standard_ref=None))
    record = dict(document=dict(source_id="P000001", source_version=dict(bytes=len(raw), sha256=digest(raw)),
                                evidence=refs),
                  entries=[dict(id="entry1", kind="detail", items=[item], measurements=[m])],
                  relations=[], mentions=[], reasoning=[], qualifications=[])
    step = dict(item="item1", entry="entry1", measure="measure1", anchor="ev1", at=[4, 1],
                words=["1(disz)", *second.split()], reason="The two classes are separate.")
    if cattle:
        step.update(word="gu4", pair=[[3, ["1(disz)", *first.split()]], [4, step["words"]]], claims=[])
    else:
        step.update(term=second, context=[[3, "1. 1(disz) gurusz"]])
    module = calf_facets if cattle else worker_facets
    step["binding"] = module._binding(local_index(record), step)
    return module, record, [step], raw


class ClassFacetTests(unittest.TestCase):
    def test_child_class_is_split_at_written_hyphen(self):
        module, record, plan, raw = fixture()
        edits = module.repair(record, plan, raw)
        ix = local_index(record)
        attrs = ix["item1"]["attributes"]
        self.assertEqual(len(edits[0]["added"]), 2)
        for key, word, start, end in (("sex", "munus", 5, 10), ("age_class", "dumu", 0, 4)):
            self.assertEqual(attrs[key]["value"], "atf:" + word)
            self.assertEqual(ix[attrs[key]["evidence"][0]]["spans"], [
                dict(line=4, token_start=1, token_end=2, character_start=start, character_end=end)])
        self.assertEqual(ix["item1"]["native_term_id"], "atf:dumu-munus")

    def test_calf_keeps_suckling_age_and_class(self):
        module, record, plan, raw = fixture(True)
        before = deepcopy(record)
        module.repair(record, plan, raw)
        ix = local_index(record)
        attrs = ix["item1"]["attributes"]
        self.assertEqual(attrs["sex"]["value"], "atf:gu4")
        self.assertEqual(ix[attrs["sex"]["evidence"][0]]["spans"],
                         [dict(line=4, token_start=1, token_end=2)])
        self.assertEqual(attrs["age_class"], local_index(before)["item1"]["attributes"]["age_class"])
        self.assertEqual(ix["item1"]["type_id"], "unclassified")

    def test_changed_evidence_or_hold_blocks_replay(self):
        for cattle in (False, True):
            for case in ("count", "anchor", "marked", "hold", "repeat"):
                with self.subTest(cattle=cattle, case=case):
                    module, record, plan, raw = fixture(cattle)
                    if case == "count":
                        local_index(record)["measure1"]["adopted"]["dimension"] = "relative_work"
                    if case == "anchor":
                        local_index(record)["ev1"]["spans"][0]["token_start"] = 0
                    if case == "marked":
                        raw = raw.replace(b"1(disz) gu", b"1(disz) [gu").replace(b"dumu-", b"[dumu-")
                        record["document"]["source_version"] = dict(bytes=len(raw), sha256=digest(raw))
                    if case == "hold":
                        record["qualifications"].append(dict(id="q1", support="ambiguous",
                            targets=[dict(record_id="item1", field="/type_id")]))
                    if case == "repeat":
                        plan += plan
                    before = deepcopy(record)
                    with self.assertRaises(ValueError):
                        module.repair(record, plan, raw)
                    self.assertEqual(before, record)
