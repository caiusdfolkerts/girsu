"""Materialize a version-bound SQLite index without modifying the graph."""

import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

from girsu import Graph
from .arithmetic import compare
from .catalogues import (
    CDLI_CONTEXT, DOWNLOADS, HEADER, ID_FLAGS, attributions, bound_catalogues, load_catalogues,
)
from .normalize import cautions, preferred_calendar, readings
from .regnal import POSITIONS
from .relations import constraints, signed_offset

PACKAGE = Path(__file__).parent
ROOT = PACKAGE.parent
DATABASE = PACKAGE / "index.sqlite"
APPLICATION_ID = 0x47524348  # GRCH


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _reference_hashes():
    modules = ("build", "normalize", "regnal", "years", "months", "catalogues",
               "relations", "arithmetic", "extract")
    paths = [PACKAGE / "schema.sql", *(PACKAGE / f"{name}.py" for name in modules),
             *(PACKAGE / "refs").glob("*.tsv"), *(PACKAGE / "refs").glob("*.csv.gz")]
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


# The matchers compile the tables on import. A long-lived notebook must
# never stamp yesterday's in-memory rules with today's file hashes.
_LOADED = _reference_hashes()


def inputs(root):
    """Fingerprint every semantic input, independently of working directory or Git."""
    if _reference_hashes() != _LOADED:
        raise ValueError("Chronology rules changed. Restart the interpreter and rebuild")
    core = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ("MANIFEST.json", "girsu.py")}
    return {**core, **_LOADED}


CATALOGUE_FIELDS = ("original_id", "match_by", "link_ref", *HEADER[2:], *CDLI_CONTEXT)
CATALOGUE_INSERT = "INSERT INTO catalogue VALUES (" + ",".join("?" * (3 + len(CATALOGUE_FIELDS))) + ")"


def add_catalogues(db, sid, rows, identity_flags):
    for authority, row in rows:
        key = sid, authority, row["locator"]
        db.execute(CATALOGUE_INSERT, (*key, *(row.get(k) for k in CATALOGUE_FIELDS)))
        for i, a in enumerate(attributions(row, authority)):
            db.execute("INSERT INTO attribution VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                *key, i, a.scope, a.raw, a.ruler, a.year, POSITIONS.get((a.ruler, a.year)),
                a.month, a.intercalary, a.day, encode(a.flags + identity_flags)))


