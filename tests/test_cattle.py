from copy import deepcopy
import unittest
from urllib.parse import quote

from maintenance.cattle import errors, repair_cattle
from maintenance.storage import digest


def source(phrases):
    raw = ("&P108535 = Test\n" + "\n".join(f"{n}. {p}" for n, p in enumerate(phrases, 1))).encode()
    evidence, items = [], []
    for n, phrase in enumerate(phrases, 1):
        key = f"ev{n}"
        evidence.append(dict(id=key, spans=[dict(line=n + 1, token_start=0,
                                                 token_end=len(phrase.split()))]))
        items.append(dict(id=f"item{n}", designation=[key],
                          native_term_id="atf:" + quote(phrase, safe=""), type_id="ox"))
    document = dict(source_id="P108535", source_version=dict(bytes=len(raw), sha256=digest(raw)),
                    evidence=evidence)
    return dict(document=document, entries=[dict(items=items)], qualifications=[], reasoning=[]), raw


class CattleTests(unittest.TestCase):
    def test_native_heads_and_comparison_endpoints(self):
        positive = ["ab2", "ab2-mah2", "ab2] mah2", "ab2# mu 3(asz)", "[ab2] amar ga",
                    "ab2 szu-gi4", "ab2-gesz", "amar ab2 nu2-a", "nu ab2-mah2",
                    "nu ab2 2(disz@t) su-ga engar", "sag ab2 1(disz)-sze3"]
        other = ["gu4 ab2 ur3", "gu4 ab2-ba", "gu4-gesz sag ab2-mah2-sze3",
                 "gu4 3(disz) sag ab2-sze3", "ab2 gu4 hi-a", "ab2 gu4-gesz",
                 "gu4 gesz", "ab2x", "ab2-unknown"]
        record, raw = source(positive + other)
        original = deepcopy(record)
        problems = list(errors(record, raw))
        self.assertEqual(len(problems), len(positive))
        self.assertEqual(record, original)
        changes = repair_cattle(record, raw)
        self.assertEqual(len(changes), len(positive))
        self.assertEqual(list(errors(record, raw)), [])
        for n in range(len(positive)):
            original["entries"][0]["items"][n]["type_id"] = "unclassified"
        self.assertEqual(record, original)
        self.assertEqual(repair_cattle(record, raw), [])

    def test_marks_attributes_and_held_option(self):
        record, raw = source(["[ab2] amar ga", "gu4 gesz"])
        first, second = record["entries"][0]["items"]
        first["type_id"] = None
        second["attributes"] = {"status": {"value": "atf:sag%20ab2", "evidence": ["ev2"]}}
        target = dict(record_id="item1", field="/type_id")
        branch = dict(assignments=[dict(target=target, value="ox")])
        record["qualifications"] = [dict(targets=[target], alternatives=dict(options=[branch]))]
        before = deepcopy(record)
        problems = list(errors(record, raw))
        self.assertEqual(record, before)
        self.assertEqual(len(problems), 1)
        self.assertIn("/alternatives/options/0/assignments/0/value", problems[0])
        changes = repair_cattle(record, raw)
        self.assertEqual(len(changes), 1)
        self.assertFalse(list(errors(record, raw)))
        self.assertIsNone(first["type_id"])
        self.assertEqual(second["type_id"], "ox")
        self.assertEqual(branch["assignments"][0]["value"], "unclassified")
        self.assertEqual(repair_cattle(record, raw), [])

    def test_requires_matching_selected_literal(self):
        record, raw = source(["gu4 ab2", "ab2"])
        first, second = record["entries"][0]["items"]
        first["native_term_id"] = "atf:ab2"
        second["designation"] = None
        self.assertFalse(repair_cattle(record, raw))

    def test_shared_wording_preserves_the_rest_of_the_assessment(self):
        record, raw = source(["ab2-mah2", "gu4-gesz"])
        record["reasoning"] = [dict(text="The stock is explicit. broad ox category preserves cattle, "
                                     "not assertion every cow is castrated male. Preserve age classes.")]
        result = repair_cattle(record, raw)
        self.assertEqual(len(result), 2)
        text = record["reasoning"][0]["text"]
        self.assertIn("unclassified", text)
        self.assertTrue(text.startswith("The stock is explicit."))
        self.assertTrue(text.endswith("Preserve age classes."))
        self.assertFalse(repair_cattle(record, raw))
