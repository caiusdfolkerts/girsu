from copy import deepcopy
from unittest import TestCase

from maintenance import office_codes
from maintenance.storage import digest


class MarkedOfficeTests(TestCase):
    def setUp(self):
        self.text = b"&P999998 = Example\n1. [engar] ba-zi\n"
        source = dict(sha256=digest(self.text), bytes=len(self.text))
        ev = dict(id="label", spans=[dict(line=2, token_start=0, token_end=1)])
        doc = dict(source_id="P999998", source_version=source, evidence=[ev])
        self.title = dict(id="title", type="title", evidence=["label"], subject_id="holder",
                          value=dict(code="unclassified", native_term="[engar]"))
        self.plan = [["title", "unclassified", "farmer", "[engar]", "holder",
                      dict(label="[engar]"), "The restored title is an engar."]]
        self.claim = dict(id="q1", support="well_supported",
                          targets=[dict(record_id="title", field="/value")])
        self.record = dict(document=doc, mentions=[dict(id="holder")],
                           relations=[self.title], qualifications=[self.claim])

    def test_title_category_and_bearer_are_distinct(self):
        before = deepcopy(self.record)
        office_codes.marked(self.record, self.plan, self.text)
        before["relations"][0]["value"]["code"] = "farmer"
        self.assertEqual(self.record, before)

    def test_hold_attachment_without_losing_office(self):
        self.title["subject_id"] = self.plan[0][4] = None
        self.record["qualifications"].append(dict(id="q2", support="unresolved",
                                                  targets=[dict(record_id="title", field="/subject_id")]))
        office_codes.marked(self.record, self.plan, self.text)
        self.assertIsNone(self.title["subject_id"])
        self.assertEqual(self.title["value"]["code"], "farmer")

    def test_refuse_disputed_or_wrong_category(self):
        self.claim["support"] = "ambiguous"
        with self.assertRaisesRegex(ValueError, "title evidence"):
            office_codes.marked(self.record, self.plan, self.text)
        self.claim["support"] = "well_supported"
        self.plan[0][2] = "overseer"
        with self.assertRaisesRegex(ValueError, "unsupported office"):
            office_codes.marked(self.record, self.plan, self.text)

    def test_complement_does_not_set_bearer(self):
        self.text = b"&P999998 = Example\n1. sagi {d}nin-gir2-su\n"
        doc = self.record["document"]
        doc["source_version"].update(sha256=digest(self.text), bytes=len(self.text))
        span = doc["evidence"][0]["spans"][0]
        self.title["value"]["native_term"] = "sagi {d}nin-gir2-su"
        self.plan[0][2:6] = ["cupbearer", "sagi {d}nin-gir2-su", None, {"label": "sagi"}]
        self.title["subject_id"] = None
        self.record["qualifications"].append(dict(id="q2", support="ambiguous",
                                                  targets=[dict(record_id="title", field="/subject_id")]))
        with self.assertRaisesRegex(ValueError, "title complement"):
            office_codes.repair(self.record, self.plan, self.text)
        span["token_end"] = 2
        self.plan[0][5]["label"] = self.title["value"]["native_term"]
        office_codes.repair(self.record, self.plan, self.text)
        self.assertEqual(self.title["value"]["code"], "cupbearer")
        self.assertIsNone(self.title["subject_id"])
        self.assertEqual(self.title["value"]["native_term"], "sagi {d}nin-gir2-su")
