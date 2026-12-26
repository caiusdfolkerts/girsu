"""Audit the release, including a comparison to the historical temporal graph."""

import hashlib
import json
from pathlib import Path

from .build import encode, inputs, logical_digest
from .catalogues import DOWNLOADS
from .report import coverage

RELEASE = Path(__file__).with_name("release.json")
# The upstream README was edited after the manifest was written. No other
# mismatch is exempt, and this one requires both exact published hashes.
MANIFEST = "34914e88590a3aafded7abc5e00b75868f7a2c91d5dc3cbc56223edf8b4c3345"
README = "a40375320c6ff66ebd4c46ee8d49d0f19cb2c7133e1e149ba0daf89ca8db9006"


def check_files(graph):
    manifest = (graph.root / "MANIFEST.json").read_bytes()
    exceptions = []
    for item in json.loads(manifest)["files"]:
        path = graph._path(item["path"])
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if path.stat().st_size != item["bytes"] or actual != item["sha256"]:
            if (item["path"] == "README.md" and actual == README
                    and hashlib.sha256(manifest).hexdigest() == MANIFEST):
                exceptions.append(item["path"])
            else:
                raise ValueError(f"Upstream manifest mismatch: {path}")
    return exceptions


def check_objects(index):
    """Reconcile every submitted date and link, including nulls and undated sources."""
    db = index.db
    sources = {r[0]: tuple(r[1:]) for r in db.execute(
        "SELECT source_id, current, version_hash, default_hash, original_hash FROM document")}
    count = len(sources)
    dates = links = 0
    for _, row in index.graph._iter_default_rows():
        sid, record = row["source_id"], row["record"]
        binding = row["current"], row["version_hash"], row["default_record_sha256"], row["original_hash"]
        if sources.pop(sid, None) != binding:
            raise ValueError(f"Different source binding for {sid}")
        expected = {(d["id"], f"/document/dates/{i}", encode(d))
                    for i, d in enumerate(record["document"].get("dates") or [])}
        actual = db.execute("SELECT date_id,pointer,raw FROM temporal WHERE source_id=?", (sid,))
        if set(map(tuple, actual)) != expected:
            raise ValueError(f"Different temporal objects for {sid}")
        dates += len(expected)
        expected = {(e["id"], a["id"], f"/entries/{i}/dates/{j}", a["ref"], a["role"], encode(a))
                    for i, e in enumerate(record.get("entries") or [])
                    for j, a in enumerate(e.get("dates") or [])}
        actual = db.execute("SELECT entry_id,link_id,pointer,date_id,role,raw "
                            "FROM attachment WHERE source_id=?", (sid,))
        if set(map(tuple, actual)) != expected:
            raise ValueError(f"Different temporal associations for {sid}")
        links += len(expected)
    if sources:
        raise ValueError("Unexpected sources in the index")
    return dict(selected=count, objects=dates, links=links)


def compare_deductions(index):
    """Compare by source, version, endpoints and premises. Never use caches to build."""
    historical = set()
    for row in index.graph.rows("temporal"):
        context = row["context"]
        if not context["is_current"] or not row["deductions"]:
            continue
        ids = {n["key"]: n["value"]["id"] for n in row["nodes"]}
        for fact in row["deductions"]:
            comparison = {"before": "<", "not_after": "<="}.get(fact.get("relation"))
            if fact["rule"] == "same_unit_offset_closure":
                comparison = "=" if fact["offset"] == "0" else "<"
            historical.add((context["source_id"], context["record_hash"], fact["rule"],
                            ids[fact["from"]], ids[fact["to"]], comparison,
                            fact.get("unit"), fact.get("offset"),
                            tuple(sorted(ids[p] for p in fact["proof"]))))
    derived = {(*row[:-1], tuple(sorted(json.loads(row[-1])))) for row in index.db.execute("""
        SELECT source_id, version_hash, rule, earlier, later, comparison, unit, gap, proof
        FROM ordering JOIN document USING(source_id)
        WHERE current AND rule IN ('transitive_order','same_unit_offset_closure')
    """)}
    return dict(common=len(derived & historical), historical_only=len(historical - derived),
                default_only=len(derived - historical))


def verify(index, *, pinned=True):
    db = index.db
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute(
            "PRAGMA foreign_key_check").fetchone():
        raise ValueError("Invalid SQLite index or foreign key")
    meta = dict(db.execute("SELECT key,value FROM metadata"))
    if meta["inputs"] != encode(inputs(index.graph.root)) or meta["catalogues"] != encode(DOWNLOADS):
        raise ValueError("Invalid input or catalogue provenance")
    digest = logical_digest(db)
    if digest != meta["logical_sha256"]:
        raise ValueError("Logical data mismatch")
    if db.execute("""SELECT 1 FROM temporal t LEFT JOIN reading r USING(source_id,date_id)
                     WHERE r.candidate IS NULL LIMIT 1""").fetchone():
        raise ValueError("Missing temporal object reading")
    result = dict(logical_sha256=digest, inputs=json.loads(meta["inputs"]),
                  upstream_exceptions=check_files(index.graph),
                  reconciled=check_objects(index),
                  historical_deductions=compare_deductions(index))
    if pinned:
        release = json.loads(RELEASE.read_bytes())
        if result != release["verification"] or coverage(index) != release["coverage"]:
            raise ValueError("Index differs from this release. For a new corpus use verify --current")
    return result
