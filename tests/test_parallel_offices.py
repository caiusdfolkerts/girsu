"""One accepted restoration and an intact control on a different occurrence."""
import unittest
from copy import deepcopy
from maintenance.parallel_offices import binding, repair
from maintenance.storage import digest
from maintenance.validator import _witness


def fixture():
    raw = b"&P000001 = test\n@tablet\n1. ur-mes nu-banda3-gu4\n2. ur-mes nu-banda3#-[gu4]\n"
    anchors = []
    for line in (3, 4):
        for start, end in ((0, 1), (1, 2), (0, 2)):
            anchors.append(dict(id=f"ev{len(anchors) + 1}",
                                spans=[dict(line=line, token_start=start, token_end=end)]))
    record = dict(
        document=dict(source_id="P000001", source_version=dict(bytes=len(raw), sha256=digest(raw)),
                      evidence=anchors),
        mentions=[dict(id="m1", evidence=["ev1"], kind="person"),
                  dict(id="m2", evidence=["ev4"], kind="person")],
        relations=[dict(id="rel1", type="title", subject_id="m1", evidence=["ev2"],
                        value=dict(code="overseer", native_term="nu-banda3-gu4")),
                   dict(id="rel2", type="title", subject_id="m2", evidence=["ev5"],
                        value=dict(code="unclassified", native_term="nu-banda3#-[gu4]"))],
        qualifications=[dict(id="q1", support="well_supported", reasoning_ref="reason1",
                             targets=[dict(record_id="rel2", field="/value/code")])],
        reasoning=[dict(id="reason1", evidence_refs=["ev6"], text="The office is supplied.")])
    from maintenance.validator import local_index
    ev, _ = _witness(record["document"], raw)
    step = dict(id="rel2", assessment="q1", parallel="rel1",
                reason="The intact title in L3 supports the supplied cattle designation in L4.")
    step["binding"] = binding(local_index(record), ev, step)
    return record, [step], raw


class ParallelOfficeTests(unittest.TestCase):
    def test_only_adopted_code_and_related_assessment(self):
        record, plan, raw = fixture()
        expected = deepcopy(record)
        expected["relations"][1]["value"]["code"] = "overseer"
        expected["qualifications"][0]["reading_marks"] = [
            dict(evidence_ref="ev5", condition="restored"),
            dict(evidence_ref="ev5", condition="damaged")]
        expected["reasoning"][0].update(text=plan[0]["reason"],
                                        evidence_refs=["ev6", "ev5", "ev4", "ev2", "ev1"])
        self.assertEqual(len(repair(record, plan, raw)), 1)
        self.assertEqual(record, expected)

    def test_stale_or_ambiguous_evidence_is_rejected(self):
        for field in ("control", "bearer", "reason", "support", "literal"):
            with self.subTest(field=field):
                record, plan, raw = fixture()
                if field == "control":
                    record["relations"][0]["value"]["code"] = "unclassified"
                if field == "bearer":
                    record["relations"][1]["subject_id"] = "m1"
                if field == "reason":
                    record["reasoning"][0]["text"] = "Reading disputed."
                if field == "support":
                    record["qualifications"][0]["support"] = "ambiguous"
                if field == "literal":
                    raw = raw.replace(b"gu4]", b"gu4?]")
                    record["document"]["source_version"] = dict(bytes=len(raw), sha256=digest(raw))
                before = deepcopy(record)
                with self.assertRaises(ValueError):
                    repair(record, plan, raw)
                self.assertEqual(record, before)
