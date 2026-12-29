"""Small synthetic witnesses test authoring mechanics independently of the release."""

import hashlib
import importlib.util
import unittest

if importlib.util.find_spec("jsonschema_rs") is None:
    raise unittest.SkipTest("The optional authoring tools require jsonschema-rs")

from maintenance.author import RecordBuilder, original_view
from maintenance.validator import local_index


SOURCE = (
    b"&P999999 = Example\r\n#atf: lang sux\r\n@tablet\r\n@obverse\r\n"
    b"1. 1(u) la2 1(disz) udu\r\n2. ki lu2-iri-mu-ta\r\n"
    b"3. nu-ur2-i3-li2 szu ba-ti\r\n"
)


def example():
    b = RecordBuilder("P999999", SOURCE, edition="Example", document_type="receipt")
    part = b.add("parts", {"kind": "tablet", "parent_id": None,
                           "line_ranges": [{"start": 3, "end": 8}]})
    subject = b.anchor(5, 3, 4)
    line = b.anchor(5, 0, 4)
    source = b.mention("person", [b.anchor(6, 1, 2, 0, 10)], part, "lu2-iri-mu")
    recipient = b.mention("person", [b.anchor(7, 0, 1)], part, "nu-ur2-i3-li2")
    terms = [b.term([b.anchor(5, 0, 1)], "count"),
             b.term([b.anchor(5, 1, 3)], "count", op="subtract")]
    b.quantity_panel(
        part, "detail", [line, b.anchor(6, 0, 2), b.anchor(7, 0, 3)],
        [{"type_id": "sheep", "designation": [subject], "terms": terms,
          "evidence": [line], "rule": "entity_count", "dimension": "count", "adopt": True}],
        action=b.action("receipt", "source_asserts_completed", [b.anchor(7, 1, 3)]),
        participants=[b.link(source, "source", [b.anchor(6, 0, 2)]),
                      b.link(recipient, "recipient", [b.anchor(7, 0, 3)])],
    )
    b.coverage("complete")
    return b


