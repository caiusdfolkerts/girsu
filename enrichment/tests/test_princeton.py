from unittest import TestCase

from enrichment.acquire.princeton import HOST, SERIES, nodes, reconcile
from enrichment.verify import check_id


def item(title, identifier="C0848_c000000038"):
    return {"text": '<span class="text">' + title + ', dates not examined</span>',
            "id": identifier, "a_attr": {"href": "/catalog/" + identifier},
            "li_attr": {"data-online-content": False}}


def series(title, identifier="C0848_c000000038"):
    return [{"series": SERIES}, *nodes([item(title, identifier)])]


class PrincetonTests(TestCase):
    def test_exact_nodes_only(self):
        for label in ["Ex 549-550", "Ex 299a", "no number", "Scheide MC91 (=1114)", "Ex 179?"]:
            self.assertFalse(list(nodes([item(label)])))
        self.assertEqual(list(nodes([item("Ex 930.")]))[0]["number"], "930")

    def test_id_and_route_must_agree(self):
        data = item("Ex 179")
        wrong = HOST + "/catalog/C0848_c000000039"
        with self.assertRaises(ValueError):
            list(nodes([{**data, "a_attr":{"href": "/catalog/C0848_c000000039"}}]))
        with self.assertRaises(ValueError):
            check_id("P130356", "princeton", data["id"], wrong, "confirmed")

    def test_repeated_mark_is_a_candidate(self):
        entry = ("P130356", "PUL Ex 0179", "179")
        rows = list(reconcile([entry, ("P000001", "PUL Ex 179", "179")], set(), series("Ex 179"), False))
        self.assertEqual([r["status"] for r in rows], ["candidate", "candidate"])

    def test_disputed_mark_does_not_override_inventory_review(self):
        row, = reconcile([("P362379", "PUL Ex 0930", "930")], {"P362379"},
                         series("Ex 930.", "C0848_c000000731"), False)
        self.assertEqual(row["status"], "candidate")

    def test_no_number_never_uses_an_anonymous_node(self):
        holdings = [("P130354", "PUL Ex —", None), ("P518038", "PUL Ex —", None)]
        a, b = reconcile(holdings, set(), series("Ex 182", "C0848_c000000041"), True)
        self.assertEqual(a["status"], "candidate")
        self.assertEqual(b["status"], "unresolved")
        self.assertNotIn("identifiers", b)
        self.assertEqual(b["scope"], "collection")
        self.assertTrue(all(r["status"] == "unresolved" for r in
                            reconcile(holdings, set(), series("Ex 183"), False)))
