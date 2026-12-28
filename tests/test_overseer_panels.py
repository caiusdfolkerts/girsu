from copy import deepcopy
from unittest import TestCase

from maintenance import overseer_panels
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class OverseerPanelTests(TestCase):
    def setUp(self):
        self.raw = (b"&P999998 = test\n@tablet\n1. tug2 x\n$ rest broken\n@reverse\n"
                    b"$ beginning broken\n1'. tug2 a-tu ugula\n2'. ugula a-tu\n")
        editor = RecordBuilder("P999998", self.raw, document_type="account")
        r = self.record = editor.record
        a, b, c = [editor.anchor(n, 0, count) for n, count in [(3, 2), (7, 3), (8, 2)]]
        for k, ev, role, name in [("a", a, "associated_person", "x"), ("b", b, "associated_person", "a-tu"),
                                  ("c", c, "supervisor", "a-tu")]:
            r["mentions"].append(dict(id="m" + k, literal=name, search_form=name))
            person = dict(id="p" + k, ref="m" + k, role=role, evidence=[ev])
            r["entries"].append(dict(id=k, kind="group" if k == "c" else "detail",
                                     part_id="part", evidence=[ev], participants=[person],
                                     items=[dict(id="i" + k, type_id="personnel")]))
        r["relations"].append(dict(id="rel", type="unclassified", native_label="ugula a-tu",
                                    subject_id="c", evidence=[c], scope_refs=["a", "b"]))
        self.step = dict(relation="rel", before=["a"], after=["b"], cuts=[4, 6], grounds=[3, 7, 8],
                         text="Local caption.", extension="The earlier group is uncertain.")
        self.pin()

    def pin(self):
        self.step.pop("pin", None)
        self.step["prior"] = digest(encode(self.record))
        self.step["pin"] = digest(encode(self.step))

    def reject(self):
        old = deepcopy(self.record)
        with self.assertRaises(ValueError):
            overseer_panels.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record, old)

    def test_secure_panel_and_held_extension(self):
        old = deepcopy(self.record["entries"])
        overseer_panels.repair(self.record, [self.step], self.raw)
        self.assertEqual(self.record["entries"], old)
        secure, pending = self.record["relations"]
        self.assertEqual(secure["scope_refs"], ["b"])
        self.assertEqual(secure["subject_id"], "c")
        self.assertEqual(pending["scope_refs"], ["a"])
        self.assertIsNone(pending["subject_id"])
        q, hold = self.record["qualifications"]
        self.assertEqual(q["support"], "well_supported")
        self.assertFalse(hold["alternatives"]["exhaustive"])
        option, = hold["alternatives"]["options"]
        self.assertEqual(option["assignments"], [
            dict(target=dict(record_id=pending["id"], field="/subject_id"), value="c")])
        self.reject()

    def test_repeated_supervisor(self):
        self.step["extension"] = None
        self.pin()
        overseer_panels.repair(self.record, [self.step], self.raw)
        only, = self.record["relations"]
        self.assertEqual(only["scope_refs"], ["b"])
        self.assertFalse(self.record["document"]["important_uncertainty"])

    def test_wrong_opening(self):
        self.step["extension"] = None
        self.record["mentions"][1]["search_form"] = "another"
        self.pin()
        self.reject()

    def test_changed_ledger(self):
        self.step["before"] = ["b"]
        self.reject()

    def test_changed_supervisor(self):
        self.record["entries"][-1]["participants"][0]["role"] = "recipient"
        self.pin()
        self.reject()
