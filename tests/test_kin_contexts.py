from copy import deepcopy
from unittest import TestCase

from maintenance import kin_contexts
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class KinContextTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. 1(disz) a-tu\n$ rest broken\n"
                    b"2. 1(disz) nin-ezem\n3. 1(disz) ur-tur\n4. dumu-ni-me\n")
        editor = self.editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=8)])]
        self.refs = [editor.anchor(n, 0, 2 if n != 7 else 1) for n in (3, 5, 6, 7)]
        for key, ref in zip(["one", "two", "three", "group"], self.refs, strict=True):
            r["entries"].append(dict(id=key, part_id="tablet", kind="group", evidence=[ref]))
        self.frame = dict(id="frame", type="unclassified", native_label="dumu-ni-me",
                          value=dict(code="unclassified", native_term="dumu-ni-me"),
                          evidence=self.refs[-1:], subject_id="group",
                          scope_refs=["one", "two", "three"])
        r["relations"].append(self.frame)
        self.step = dict(caption="frame", relations=["frame"], claims=[], line=7, boundary=4,
                         keep=["two", "three"], refs=self.refs[3:] + self.refs[1:3],
                         text="Only two postings survive after the break.")

    def assess(self, rid, more=()):
        key = self.editor.qualify([dict(record_id=rid, field="/scope_refs"), *more],
                                  "well_supported", ["permitted_use"],
                                  "Only the local context is specified.", self.refs[-1:])
        self.step["claims"].append(key)

    def paired(self):
        self.record["relations"].append(dict(id="child", type="child_of", subject_id=None,
                                             object_id=None, evidence=self.refs[-1:],
                                             scope_refs=["one", "two", "three"]))
        self.step["relations"].append("child")
        self.assess("child")

    def plan(self):
        self.step["pin"] = kin_contexts._pin(self.record, local_index(self.record),
                                             self.editor.lines, self.step)
        return [self.step]

    def test_limit_with_no_endpoint_or_membership_inference(self):
        self.assess("frame")
        self.paired()
        plan = self.plan()
        prior = deepcopy(self.record)
        kin_contexts.repair(self.record, plan, self.raw)
        for obj in prior["relations"]:
            obj["scope_refs"] = ["two", "three"]
        for note in prior["reasoning"]:
            note.update(evidence_refs=self.step["refs"], text=self.step["text"] + " " + note["text"])
        self.assertEqual(self.record, prior)
        with self.assertRaises(ValueError):
            kin_contexts.repair(self.record, plan, self.raw)

    def test_cover_unassessed_twin_with_common_scope_only(self):
        self.paired()
        kin_contexts.repair(self.record, self.plan(), self.raw)
        self.assertEqual(self.record["qualifications"][0]["targets"],
                         [dict(record_id=k, field="/scope_refs") for k in ("child", "frame")])

    def test_one_caption_without_a_surviving_context(self):
        self.raw = self.raw.replace(b"4. dumu-ni-me", b"$ beginning broken\n4. dumu-ni-me")
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        self.record["document"]["source_version"] = editor.record["document"]["source_version"]
        self.editor.lines = editor.lines
        local_index(self.record)[self.refs[-1]]["spans"][0]["line"] = 8
        self.record["relations"].append(dict(id="word", type="unclassified", native_label="dumu-ni-me",
                                               evidence=self.refs[-1:], subject_id="group", object_id=None))
        target = dict(record_id="word", field="/type")
        self.assess("frame", [target])
        self.step.update(line=8, boundary=7, keep=[], refs=self.refs[-1:],
                         text="Only the damaged caption survives after the break.")
        kin_contexts.repair(self.record, self.plan(), self.raw)
        self.assertNotIn("scope_refs", self.frame)
        self.assertEqual(self.record["qualifications"][0]["targets"], [target])

    def test_no_subset_by_guess_or_new_context(self):
        self.assess("frame")
        self.plan()
        for change in (dict(keep=["two"]), dict(keep=["one"]), dict(keep=["three", "two"]),
                       dict(text="Different basis."), dict(boundary=3), dict(refs=self.refs)):
            with self.assertRaises(ValueError):
                kin_contexts.repair(self.record, [dict(self.step, **change)], self.raw)

    def test_no_unpaired_or_changed_reading(self):
        self.assess("frame")
        self.paired()
        plan = self.plan()
        for collection, change in (("relations", dict(object_id="one")),
                                   ("relations", dict(scope_refs=["one", "two"])),
                                   ("reasoning", dict(text="Another claim.")),
                                   ("qualifications", dict(support="ambiguous"))):
            r = deepcopy(self.record)
            r[collection][-1].update(change)
            with self.assertRaises(ValueError):
                kin_contexts.repair(r, plan, self.raw)
        with self.assertRaises(ValueError):
            kin_contexts.repair(self.record, [dict(self.step, relations=["frame"])], self.raw)

    def test_atomic_duplicate_and_witness_guards(self):
        self.assess("frame")
        plan = self.plan()
        prior = deepcopy(self.record)
        for steps, raw in (([], self.raw), (plan + plan, self.raw), (plan, self.raw + b"\n")):
            with self.assertRaises(ValueError):
                kin_contexts.repair(self.record, steps, raw)
            self.assertEqual(self.record, prior)