def add_document(db, row, witness, catalogues, canonical):
    sid = row["source_id"]
    record = row["record"]
    lines = witness.decode("utf-8").split("\n")
    catalogues = bound_catalogues(catalogues, sid, lines[0])
    preferred = preferred_calendar([(n, r) for n, r in catalogues if r["match_by"] == "direct"])
    db.execute("INSERT INTO document VALUES (?,?,?,?,?,?)", (
        sid, row["current"], row["version_hash"], row["default_record_sha256"],
        row["original_hash"], preferred))
    identity_flags = ID_FLAGS.get((sid, row["original_hash"]), ())
    add_catalogues(db, sid, catalogues, identity_flags)
    check = cautions(record, lines)
    entries = record.get("entries") or []
    measures = {m["id"]: (f"/entries/{i}/measurements/{j}", m)
                for i, e in enumerate(entries) for j, m in enumerate(e.get("measurements") or [])}
    objects = record["document"].get("dates") or []
    dates = {d["id"]: d for d in objects}
    document_id = record["document"].get("id")
    context_flags = list(identity_flags)
    for name, source in catalogues:
        for field in ("is_period_uncertain", "is_artifact_fake"):
            if source.get(field) == "1":
                context_flags.append(f"{name}:{field}")
        if source.get("period_comments") in ("check period!", "period uncertain", "or EOB"):
            context_flags.append(f"{name}:period_comments")
    flags = {k: [*context_flags, *check(d, document_id)] for k, d in dates.items()}
    for d in objects:
        key = d["id"]
        if d.get("kind") == "relative":
            base = dates.get(d.get("base_ref"))
            if signed_offset(d) == 0:
                flags[key].append("zero_strict_offset")
            if (d.get("offset") or {}).get("unit") == "day" and base and base.get("day") == 1:
                if "day_one_offset_base" not in flags[base["id"]]:
                    flags[base["id"]].append("day_one_offset_base")
        if d.get("measurement_ref"):
            _, measure = measures[d["measurement_ref"]]
            if check(measure) or not measure.get("adopted"):
                flags[key].append("qualified_measurement")
        if d.get("day") is not None and not 1 <= d["day"] <= 30:
            flags[key].append("exceptional_day")

    candidates = {k: list(readings(row, d, dates, flags[k], preferred)) for k, d in dates.items()}

    def coordinate(key):
        return dict(day=dates[key].get("day"), readings=[r._asdict() for r in candidates[key]])

    # A reversed label and a stated start <= end cannot both establish order.
    # Keep both observations without inferring a missing year boundary.
    for d in objects:
        if d.get("kind") == "interval":
            a, b = d["start_ref"], d["end_ref"]
            if a in dates and b in dates and compare(coordinate(a), coordinate(b)) == 1:
                for key in (d["id"], a, b):
                    if "coordinate_conflict" not in flags[key]:
                        flags[key].append("coordinate_conflict")
    # A qualified boundary also qualifies the interval. Follow only explicit
    # temporal dependencies, independently of object storage order.
    uncertain = {k for k, group in candidates.items()
                 if flags[k] or any(r.certainty != "definite" for r in group)}
    dependencies = {k: [d.get(f) for f in ("start_ref", "end_ref", "base_ref") if d.get(f) in dates]
                    for k, d in dates.items()}
    while True:
        inherited = {k for k, refs in dependencies.items() if uncertain.intersection(refs)} - uncertain
        if not inherited:
            break
        uncertain.update(inherited)

    for i, (d, original) in enumerate(zip(objects, canonical, strict=True)):
        key = d["id"]
        if original["id"] != key:
            raise ValueError(f"Temporal pointer mismatch: {sid}/{key}")
        pointer = measures[d["measurement_ref"]][0] if d.get("measurement_ref") else None
        for ref in dependencies[key]:
            if ref in uncertain:
                flags[key].append("qualified_base:" + ref)
        db.execute("INSERT INTO temporal VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            sid, key, f"/document/dates/{i}", d.get("kind"), encode(d), encode(flags[key]),
            d.get("year_formula"), d.get("month_name"), d.get("year_number"), d.get("month_number"),
            d.get("day"), d.get("start_ref"), d.get("end_ref"), d.get("base_ref"),
            d.get("relation"), pointer, original.get("kind"), original.get("year_formula"),
            original.get("day")))
        for j, values in enumerate(candidates[key]):
            if key in uncertain and values.certainty == "definite":
                values = values._replace(certainty="possible")
            db.execute("INSERT INTO reading VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (sid, key, j, *values))

    for i, entry in enumerate(entries):
        for j, link in enumerate(entry.get("dates") or []):
            db.execute("INSERT INTO attachment VALUES (?,?,?,?,?,?,?,?)", (
                sid, link["id"], entry["id"], f"/entries/{i}/dates/{j}",
                link["ref"], link["role"], encode(link), encode(check(link, entry["id"]))))
    for fact in constraints(dates):
        qualified = any(k in uncertain for k in (fact.left, fact.right, *fact.proof))
        db.execute("INSERT INTO ordering VALUES (?,?,?,?,?,?,?,?,?)", (
            sid, fact.left, fact.right, fact.relation, fact.unit,
            str(fact.gap) if fact.gap is not None else None, fact.rule, encode(fact.proof), qualified))


def populate(db, graph):
    catalogues = load_catalogues()
    originals = {(r["source_id"], r["sha256"]): r["original_bytes_b64"]
                 for r in graph.rows("originals")}
    bindings = {}
    for r in graph.rows("records"):
        sid = r["source_id"]
        if sid in bindings or hashlib.sha256(r["record_json"].encode()).hexdigest() != r["version_hash"]:
            raise ValueError(f"Invalid record binding: {sid}")
        objects = json.loads(r["record_json"])["document"].get("dates") or []
        bindings[sid] = (r["version_hash"], r["original_hash"], r["current"]), objects
    # The pinned reader validates the policy and each default hash here.
    # Consume its rows in place, without mutating or returning cached objects.
    for _, row in graph._iter_default_rows():
        sid = row["source_id"]
        binding = row["version_hash"], row["original_hash"], row["current"]
        expected, canonical = bindings.pop(sid)
        if expected != binding:
            raise ValueError(f"Default does not match canonical selection: {sid}")
        document = row["record"]["document"]
        source = document["source_version"]
        witness = base64.b64decode(originals[sid, source["sha256"]], validate=True)
        if (document["source_id"] != sid or source["sha256"] != row["original_hash"]
                or len(witness) != source["bytes"] or hashlib.sha256(witness).hexdigest() != source["sha256"]):
            raise ValueError(f"Invalid original binding: {sid}")
        add_document(db, row, witness, catalogues.get(sid, []), canonical)
    if bindings:
        raise ValueError("Selected records missing from defaults")


def logical_digest(db):
    """Hash ordered logical rows. SQLite page layouts can vary across releases."""
    digest = hashlib.sha256()
    for table in ("document", "temporal", "attachment", "reading", "ordering",
                  "catalogue", "attribution"):
        digest.update(table.encode())
        schema = db.execute(f"PRAGMA table_info({table})").fetchall()
        keys = [name for _, name in sorted((col[5], col[1]) for col in schema if col[5])]
        for row in db.execute(f"SELECT * FROM {table} ORDER BY {','.join(keys)}"):
            digest.update(encode(tuple(row)).encode() + b"\n")
    return digest.hexdigest()


def build(path=DATABASE, root=ROOT):
    """Build alongside the destination. Readers see either the old or the complete new index."""
    path, root = Path(path).absolute(), Path(root).resolve()
    if path.is_symlink():
        raise ValueError("Choose a regular file for the index")
    if path.exists():
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as old:
            if old.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                raise ValueError("Refusing to replace an unrelated file")
    manifest = inputs(root)
    graph = Graph(root)
    graph._verify_manifest_file("girsu.py")
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".chronology-") as temp:
        target = Path(temp) / "index.sqlite"
        db = sqlite3.connect(target)
        try:
            db.executescript((PACKAGE / "schema.sql").read_text(encoding="utf-8"))
            db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
            db.executemany("INSERT INTO metadata VALUES (?,?)",
                           [("inputs", encode(manifest)), ("catalogues", encode(DOWNLOADS))])
            populate(db, graph)
            db.execute("ANALYZE")
            db.execute("INSERT INTO metadata VALUES ('logical_sha256',?)", (logical_digest(db),))
            if inputs(root) != manifest:
                raise ValueError("Inputs changed during build")
            db.commit()
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Index integrity check failed")
        finally:
            db.close()
        os.replace(target, path)
