from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from maintenance import fig_lengths
from maintenance.author import RecordBuilder
from maintenance.validator import local_index


class FigLengthTests(TestCase):
    def setUp(self):
        self.raw = b"&P999998 = Test\n1. 4(disz) {gesz}pesz3 6(disz) kusz3\n"
        b = RecordBuilder("P999998", self.raw, document_type="account")
        full = b.anchor(2, 0, 4)
        item = b.item("wooden_object", [b.anchor(2, 1, 2)])
        x = b.term([b.anchor(2, 0, 1)], "count")
        y = b.term([b.anchor(2, 2, 3)], "atf:kusz3", unit_evidence=[b.anchor(2, 3, 4)])
        count = b.quantity(item, [x], [full], rule="entity_count", dimension="count", adopt=True)
        size = b.quantity(item, [y], [full], rule="native_vector", dimension="length",
                          geometric_axis="length", adopt=True)
        self.r = r = b.record
        r["entries"].append(dict(id="e", kind="detail", items=[item], evidence=[full],
                                 measurements=[count, size], part_id="tablet"))
        q = b.qualify([dict(record_id=item["id"], field="/type_id"),
                       dict(record_id=size["id"], field="/adopted")], "well_supported",
                      ["meaning", "permitted_use"], "The piece has a length.", [full])
        peer = b"&P999997 = Peer\n1. 1(disz) gesztin had2\n2. 5(disz) {gesz}pesz3 6(disz) kusz3\n"
        ver = RecordBuilder("P999997", peer).record["document"]["source_version"]
        spans = [dict(line=2, token_start=0, token_end=3), dict(line=3, token_start=0, token_end=4)]
        self.sources = {("P999997", ver["sha256"]): peer}
        self.step = dict(item=item["id"], count=count["id"], length=size["id"], claim=q,
                         line=2, words="4(disz) {gesz}pesz3 6(disz) kusz3".split(),
                         context=[full], notes={}, quantity="The length is independent.",
                         material="The material is open.",
                         parallel=["P999997", ver, spans,
                                   "1(disz) gesztin had2\n5(disz) {gesz}pesz3 6(disz) kusz3"])
        self.pin()

    def pin(self):
        self.step["pin"] = fig_lengths.binding(self.r, local_index(self.r), self.step)

    def apply(self):
        with patch.object(fig_lengths, "_sources", return_value=self.sources):
            return fig_lengths.repair(self.r, [self.step], self.raw)[0]

    def reject(self):
        old = deepcopy(self.r)
        with self.assertRaises(ValueError):
            self.apply()
        self.assertEqual(self.r, old)

    def check_hold(self):
        old = deepcopy(self.r["entries"])
        result = self.apply()
        old[0]["items"][0]["type_id"] = None
        self.assertEqual(self.r["entries"], old)
        index = local_index(self.r)
        q = index[result["hold"]]
        self.assertEqual(q["null_reason"], "unresolved")
        self.assertFalse(q["alternatives"]["exhaustive"])
        self.assertEqual([opt["assignments"][0]["value"] for opt in q["alternatives"]["options"]],
                         ["unclassified", "wooden_object"])
        self.assertEqual(index[result["quantity"]]["support"], "well_supported")
        self.reject()

    def test_separate_material_from_length(self):
        self.check_hold()

    def test_old_class_only(self):
        self.r["qualifications"][0]["targets"].pop()
        self.pin()
        self.check_hold()

    def test_no_rate_or_modified_count(self):
        count, size = self.r["entries"][0]["measurements"]
        size["function"] = "rate"
        self.pin()
        self.reject()
        size["function"] = "amount"
        count["adopted"]["components"]["count"] = "24"
        self.pin()
        self.reject()

    def test_stale_basis_and_comparison(self):
        self.r["reasoning"][0]["text"] = "Other basis."
        self.reject()
        self.step["parallel"][-1] += " changed"
        self.pin()
        self.reject()

    def test_no_independent_material_descriptor(self):
        self.r["entries"][0]["items"][0]["attributes"] = {"material": {"value": "atf:gesz"}}
        self.pin()
        self.reject()