class ChildCaptionTests(TestCase):
    def setUp(self):
        from maintenance import child_captions
        self.module = child_captions
        self.raw = (b"&P999998 = test\n@tablet\n1. 1(disz) a-tu\n"
                    b"2. 1(disz) nin-ezem\n3. dumu-ni-me\n4. dumu nam-ha-ni\n")
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        r["document"]["coverage"] = dict(status="complete", gaps=[])
        r["document"]["parts"] = [dict(id="tablet", kind="tablet", parent_id=None,
                                       line_ranges=[dict(start=2, end=7)])]
        refs = [editor.anchor(n, 0, m) for n, m in [(3, 2), (4, 2), (5, 1), (6, 2)]]
        kid = editor.mention("person", [editor.anchor(4, 1, 2)], "tablet", "nin-ezem")
        parent = editor.mention("person", [editor.anchor(6, 1, 2)], "tablet", "nam-ha-ni")
        r["entries"].append(dict(id="group", part_id="tablet", kind="group", evidence=refs[-1:]))
        r["relations"].extend([
            dict(id="plural", type="child_of", evidence=refs[2:3], subject_id=None, object_id=None),
            dict(id="named", type="child_of", evidence=refs[-1:], subject_id=kid,
                 object_id=parent, scope_refs=["group"])])
        qid = editor.qualify([dict(record_id="plural", field="/" + field)
                              for field in ("subject_id", "object_id")],
                             "unresolved", ["permitted_use"], "The plural group remains open.",
                             refs[:3], null_reason="unresolved")
        p = self.step = dict(relation="named", child=kid, parent=parent, refs=refs,
                             grounds=[qid], line=6, text="The intervening group leaves the child open.")
        p["pin"] = self.module._pin(r, local_index(r), editor.lines, p)

    def test_only_child_held_in_non_exhaustive_candidate(self):
        prior = deepcopy(self.record)
        self.module.repair(self.record, [self.step], self.raw)
        prior["relations"][-1]["subject_id"] = None
        self.assertEqual(self.record["relations"], prior["relations"])
        self.assertEqual(self.record["entries"], prior["entries"])
        q = self.record["qualifications"][-1]
        self.assertEqual(q["support"], "ambiguous")
        self.assertEqual(q["null_reason"], "unresolved")
        t = dict(record_id="named", field="/subject_id")
        self.assertEqual(q["targets"], [t])
        self.assertFalse(q["alternatives"]["exhaustive"])
        opt, = q["alternatives"]["options"]
        self.assertEqual(opt["assignments"], [dict(target=t, value=self.step["child"])])

    def test_reject_reassigned_group_or_parent(self):
        for section, edit in (("entries", dict(group_members=[self.step["child"]])),
                              ("mentions", dict(kind="collective")),
                              ("relations", dict(object_id=self.step["child"])),
                              ("reasoning", dict(text="Revised reading."))):
            r = deepcopy(self.record)
            r[section][-1].update(edit)
            with self.assertRaises(ValueError):
                self.module.repair(r, [self.step], self.raw)

    def test_reject_altered_decision_or_witness(self):
        p = self.step
        for plan, raw in (([p, p], self.raw), ([dict(p, text="Other basis.")], self.raw),
                          ([p], self.raw + b"\n"), ([dict(p, line=5)], self.raw)):
            with self.assertRaises(ValueError):
                self.module.repair(self.record, plan, raw)
