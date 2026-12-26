"""Read the ORACC ePSD2 Ur III export without changing its spellings or analyses.

CDL 'ref' names a written word. Lemma 'id' names a constituent, and is the
target of phrase links. A compound orthographic form (COF) can have several
lemma IDs at one ref. A phrasal semantic unit (PSU) can cross lines.
"""
from __future__ import annotations

import io
import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Callable
from zipfile import ZipFile

PROJECT = "epsd2/admin/ur3"


@dataclass(frozen=True, slots=True)
class Analysis:
    id: str
    inst: str
    sig: str
    lang: str
    cf: str
    gw: str
    pos: str
    sense: str
    epos: str
    norm0: str
    base: str
    morph: str
    cont: str
    raw: dict

    @classmethod
    def from_node(cls, node: dict) -> Analysis:
        sig = node.get("sig") or node.get("exosig") or node.get("tail-sig", "")
        fields = ("lang", "cf", "gw", "pos", "sense", "epos", "norm0", "base", "morph", "cont")
        return cls(node["id"], node.get("inst", ""), sig,
                   *(node["f"].get(k, "") for k in fields), node)


@dataclass(frozen=True, slots=True)
class Word:
    ref: str
    form: str
    frag: str
    analyses: tuple[Analysis, ...]


@dataclass(frozen=True, slots=True)
class Line:
    ref: str
    label: str
    n: str
    words: tuple[Word, ...]


@dataclass(frozen=True, slots=True)
class Compound:
    id: str
    kind: str
    title: str
    sig: str
    member_ids: tuple[str, ...]
    raw: dict


@dataclass(frozen=True, slots=True)
class Text:
    text_id: str
    metadata: dict
    lines: tuple[Line, ...]
    compounds: tuple[Compound, ...]

    @property
    def words(self) -> tuple[Word, ...]:
        return tuple(w for line in self.lines for w in line.words)


def _nodes(node):
    yield node
    for child in node.get("cdl", ()):
        yield from _nodes(child)


def parse_text(document: dict) -> Text:
    """Traverse in source order. Never derive line numbers from word IDs."""
    lines = []
    compounds = []
    line = None
    groups = {}
    seen = set()

    def end_line():
        if line is None:
            return
        words = []
        for ref, analyses in groups.items():
            first = analyses[0].raw
            words.append(Word(ref, first["f"]["form"], first.get("frag", ""), tuple(analyses)))
        lines.append(Line(line["ref"], line.get("label", ""), line.get("n", ""), tuple(words)))
        groups.clear()

    for node in _nodes(document):
        if node.get("node") == "d" and node["type"] == "line-start":
            end_line()
            line = node
        if node.get("node") == "l":
            if line is None:
                raise ValueError(f"lemma outside a line: {node['id']}")
            analysis = Analysis.from_node(node)
            if analysis.id in seen:
                raise ValueError(f"duplicate lemma: {analysis.id}")
            seen.add(analysis.id)
            groups.setdefault(node["ref"], []).append(analysis)
            if node.get("cof-tails"):
                members = (analysis.id, *node["cof-tails"].split())
                compounds.append(Compound(analysis.id, "cof", analysis.inst,
                                          analysis.sig, members, node))
        for linkset in node.get("linkbase", ()):
            if linkset["xlink_role"] == "psu":
                members = tuple(link["xlink_href"].removeprefix("#") for link in linkset["links"])
                compounds.append(Compound(linkset["id"], "psu", linkset["xlink_title"],
                                          linkset.get("sig", ""), members, linkset))
    end_line()
    for compound in compounds:
        if not seen.issuperset(compound.member_ids):
            raise ValueError(f"dangling {compound.kind} links: {compound.id}")
    metadata = {k: v for k, v in document.items() if k != "cdl"}
    return Text(document["textid"], metadata, tuple(lines), tuple(compounds))


