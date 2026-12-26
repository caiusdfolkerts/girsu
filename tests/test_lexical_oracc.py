"""Small in-memory ORACC fixtures, plus an opt-in real export integration test."""
import io
import json
import os
import sqlite3
import unittest
from zipfile import ZipFile

from lexical.oracc import PROJECT, Analysis, Hit, Lexicon, OraccArchive, parse_text


def header(**kwargs):
    return {"project": PROJECT, "UTC-timestamp": "2022-12-07T12:00:00", **kwargs}


def lemma(uid, ref, form, **fields):
    return {"node": "l", "id": uid, "ref": ref, "frag": form,
            "f": {"form": form, "lang": "sux", "gdl": [{"v": form}], **fields}}


def line(ref="P1.3", label="o 1"):
    return {"node": "d", "type": "line-start", "ref": ref, "label": label, "n": "1"}


def entry(eid, cf, gw, meaning, form, pos="N"):
    return {"id": eid, "cf": cf, "gw": gw, "pos": pos, "headword": f"{cf}[{gw}]{pos}",
            "forms": [{"id": eid + ".0", "n": form}],
            "senses": [{"id": eid + ".1", "n": f"{cf}[{gw}//{meaning}]{pos}'{pos}",
                        "mng": meaning, "pos": pos, "forms": [{"ref": eid + ".0"}]}]}


def archive(nodes, sux, qpn=()):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr(PROJECT + "/corpusjson/P1.json", json.dumps(header(textid="P1", cdl=nodes)))
        z.writestr(PROJECT + "/catalogue.json", json.dumps(header(members={"P1": {"id_text": "P1"}}, summaries={"P1": "summary"})))
        for lang, entries in [("sux", sux), ("qpn", qpn)]:
            data = header(lang=lang, entries=entries, instances={"r": ["P1.3.1"]})
            z.writestr(f"{PROJECT}/gloss-{lang}.json", json.dumps(data))
    return OraccArchive(buf)


