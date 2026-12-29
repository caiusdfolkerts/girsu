"""Small synthetic fixtures for the 2014 British Museum crosswalk."""
import gzip
from pathlib import Path
import tempfile
import unittest

from enrichment.acquire import bm, bm_components, bm_rdf
from enrichment.reconcile import Cautions


class MuseumTest(unittest.TestCase):
    def test_denial_is_not_a_positive_case_reference(self):
        table = dict(PX_physical_description=["Not the case of 13000.", "Not case of 13000."])
        self.assertEqual(bm.citations(table, {"13000": {"P000001"}}, "P000002"), ([], []))

    def test_case_of_number_and_spaced_join_suffix(self):
        statements = bm_components.statements
        self.assertEqual(list(statements("Case of 13949; joined +13976a.")),
                         [("case_of", "13949"), ("joined_to","13976a")])
        self.assertEqual(list(statements("Joined to 13949 a.")), [("joined_to","13949 a")])
        self.assertEqual(list(statements("Joined to13655")), [("joined_to","13655")])
        self.assertEqual(list(statements("Joined to 29864+29896.")),
                         [("joined_to","29864"), ("joined_to","29896")])
        self.assertEqual(list(statements("Unopened case, possibly from Girsu.")), [])

    def test_denial_and_cast_comparison_do_not_assign_parts(self):
        examples = [
            ("28712,a", "not case of tablet 28712", "28712", "rejected_envelope"),
            ("24488", "cast from a mould of an Ur III tablet: silver = 24487", "24487", "cast_comparison")]
        for mark, text, target, kind in examples:
            with self.subTest(mark=mark):
                p, q = "P000001", "P000002"
                table = {"W1": dict(bigno=[mark], PX_physical_description=[text])}
                numbers = {bm.inventory(mark): {p}, target: {q}}
                owners = {"W1": {p}}
                self.assertEqual(list(bm_components.statements(text)), [(kind, target)])
                row, = bm_components.records(table, (numbers, owners, {}, set()), {}, {})
                rel, = row["relations"]
                self.assertEqual((row["source_id"], rel["kind"], rel["target"]), (p, kind, q))
                self.assertFalse(rel["identity_merge"])
                self.assertNotIn("object", row)
                self.assertNotIn("identifiers", row)
                self.assertEqual(list(bm_components.records(table, (numbers, {}, {}, set()), {}, {})), [])
                numbers[target].add("P000003")
                self.assertEqual(list(bm_components.records(table, (numbers, owners, {}, set()), {}, {})), [])
        self.assertEqual(list(bm_components.statements(
            "cast from a mould of an Ur III tablet. Other number = 24487")), [])

    def test_case_needs_inventory_and_cross_reference(self):
        def result(mark="14861,a", description="Case of 14861. Sealed.", providers=True):
            table = dict(bigno=[mark], regno=["1896,0408.56.a"], PX_physical_description=[description])
            registrations = {("P100306","W_1896-0408-56-a"): {"bdtns"}} if providers else {}
            links = ({"14861":{"P100306"}}, {}, registrations, set())
            from collections import defaultdict
            return list(bm_components.records({"WCT66096":table},
                (defaultdict(set,links[0]),defaultdict(set),*links[2:]),{},{}))
        part, = result()
        self.assertEqual(part["object"]["museum_no"], "14861,a")
        self.assertEqual(part["details"]["scope"], "component")
        self.assertEqual(part["status"], "confirmed")
        self.assertEqual(result(description="Unopened tablet case."), [])
        unsupported, = result(providers=False)
        self.assertEqual(unsupported["issues"][0]["kind"], "bm_case_unassigned")
        self.assertNotIn("identifiers", unsupported)
        self.assertEqual(unsupported["relations"][0]["target"], "BM 14861,a")
        disputed, = result(mark="14862,a")
        self.assertEqual(disputed["status"], "candidate")
        self.assertNotIn("identifiers", disputed)
        self.assertNotIn("object", disputed)
        caution = Cautions()
        row = dict(source="bm", source_id="P100306", status="confirmed", issues=[
            dict(kind="bm_link_inventory_conflict", value="W_1896-0408-56-a")])
        item = dict(scheme="bm", value="W_1896-0408-56-a")
        caution.register(row)
        self.assertEqual(caution.identifier(row,item)[1:], ("candidate","record"))
        caution.register(part)
        self.assertEqual(caution.identifier(row,item)[1:], ("confirmed","component"))

    def test_two_join_witnesses_on_one_record(self):
        from collections import defaultdict
        pid = "P116713"
        tables = {
            "W1": dict(bigno=["13949,a"], PX_physical_description=["Joined +13976a."]),
            "W2": dict(bigno=["13976,a"], PX_physical_description=["Joined to 13949 a."],
                       regno=["1896,0402.76.a"]),
        }
        links = (defaultdict(set, {"13949a":{pid}}), defaultdict(set, {"W1":{pid}}),
                 {(pid,"W_1896-0402-76-a"): {"bdtns"}}, set())
        rows = list(bm_components.records(tables, links, {}, {}))
        self.assertEqual(len(rows), 2)
        self.assertEqual({r["relations"][0]["source_object"] for r in rows}, {"W1","W2"})
        self.assertEqual([r["object"]["museum_no"] for r in rows if "object" in r], ["13976,a"])

    def test_compound_needs_two_matching_numbers_and_the_bm_link(self):
        source = dict(source_id="P104940", status="confirmed",
                      object=dict(museum_no="BM 012545 + BM 012561 + 3 unnumb. frg.",
                                  accession_no="1895,1214.157 + 1895,1214.173 + 1881,0701.xxx"),
                      identifiers=[dict(scheme="bdtns", value="022804")])
        known = {"12545":{"P104940"}}
        listed = list(bm_components.listed_components([source], known))
        tables = {
            "WCT72311": dict(bigno=["12561"], regno=["1895,1214.173"],
                             PX_physical_description=["Same seal as on 12563."]),
            "WCT173381": dict(bigno=["12563"], PX_physical_description=["Same seal as on 12561."]),
        }
        links = (known, {}, {}, set())
        self.assertFalse(list(bm_components.additional(tables, links, {}, {}, listed)))
        links[2]["P104940","W_1895-1214-173"] = {"bdtns"}
        part, = bm_components.additional(tables, links, {}, {}, listed)
        self.assertNotIn("case_link", part["details"])
        self.assertEqual(part["details"]["scope"], "component")
        edge, = part["relations"]
        self.assertEqual((edge["kind"],edge["target"]), ("same_seal_report","BM 12563"))
        self.assertFalse(edge["identity_merge"])
        del tables["WCT173381"]
        self.assertFalse(list(bm_components.shared_seals(tables, "WCT72311")))
        known["12561"] = {"P100000"}
        self.assertFalse(list(bm_components.listed_components([source], known)))

    def test_case_warning_is_scoped_to_the_actual_pair(self):
        caution = Cautions()
        row = dict(source="bm", source_id="P107104", status="confirmed",
                   identifiers=[dict(scheme="bm_rdf", value="WCT60256")])
        caution.register(dict(row, issues=[dict(kind="bm_case_number_difference",
            object="WCT60256", target="P202334")]))
        self.assertEqual(caution.relation(row,dict(kind="case_of",target="P202334")), "candidate")
        self.assertEqual(caution.relation(row,dict(kind="joined_to",target="P202334")), "confirmed")
        self.assertEqual(caution.relation(row,dict(kind="case_of",target="P202333")), "confirmed")

    def test_rdf_block_boundary_and_qualified_label(self):
        obj = bm_rdf.OBJECT + "WCT5"
        raw = (
            f'<{obj}/bigno> <http://www.w3.org/2000/01/rdf-schema#label> "55,a" <{obj}/graph> .\n'
            f'<{obj}> <http://collection.britishmuseum.org/id/ontology/PX_display_wrap> '
            f'"Found (in) :: A :: ?" <{obj}/graph> .\n'
        ).encode()
        blocks = [bytes(1530), bytes(6) + raw[:5], raw[5:103], raw[103:]]
        self.assertEqual(b"".join(bm_rdf.lines(blocks)), raw)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mini.gz"
            path.write_bytes(gzip.compress(raw))
            self.assertEqual(list(bm_rdf.identifiers(path)), [("WCT5","bigno","55,a")])
            self.assertEqual(bm_rdf.values(path, {b"WCT5"})["WCT5"]["Found (in)"], ["A :: ?"])

    def test_case_distinguished(self):
        link = "W_1896-0408-56-a"
        row = ("P100306", "BM 014861", ["14861"], [link])
        table = {
            "A":{"bigno":["14861"],"regno":["1896,0408.56"]},
            "B":{"bigno":["14861,a"],"regno":["1896,0408.56.a"],
                 "PX_physical_description":["Case of 14861."]},
        }
        records = list(bm.reconcile(row, {"14861":{"A"}}, {link:{"B"}}, table))
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["object"]["museum_no"], "14861")
        self.assertEqual(record["issues"][0]["category"], "explicit_case_of")
        self.assertEqual(record["issues"][0]["value"], link)
        self.assertNotIn(link, record["url"])

    def test_prefix_and_suffix_never_dropped(self):
        self.assertIsNone(bm.inventory("E29815"))
        self.assertEqual(bm.inventory("029815,A"), "29815a")
        self.assertNotEqual(bm.inventory("029815,A"), bm.inventory("29815"))
        self.assertIsNone(bm.locator(""))
        link = "W_1888-1013-20"
        row = ("P207450","BM 029815",["29815"],[link])
        t = {"B":{"bigno":["E29815"],"regno":["1888,1013.20"]}}
        rec = next(bm.reconcile(row, {}, {link:{"B"}}, t))
        self.assertEqual(rec["status"], "candidate")
        self.assertEqual(rec["issues"][0]["category"], "nonmatching_prefix")

    def test_compound_inventory(self):
        row = ("P000001","BM 000123 + BM 000456",["123","456"],[])
        t = {"A":{"bigno":["123"]},"B":{"bigno":["456"]}}
        records = list(bm.reconcile(row, {"123":{"A"},"456":{"B"}}, {}, t))
        self.assertEqual(len(records), 2)
        self.assertTrue(all(x["details"]["scope"]=="component" for x in records))

    def test_uncertainty_and_no_prose(self):
        row = ("P000001","BM 000123 ?",["123"],[])
        t = {"A":{"bigno":["123"],"PX_condition":["Fair; friable?; other words."],
                  "PX_physical_description":["some text about messengers"]}}
        rec = next(bm.reconcile(row, {"123":{"A"}}, {}, t))
        self.assertEqual(rec["status"],"candidate")
        self.assertEqual(rec["details"]["description_terms"]["PX_condition"],["friable?"])
        self.assertNotIn("other words", str(rec))
        self.assertNotIn("some text", str(rec))

    def test_explicit_citations(self):
        refs, rels = bm.citations(
            {"PX_physical_description": [
                "Duplicate of 12345. Near duplicate of 12346. Joined to 12347+12348.",
                "Cast from a mould of the same Ur III tablet as 12349."]},
            {"12345":{"P000002"},"12346":{"P000003"},"12347":{"P000004"},
             "12348":{"P000005","P000006"},"12349":{"P000001"}}, "P000001")
        self.assertCountEqual([e["kind"] for e in rels],["duplicate","near_duplicate","joined_to"])
        self.assertCountEqual([e["museum_no"] for e in refs],["12348","12349"])

    def test_description_counts(self):
        t = {"PX_physical_description": [
            "Tablet with four and six and one lines of inscription; 4 col. Seal: undeciphered.",
            "Fragment with about five lines of inscription."]}
        self.assertEqual(bm.physical_metadata(t),
                         {"line_count_groups":[[4,6,1]],"column_counts":[4],"seal_label_present":True})

    def test_classification_flags(self):
        self.assertEqual({"bm_cast","bm_forgery"},
                         {i["kind"] for i in bm.museum_flags({"Object type":["cast","forgery"]})})
        self.assertEqual("bm_possible_forgery",
                         bm.museum_flags({"PX_physical_description":["Forgery?"]})[0]["kind"])

    def test_ambiguous_numbers(self):
        row = ("P000001","BM 025096",["25096"],[],"tablet")
        data = {"A":{"bigno":["25096"],"Object type":["figure"]},
                "B":{"bigno":["25096"],"Object type":["tablet"]}}
        recs = list(bm.reconcile(row,{"25096":{"A","B"}},{},data))
        self.assertEqual(len(recs),1)
        self.assertEqual(recs[0]["identifiers"][0]["value"],"B")
        self.assertEqual(recs[0]["status"],"confirmed")

    def test_exact_accession_for_envelope_only(self):
        link = "W_1895-1017-1033-a"
        key = "WCT59924"
        record = {"bigno":["20993,a"], "regno":["1895,1017.1033.a"],
                  "PX_physical_description":["Case unopened."]}
        tables = {key:record}
        by_reg = {link:{key}}
        for value, expected in (("1895-10-17, 1033a","confirmed"),
                                ("1895-10-17, 1033","candidate"),
                                ("1895-10-17, 1033a ?","candidate")):
            row = ("P131114","BM 020993",["20993"],[link],"tablet & envelope",value)
            rec = next(bm.reconcile(row,{},by_reg,tables))
            bm.contextualize(rec,row,{},by_reg,tables,{})
            self.assertEqual(rec["status"],expected)
            self.assertEqual(rec["details"]["scope"],"component")
            self.assertEqual(rec["issues"][0]["kind"],"bm_link_inventory_conflict")
            self.assertEqual(rec["object"]["museum_no"],"20993,a")
        # A registration by itself does not establish a case relationship.
        del record["PX_physical_description"]
        row = (*row[:5],"1895-10-17, 1033a")
        rec = next(bm.reconcile(row,{},by_reg,tables))
        bm.contextualize(rec,row,{},by_reg,tables,{})
        self.assertEqual(rec["status"],"candidate")

    def test_cbt_pages(self):
        from enrichment.acquire import bm_catalogues as books
        text = "95-10-17\n684   20644   Ur III\n1033a 20993a Ur III"
        hits = dict(books.entries(2, 192, text))
        self.assertEqual(hits["20644"],(2,192,"1895,1017.684",False))
        self.assertEqual(hits["20993a"][2],"1895,1017.1033.a")
        self.assertNotIn("20993",hits)
        self.assertFalse(list(books.entries(2, 288, text)))
        self.assertEqual(dict(books.entries(1,90,"13073. Complete case, with tablet, unopened"))["13073"],
                         (1,90,None,True))
        book = {"20644":{hits["20644"]}}
        row = ("P131264","BM 020644",["20644"],[],"tablet","1895-10-17, 0684")
        rec = next(bm.reconcile(row,{}, {}, {}))
        books.printed_only(rec,row,book)
        self.assertEqual(rec["status"],"confirmed")
        self.assertTrue(rec["url"].endswith("#page=192"))
        self.assertIsNone(books.locate(book,"20644","1895,1017.685"))

    def test_reverse_component_requires_exact_registration(self):
        link = "W_1901-0415-43"
        key = "WCTcase"
        by_reg = {link:{key}}
        tables = {key:{"bigno":["93566"],"regno":["1901,0415.43"],
                       "Object type":["tablet","tablet case"]}}
        for value, expected in (("1901-04-15, 0043","confirmed"),
                                ("1901-04-15, nn","candidate")):
            row = ("P374454","BM 093566A",["93566a"],[link],"tablet & envelope",value)
            rec = next(bm.reconcile(row,{},by_reg,tables))
            bm.contextualize(rec,row,{},by_reg,tables,{})
            self.assertEqual(rec["status"],expected)
            self.assertEqual(rec["object"]["museum_no"],"93566")