class OraccArchive:
    """The corpus and both matching glossaries come from the same ZIP."""
    def __init__(self, path: str | Path, project=PROJECT):
        self.project = project
        self._zip = ZipFile(path)
        prefix = f"{project}/corpusjson/"
        self.text_ids = frozenset(name[len(prefix):-5] for name in self._zip.namelist()
                                  if name.startswith(prefix) and name.endswith(".json"))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._zip.close()

    @cached_property
    def _catalogue(self) -> dict:
        data = json.loads(self._zip.read(f"{self.project}/catalogue.json"))
        if data["project"] != self.project:
            raise ValueError("unexpected ORACC catalogue project")
        return data

    @property
    def catalogue(self) -> dict:
        return self._catalogue["members"]

    @property
    def catalogue_metadata(self) -> dict:
        return {k: v for k, v in self._catalogue.items() if k not in ("members", "summaries")}

    def text(self, text_id: str) -> Text | None:
        if text_id not in self.text_ids:
            return None
        doc = json.loads(self._zip.read(f"{self.project}/corpusjson/{text_id}.json"))
        if doc["textid"] != text_id or doc["project"] != self.project:
            raise ValueError(f"unexpected ORACC text identity for {text_id}")
        return parse_text(doc)

    def lexicon(self, normalize: Callable[[str], str]) -> Lexicon:
        lexicon = Lexicon(self.project)
        for lang in ("sux", "qpn"):
            with self._zip.open(f"{self.project}/gloss-{lang}.json") as member:
                lexicon.load(member, lang, normalize)
        return lexicon


@dataclass(frozen=True, slots=True)
class Hit:
    """A dictionary link. Missing sense or form means no exact link at that level."""
    entry_id: str
    sense_id: str | None
    form_id: str | None


def _glossary(stream):
    """Yield the ORACC header and individual entries, stopping before instances.

    The large trailing inverted index repeats references to the original CDL.
    Decoding the array one entry at a time avoids a multi-GB json.load().
    """
    reader = io.TextIOWrapper(stream, encoding="utf-8")
    chunk = 1 << 20
    buf = reader.read(chunk)
    match = re.search(r'"entries"\s*:\s*\[', buf)
    if not match:
        raise ValueError("missing ORACC glossary header")
    header = json.loads(buf[:match.end()] + "]}")
    del header["entries"]
    yield header

    decoder = json.JSONDecoder()
    space = re.compile(r"\s*")
    pos = match.end()
    first = True
    while True:
        if len(buf) - pos < 4096:
            buf = buf[pos:] + reader.read(chunk)
            pos = 0
        pos = space.match(buf, pos).end()
        if buf[pos:pos+1] == "]":
            return
        if not first:
            if buf[pos:pos+1] != ",":
                raise ValueError("invalid ORACC glossary entry separator")
            pos = space.match(buf, pos + 1).end()
        first = False
        while True:
            try:
                entry, pos = decoder.raw_decode(buf, pos)
                break
            except json.JSONDecodeError:
                more = reader.read(max(chunk, len(buf) - pos))
                if not more:
                    raise
                buf = buf[pos:] + more
                pos = 0
        yield entry


_SCHEMA = """
CREATE TABLE lex_glossary(namespace TEXT PRIMARY KEY, metadata_json TEXT NOT NULL);
CREATE TABLE lex_entry(
    entry_id TEXT PRIMARY KEY, namespace TEXT NOT NULL REFERENCES lex_glossary,
    source_id TEXT NOT NULL, oid TEXT, headword TEXT NOT NULL,
    cf TEXT, gw TEXT, pos TEXT, raw_json TEXT NOT NULL);
CREATE TABLE lex_sense(
    sense_id TEXT PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES lex_entry,
    source_id TEXT NOT NULL, title TEXT NOT NULL, meaning TEXT, pos TEXT, oid TEXT);
CREATE TABLE lex_form(
    form_id TEXT PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES lex_entry,
    source_id TEXT NOT NULL, form TEXT NOT NULL, key TEXT);
CREATE TABLE lex_sense_form(
    sense_id TEXT REFERENCES lex_sense, form_id TEXT REFERENCES lex_form,
    PRIMARY KEY (sense_id, form_id)) WITHOUT ROWID;
CREATE INDEX lex_entry_head ON lex_entry(headword);
CREATE INDEX lex_entry_oid ON lex_entry(oid);
CREATE INDEX lex_sense_entry ON lex_sense(entry_id);
CREATE INDEX lex_form_entry ON lex_form(entry_id);
CREATE INDEX lex_form_key ON lex_form(key);
CREATE INDEX lex_form_sense ON lex_sense_form(form_id);
"""