class AuthorTests(unittest.TestCase):
    def test_edited_record_respects_retired_ids_on_its_own_chain(self):
        from unittest.mock import patch

        record = example().build()
        record["document"]["supersedes"] = {"sha256": "a" * 64}
        reservations = {"P999999": ("a" * 64, ["q1", "q3"])}
        with patch("maintenance.author.decisions_for", return_value=reservations):
            editor = RecordBuilder._for_edit(record, SOURCE)
            self.assertEqual(editor.new_id("q"), "q2")
            self.assertEqual(editor.new_id("q"), "q4")
            record["document"]["supersedes"] = {"sha256": "b" * 64}
            other = RecordBuilder._for_edit(record, SOURCE)
            self.assertEqual(other.new_id("q"), "q1")

    def test_new_pass_allocates_separate_keys_and_reuses_evidence(self):
        record = example().build()
        b = RecordBuilder._for_edit(record, SOURCE, namespace="portion")
        self.assertEqual(b.new_id("q"), "q_portion1")
        self.assertEqual(b.new_id("q"), "q_portion2")
        self.assertEqual(b.anchor(6, 0, 2), b.anchors(b.original_view("ki lu2-iri-mu-ta")["matches"]))
        with self.assertRaises(ValueError):
            RecordBuilder._for_edit(record, SOURCE, namespace="/").new_id("q")

    def test_exact_view_and_anchor_interning(self):
        b = example()
        view = b.original_view("ki lu2-iri-mu-ta")
        self.assertEqual(view["source_version"]["sha256"], hashlib.sha256(SOURCE).hexdigest())
        self.assertEqual(view["matches"], [{"line": 6, "token_start": 0, "token_end": 2}])
        self.assertEqual(b.original_view("lu2-iri-mu")["matches"], [])
        self.assertEqual(b.anchor(6, 0, 2), b.anchors(view["matches"]))
        self.assertEqual(b.literal([b.anchor(6, 1, 2, 0, 10)]), "lu2-iri-mu")
        with self.assertRaises(ValueError):
            b.anchor(6, 1, 2, 0, 13)
        with self.assertRaises(TypeError):
            RecordBuilder("P999999", SOURCE.decode())

    def test_operand_order_and_isolated_build(self):
        b = example()
        result = b.build()
        measure = result["entries"][0]["measurements"][0]
        self.assertEqual(measure["adopted"]["components"], {"count": "9"})
        self.assertEqual([(t["op"], t["number"]) for t in measure["expression"]["terms"]],
                         [("add", "10"), ("subtract", "1")])
        self.assertEqual(b.quantity_preflight()["embedded_operator_terms"], [])
        measure["adopted"]["components"]["count"] = "11"
        self.assertTrue(b.validate()["valid"])
        local_index(b.record)[measure["id"]]["adopted"]["components"]["count"] = "11"
        with self.assertRaises(ValueError):
            b.build()

    def test_embedded_subtraction_is_reviewable_even_when_net_is_correct(self):
        b = example()
        measure = b.record["entries"][0]["measurements"][0]
        term = b.term([b.anchor(5, 0, 3)], "count")
        measure["expression"]["terms"] = [term]
        finding, = b.quantity_preflight()["embedded_operator_terms"]
        self.assertEqual(finding["decoded_number"], "9")
        self.assertEqual(finding["status"], "embedded_operator_review_required")
        self.assertEqual(measure["expression"]["terms"], [term])
        with self.assertRaisesRegex(ValueError, "separate operands"):
            b.build()

    def test_withheld_amount_preserves_standard_and_requires_qualification(self):
        original = b"&P999999 = Example\n@tablet\n1. x sze gur lugal\n"
        b = RecordBuilder("P999999", original, document_type="account")
        part = b.add("parts", {"kind": "tablet", "parent_id": None,
                               "line_ranges": [{"start": 2, "end": 4}]})
        line, number = b.anchor(3, 0, 4), b.anchor(3, 0, 1)
        item = b.item("barley", [b.anchor(3, 1, 2)])
        terms = [b.term([number], "gur")]
        with self.assertRaises(ValueError):
            b.quantity(item, terms, [line], rule="native_vector", dimension="capacity", adopt=True)
        entry = b.quantity_panel(part, "detail", [line], [
            {"type_id": "barley", "designation": item["designation"], "terms": terms,
             "evidence": [line], "rule": "native_vector", "dimension": "capacity",
             "adopt": False, "native_standard": b.native_standard([b.anchor(3, 2, 4)])}
        ])
        b.coverage("complete")
        self.assertFalse(b.validate()["valid"])
        measure = local_index(b.record)[entry]["measurements"][0]
        q = b.qualify([{"record_id": measure["id"], "field": "/adopted"}], "unresolved",
                      ["meaning"], "The coefficient is lost.", [number], null_reason="unreadable")
        result = b.build()
        self.assertEqual(result["document"]["important_uncertainty"], [q])
        self.assertIsNone(measure["adopted"])
        self.assertEqual(result["relations"][0]["subject_id"], entry)
        self.assertEqual(result["relations"][0]["value"]["native_term"], "gur lugal")

    def test_exact_comparison_witness(self):
        b = example()
        other = b"&P999998 = Parallel\n1. udu\n"
        view = original_view("P999998", other, "udu")
        with self.assertRaises(ValueError):
            b.supporting_anchor("P999998", view["source_version"], view["matches"],
                                original=other + b"\n")
        external = b.supporting_anchor("P999998", view["source_version"], view["matches"],
                                       original=other)
        b.qualify([{"record_id": "item1", "field": "/type_id"}], "well_supported",
                  ["evidence_dependence"], "The parallel writes the same designation.",
                  [b.anchor(5, 3, 4)], supporting_evidence_refs=[external])
        record = b.build()
        editor = RecordBuilder._for_edit(record, SOURCE, namespace="later")
        repeated = editor.supporting_anchor("P999998", view["source_version"], view["matches"],
                                            original=other)
        self.assertEqual(repeated, external)
        self.assertEqual(editor.build(), b.build())

    def test_comparison_header_mismatch_rejected_before_edit(self):
        b = example()
        other = b"&P999998 = Parallel\n1. udu\n"
        view = original_view("P999997", other, "udu")
        with self.assertRaisesRegex(ValueError, "header mismatch"):
            b.supporting_anchor("P999997", view["source_version"], view["matches"], original=other)
        self.assertNotIn("supporting_sources", b.record)

    def test_successor_requires_exact_predecessor_bytes(self):
        b = example()
        b.record["document"].update(revision=2, supersedes={
            "source_id": "P999999", "revision": 1, "sha256": "0" * 64, "bytes": 1
        })
        with self.assertRaises(ValueError):
            b.build()
        with self.assertRaises(ValueError):
            b.build(predecessor=b"x")
