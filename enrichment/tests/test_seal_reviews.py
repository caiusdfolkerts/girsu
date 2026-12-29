"""Controls for seal sections, event endpoints and project-specific assignments."""
import unittest

from enrichment.acquire import cdli, oracc
from enrichment.acquire.seal_reviews import UR_LAMMA, seal_conflict
from enrichment.acquire.seal_sections import sections
from enrichment.common import ROOT, read


class SealReviewTest(unittest.TestCase):
    def test_archived_events_and_derived_statuses(self):
        events = {n for n, _ in UR_LAMMA.values()} | {726763, 726755, 319275}
        sides, warnings, audit = {}, {}, {}
        for row in read(ROOT / "evidence/cdli.jsonl.gz"):
            p = row["source_id"]
            for link in row.get("relations", ()):
                n = link.get("link_id")
                if n in events:
                    self.assertTrue(link["reciprocal"])
                    self.assertEqual(link["status"], "candidate")
                    sides[n, link["kind"]] = (p, link["target"])
                if p in ("P121768", "P121086") and link["target"] == "P458868":
                    self.assertEqual(link["status"], "confirmed")
            for issue in row.get("issues", ()):
                if issue["kind"] == "cdli_seal_assignment_conflict":
                    warnings[issue["link_id"], p] = issue
        for row in read(ROOT / "evidence/seal_sections.jsonl.gz"):
            for observation in row["details"].get("observations", ()):
                if observation["link_id"] in events:
                    audit[observation["link_id"]] = observation
        for n in events:
            p, q = sides[n, "impression_of"]
            self.assertEqual(sides[n, "impressed_on"], (q, p))
            self.assertEqual(warnings[n, p], warnings[n, q])
            self.assertEqual((audit[n]["target"], audit[n]["status"]), (q, "candidate"))

    def test_columns_stay_with_their_legend(self):
        body = ("@tablet\n@seal 1\n@column 1\n1. a\n @column   2 \n1. b\n"
                "@seal 2\n1. c\n@column 2\n1. d\n@seal 3\n$ illegible\n@envelope\n1. e")
        rows = list(sections(body))
        self.assertEqual([x["atf_lines"] for x, _ in rows], [[2,6], [7,10], [11,12]])
        self.assertEqual([x["numbered_lines"] for x, _ in rows], [2,2,0])
        self.assertEqual([lines for _, lines in rows], [[["a"],["b"]], [["c"],["d"]], []])
        for boundary in ("@columnar", "@surface a", "@reverse", "@object seal"):
            marker, = sections("@seal\n1. a\n" + boundary + "\n1. b")
            self.assertEqual(marker[1], [["a"]])

    def test_review_is_symmetric_and_requires_the_exact_event(self):
        cases = [(p, "P458868", "S006158", n) for p, (n, _) in UR_LAMMA.items()]
        cases += [("P318768", "P458878", "S006168", 319275),
                  ("P204506", "P455746", "S003036", 726763),
                  ("P207675", "P457725", "S005015", 726755)]
        for p, q, symbol, n in cases:
            with self.subTest(p=p):
                edges = {("seals", p, q, symbol, n), ("impressions", q, p, symbol, n)}
                carrier, seal = dict(id=int(p[1:])), dict(id=int(q[1:]))
                link = dict(id=n, seal_no=symbol)
                expected = seal_conflict(p,q,symbol,n)
                for row in (dict(carrier, seals=[dict(link, seal=seal)]),
                            dict(seal, impressions=[dict(link, impression=carrier)])):
                    issues = []
                    (edge,), _ = cdli.connections(row, edges, {p,q}, issues)
                    self.assertEqual((edge["status"], edge["reciprocal"]), ("candidate", True))
                    self.assertEqual(issues, [expected])
                self.assertIsNone(seal_conflict(p,q,symbol,n+1))
                self.assertIsNone(seal_conflict(p,q,"S000001",n))
                self.assertIsNone(seal_conflict("P121768",q,symbol,n))
                self.assertIsNone(seal_conflict(p,"P458429",symbol,n))

    def test_collision_never_uses_row_order_or_the_q_number_alone(self):
        base = dict(id=429780, composite_no="Q000908", artifact_type_comments="composite text")
        wrong = dict(id=610005, composite_no="Q000908", designation="ex. add1510", accession_no="Adra 308")
        def result(targets, ids=(1,1)):
            links = [dict(id=n, composite=x, composite_no=x["composite_no"]) for x,n in zip(targets,ids)]
            issues = []
            edges, _ = cdli.connections(dict(id=406157, composites=links), set(), set(), issues)
            return {r["target"]: r["status"] for r in edges}, issues
        for targets in ((base,wrong), (wrong,base)):
            status, issues = result(targets)
            self.assertEqual(status, {"P429780":"asserted", "P610005":"candidate"})
            self.assertEqual(issues[0]["competing"], ["P429780"])
            self.assertEqual(issues[0]["accession_no"], "Adra 308")
        ambiguous, _ = result([base,dict(base, id=610005)])
        self.assertEqual(set(ambiguous.values()), {"candidate"})
        self.assertFalse(result([base,wrong], ids=(1,2))[1])
        self.assertFalse(result([base,base])[1])

    def test_etcsri_claim_only_affects_the_disputed_exemplar(self):
        q = "Q004342"
        row = dict(id_composite=q, designation="Šulgi", cdli_id_numbers="P318768; P202338",
                   cdli_composite_id="P478011", seal_id="S005078", trans=["en","hun"])
        doc = b'{"project":"etcsri","textid":"Q004342","license":"CC0","cdl":[{"node":"l","f":{"form":"a"}}]}'
        rows = {}
        ids = dict.fromkeys(["P318768","P202338","P478011"])
        oracc.add_composites(rows,ids,"etcsri","2026", {q:row}, lambda _: doc)
        rows["P318768"]["resources"].append(dict(project="epsd2/admin/ur3"))
        oracc.check_seal_exemplars(rows, {"P318768":{("P458878","S006168",319275)},
                                        "P202338":{("P478011","S005078",110865)}})
        links = rows["P318768"]["relations"]
        self.assertEqual([(r["kind"],r["status"]) for r in links], [("listed_exemplar","candidate")])
        self.assertEqual(rows["P318768"]["issues"], rows["P478011"]["issues"])
        self.assertEqual([r.get("status") for r in rows["P318768"]["resources"]],
                         ["candidate","candidate","candidate",None])
        for p in ("P478011","P202338"):
            self.assertFalse(any("status" in r for r in rows[p]["resources"]+rows[p]["relations"]))
        self.assertNotIn("issues", rows["P202338"])
