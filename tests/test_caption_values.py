"""The choice of title bearer must not erase the supplied title."""
from unittest import TestCase

from maintenance import caption_values, defaults, selection
from maintenance.author import RecordBuilder
from maintenance.storage import digest, encode


class CaptionValues(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Example\n1. dumu nimgir#-di#-[de3 gudu4]\n"
        b = RecordBuilder("P999998", self.raw)
        b.anchor(2, 0, 3)
        b.record["document"]["evidence"][0]["id"] = "ev49"
        word = b.anchor(2, 2, 3)
        self.r = b.record
        rel = dict(id="r", type="title", subject_id=None, evidence=[word],
                   value=dict(code="gudu_priest", native_term="gudu4]"))
        self.r["relations"].append(rel)
        target = dict(record_id="r", field="/subject_id")
        code = dict(record_id="r", field="/value/code")
        choices = [dict(id="o" + v, assignments=[dict(target=target, value=v)]) for v in ("a", "b")]
        key = b.qualify([target, code], "unresolved", ["meaning"], "Bearer open.", ["ev49"],
                        null_reason="unresolved", alternatives=dict(exhaustive=False, options=choices))
        self.q = self.r["qualifications"][0]
        self.plan = [dict(id="r", claim=key, anchor=word, words="gudu4]", text="The title is supplied.",
                          binding=digest(encode([rel, self.q, self.r["reasoning"][0]])))]

    def title(self):
        view = defaults.materialize(selection.envelope(encode(self.r), number=1), self.raw)
        return view["record"]["relations"][0]

    def test_title_and_bearer(self):
        self.assertIsNone(self.title()["value"]["code"])
        caption_values.repair(self.r, self.plan, self.raw)
        self.assertEqual(self.title()["value"]["code"], "gudu_priest")
        self.assertIsNone(self.title()["subject_id"])
        self.assertEqual(self.q["targets"], [dict(record_id="r", field="/subject_id")])

    def test_changed_bearer(self):
        self.q["alternatives"]["options"][0]["assignments"][0]["value"] = "c"
        with self.assertRaises(ValueError):
            caption_values.repair(self.r, self.plan, self.raw)