def _json(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


class Lexicon:
    """Two independent access paths for contextual and form-only evidence.

    Context joins use unmodified L2 identifiers and strings. Only the form
    candidate index uses the caller's transliteration key. A spelling never
    licenses all senses or all forms of its entry.
    """
    def __init__(self, project=PROJECT):
        self.project = project
        self._rows = {k: [] for k in ("glossary", "entry", "sense", "form", "sense_form")}
        self._forms = defaultdict(list)
        self._titles = defaultdict(list)
        self._signatures = defaultdict(list)
        self._spellings = defaultdict(list)
        self._headwords = defaultdict(list)

    def load_master(self, path, normalize):
        """Supplement form searches only. Never change the corpus annotation join."""
        with ZipFile(path) as archive, archive.open('epsd2/gloss-sux.json') as gloss:
            self.load(gloss, 'sux', normalize, master=True)

    def load(self, stream, lang: str, normalize: Callable[[str], str], *, master=False):
        entries = _glossary(stream)
        metadata = next(entries)
        project = "epsd2" if master else self.project
        if metadata["project"] != project or metadata["lang"] != lang:
            raise ValueError(f"unexpected ORACC glossary identity for {lang}")
        # Namespaces separate project-local IDs even when OIDs coincide.
        if master:
            lang = "epsd2"
        elif self.project != PROJECT:
            lang = f"{self.project}/{lang}"
        self._rows["glossary"].append((lang, _json(metadata)))
        for entry in entries:
            eid = f"{lang}:{entry['id']}"
            self._rows["entry"].append((
                eid, lang, entry["id"], entry.get("oid"), entry["headword"],
                entry.get("cf"), entry.get("gw"), entry.get("pos"), _json(entry)))
            if not master:
                self._headwords[entry["headword"]].append(Hit(eid, None, None))
            forms = {}
            covered = set()
            for f in entry["forms"]:
                fid = f"{lang}:{f['id']}"
                key = normalize(f["n"])
                forms[f["id"]] = fid, f["n"], key
                self._rows["form"].append((fid, eid, f["id"], f["n"], key))
            for s in entry["senses"]:
                sid = f"{lang}:{s['id']}"
                self._rows["sense"].append((
                    sid, eid, s["id"], s["n"], s.get("mng"), s.get("pos"), s.get("oid")))
                hit = Hit(eid, sid, None)
                if not master:
                    self._titles[s["n"]].append(hit)
                for sig in (() if master else s.get("sigs", ())):
                    self._signatures[sig["sig"]].append(hit)
                for sf in s.get("forms", ()):
                    fid, form, key = forms[sf["ref"]]
                    covered.add(fid)
                    self._rows["sense_form"].append((sid, fid))
                    if master:
                        continue
                    form_hit = Hit(eid, sid, fid)
                    self._spellings[sid, form].append(form_hit)
                    if key:
                        self._forms[key].append(form_hit)
            for fid, form, key in forms.values():
                if not master and fid not in covered and key:
                    self._forms[key].append(Hit(eid, None, fid))

    def write(self, db: sqlite3.Connection, *, initialize=True):
        """Install the dictionary inside the caller's transaction."""
        if initialize:
            for statement in _SCHEMA.split(";"):
                if statement.strip():
                    db.execute(statement)
        for table, rows in self._rows.items():
            if rows:
                params = ",".join("?" for _ in rows[0])
                db.executemany(f"INSERT INTO lex_{table} VALUES ({params})", rows)

    def for_form(self, key: str) -> tuple[Hit, ...]:
        """Look up a normalized whole form, retaining competing readings."""
        return tuple(self._forms.get(key, ()))

    def _context(self, title: str, sig: str, *forms: str) -> tuple[Hit, ...]:
        # A COF signature can occur under *every* constituent sense.
        # Only the individual title determines which constituent is meant.
        senses = self._titles.get(title)
        if not senses and "&&" not in sig:
            senses = self._signatures.get(sig)
        matches = []
        for hit in dict.fromkeys(senses or ()):
            for form in forms:
                linked = self._spellings.get((hit.sense_id, form))
                if linked:
                    matches.extend(linked)
                    break
            else:
                matches.append(hit)
        return tuple(matches)

    def for_analysis(self, a: Analysis) -> tuple[Hit, ...]:
        if not a.cf or not a.lang.startswith("sux"):
            return ()
        title = f"{a.cf}[{a.gw}//{a.sense}]{a.pos}'{a.epos}"
        f = a.raw["f"]
        # The L2 signature can contain a disambiguator absent from f.form.
        # Accept only spellings explicitly listed for this particular sense.
        sig_form = a.sig.partition(":")[2].partition("=")[0]
        hits = self._context(title, a.sig, sig_form, f.get("aform", ""), f["form"])
        return hits or tuple(self._headwords.get(f"{a.cf}[{a.gw}]{a.pos}", ()))

    def for_compound(self, compound: Compound) -> tuple[Hit, ...]:
        # A COF asserts shared writing, not an extra lexical entry.
        if compound.kind != "psu":
            return ()
        form, _, _ = compound.sig.removeprefix("{").partition(" = ")
        return self._context(compound.title, compound.sig, form)