class OraccTests(unittest.TestCase):
    def test_preserve_location_editorial_and_nonlemma(self):
        amount = lemma("l0", "P1.3.1", "1(diš)", pos="n")
        word = lemma("l1", "P1.3.2", "siki-bi", cf="siki", gw="hair", sense="wool",
                     norm0="siki,bi", base="siki", pos="N", epos="N", morph="~,bi")
        word.update(frag="siki#-bi", props=[{"name": "discourse", "value": "body"}])
        nodes = [{"node": "c", "cdl": [line(), amount, word, line("P1.10", "r 1")]}]
        with archive(nodes, []) as source:
            self.assertEqual(source.text_ids, {"P1"})
            self.assertEqual(source.catalogue, {"P1": {"id_text": "P1"}})
            self.assertIs(source.catalogue, source.catalogue)
            self.assertEqual(source.catalogue_metadata, header())
            self.assertIsNone(source.text("P2"))
            text = source.text("P1")
        self.assertEqual([x.label for x in text.lines], ["o 1", "r 1"])
        self.assertEqual(text.lines[1].words, ())
        self.assertEqual(text.metadata["UTC-timestamp"], header()["UTC-timestamp"])
        number, wool = text.words
        self.assertEqual(number.analyses[0].pos, "n")
        self.assertEqual((wool.form, wool.frag), ("siki-bi", "siki#-bi"))
        a, = wool.analyses
        self.assertEqual((a.norm0, a.morph, a.raw), ("siki,bi", "~,bi", word))

    def test_cof_shared_ref_and_psu_link_targets(self):
        head = lemma("h", "P1.3.1", "X", cf="a", gw="one", sense="first", pos="N", epos="N")
        head.update({"cof-tails": "t", "sig": "head&&tail"})
        tail = lemma("t", "P1.3.1", "X", cf="b", gw="two", sense="second", pos="N", epos="N")
        tail.update({"cof-head": "h", "tail-sig": "tail"})
        phrase = {"id": "p", "xlink_role": "psu", "xlink_title": "b c[act//to act]V'V",
                  "sig": "{X Y = ...}", "links": [{"xlink_href": "#t"}, {"xlink_href": "#y"}]}
        nodes = [line(), head, tail, line("P1.4", "o 2"), lemma("y", "P1.4.1", "Y"),
                 {"linkbase": [phrase]}]
        entries = [entry("e1", "a", "one", "first", "X"), entry("e2", "b", "two", "second", "X"),
                   entry("e3", "b c", "act", "to act", "X Y", "V")]
        for e in entries[:2]:
            e["senses"][0]["sigs"] = [{"sig": "head&&tail"}]
        with archive(nodes, entries) as source:
            text = source.text("P1")
            lex = source.lexicon(str)
        self.assertEqual(len(text.words), 2)
        cof, psu = text.compounds
        self.assertEqual((cof.kind, cof.member_ids), ("cof", ("h", "t")))
        self.assertEqual((psu.kind, psu.member_ids, psu.raw), ("psu", ("t", "y"), phrase))
        self.assertFalse(lex.for_compound(cof))
        self.assertEqual(lex.for_compound(psu), (Hit("sux:e3", "sux:e3.1", "sux:e3.0"),))
        first, second = text.words[0].analyses
        self.assertEqual(second.sig, "tail")
        self.assertEqual([lex.for_analysis(x)[0].entry_id for x in (first, second)],
                         ["sux:e1", "sux:e2"])
        self.assertEqual(len(lex.for_form("X")), 2)
        with self.assertRaisesRegex(ValueError, "dangling"):
            parse_text(header(textid="P1", cdl=[line(), head]))

    def test_candidate_scope_language_namespaces_and_source_roundtrip(self):
        field = entry("e", "a", "field", "plot", "GAN₂")
        field["forms"].append({"id": "e.2", "n": "other"})
        field["senses"].append({"id": "e.3", "n": "a[field//other]N'N", "forms": [{"ref": "e.2"}]})
        field["oid"] = "o123"
        field["senses"][0]["oid"] = "o456"
        name = entry("e", "A", "1", "1", "GAN₂", "PN")
        with archive([], [field], [name]) as source:
            lex = source.lexicon(lambda x: x.replace("₂", "2"))
        self.assertEqual(lex.for_form("GAN2"), (Hit("sux:e", "sux:e.1", "sux:e.0"),
                                                Hit("qpn:e", "qpn:e.1", "qpn:e.0")))
        self.assertEqual(lex.for_form("other"), (Hit("sux:e", "sux:e.3", "sux:e.2"),))
        self.assertFalse(lex.for_form("gan2"))
        a = lemma("l", "P1.3.1", "GAN₂", pos="n")
        self.assertFalse(lex.for_analysis(Analysis.from_node(a)))
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN")
        lex.write(db)
        self.assertTrue(db.in_transaction)
        self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
        row = db.execute("SELECT e.raw_json, e.oid, s.oid FROM lex_entry e "
                         "JOIN lex_sense s USING(entry_id) WHERE s.sense_id='sux:e.1'").fetchone()
        self.assertEqual((json.loads(row[0]), *row[1:]), (field, "o123", "o456"))

    def test_alternate_form_and_partial_links(self):
        give = entry("e", "šum", "give", "to give", "ba-šum₂", "V/t")
        node = lemma("l", "P1.3.1", "ba-sum", aform="ba-šum₂", pos="V/t", epos="V/t",
                     cf="šum", gw="give", sense="to give")
        node["exosig"] = "external"
        with archive([], [give]) as source:
            lex = source.lexicon(str)
        a = Analysis.from_node(node)
        self.assertEqual(a.sig, "external")
        self.assertEqual(lex.for_analysis(a), (Hit("sux:e", "sux:e.1", "sux:e.0"),))
        del node["f"]["aform"]
        self.assertEqual(lex.for_analysis(Analysis.from_node(node)), (Hit("sux:e", "sux:e.1", None),))
        node["f"]["sense"] = "different"
        self.assertEqual(lex.for_analysis(Analysis.from_node(node)), (Hit("sux:e", None, None),))

    def test_signature_disambiguator_and_missing_dictionary(self):
        full = r"ab-ka\k"
        name = entry("p", "Ab", "0", "0", full, "PN")
        node = lemma("l", "P1.3.1", "ab-ka", cf="Ab", gw="0", pos="PN", sense="0", epos="PN")
        node["exosig"] = f"@{PROJECT}%sux:{full}=Ab[0//0]PN'PN$Ab/ab#~"
        with archive([], [], [name]) as source:
            lex = source.lexicon(str)
        self.assertEqual(lex.for_analysis(Analysis.from_node(node))[0].form_id, "qpn:p.0")
        self.assertFalse(lex.for_form("ab-ka"))
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        Lexicon().write(db)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM lex_entry").fetchone()[0], 0)

    def test_missing_line_duplicate_ids_and_duplicate_line_refs(self):
        node = lemma("l", "P1.3.1", "X")
        with self.assertRaisesRegex(ValueError, "outside"):
            parse_text(header(textid="P1", cdl=[node]))
        with self.assertRaisesRegex(ValueError, "duplicate lemma"):
            parse_text(header(textid="P1", cdl=[line(), node, node]))
        text = parse_text(header(textid="P1", cdl=[line(), node, line()]))
        self.assertEqual(len(text.lines), 2)
        self.assertEqual(len(text.words), 1)

    def test_stream_boundary_and_validation(self):
        large = entry("e", "a", "one", "first", "X")
        large["padding"] = "x" * (1 << 20)
        with archive([], [large, entry("f", "b", "two", "second", "Y")]) as source:
            self.assertEqual(len(source.lexicon(str).for_form("Y")), 1)
        stream = io.BytesIO(json.dumps(header(lang="sux", entries=[])).encode())
        with self.assertRaisesRegex(ValueError, "identity"):
            Lexicon().load(stream, "qpn", str)

    @unittest.skipUnless(os.getenv("GIRSU_ORACC_ZIP"), "set GIRSU_ORACC_ZIP for real export")
    def test_ur3_archive(self):
        with OraccArchive(os.environ["GIRSU_ORACC_ZIP"]) as source:
            lex = source.lexicon(str)
            self.assertEqual(lex.for_form("siki-gi")[0].entry_id, "sux:o0037927")
            self.assertEqual(lex.for_form("siki-bi")[0].entry_id, "sux:o0037901")
            self.assertGreater(len(lex.for_form("GAN₂")), 1)
            text = source.text("P330548")
            cof = next(c for c in text.compounds if c.kind == "cof")
            members = [a for w in text.words for a in w.analyses if a.id in cof.member_ids]
            self.assertEqual(len({lex.for_analysis(a)[0].entry_id for a in members}), 2)
            psu = next(c for c in source.text("P379198").compounds if c.kind == "psu")
            self.assertEqual(lex.for_compound(psu)[0].entry_id, "sux:o0039669")
