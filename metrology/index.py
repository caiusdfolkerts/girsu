"""Optional local search index. Store rationals as reduced text, never REAL."""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3

import girsu
from . import accounts, exact, Incompatible, Reading, Value, VERSION
from .arithmetic import NativeVector
from .normalize import MODES

_APPLICATION = 0x4749524D  # GIRM


def _fingerprint(graph):
    h = hashlib.sha256((graph.root / "MANIFEST.json").read_bytes())
    h.update(Path(girsu.__file__).read_bytes())
    for module in sorted(Path(__file__).parent.glob("*.py")):
        h.update(module.read_bytes())
    return h.hexdigest()


def _compare(a, b):
    x, y = exact(a), exact(b)
    return (x > y) - (x < y)


def _connect(path):
    db = sqlite3.connect(path, uri=True)
    db.row_factory = sqlite3.Row
    db.create_collation("rational", _compare)
    return db


def _projection(r):
    v = r.value
    a = r.native or {}
    dim = (a.get("numerator") or a).get("dimension")
    per = v.per if v else None
    return (
        r.source, r.pointer, r.id, r.kind, r.function,
        r.action.get("type"), r.action.get("state"), r.item.get("type_id"),
        r.item.get("native_term_id"), dim, v.scale.unit if v else None,
        v.scale.standard if v else None, str(v.number) if v else None, r.reason,
        (a.get("denominator") or {}).get("dimension"), per.unit if per else None, per.standard if per else None,
        a.get("population_ref"), a.get("time_basis_ref"), bool(r.measurement.get("derivation")),
        any(ev.royal for ev in r.evidence), json.dumps(r.assumptions), r.action.get("native_label"),
        r.measurement.get("geometric_axis"), r.posting_uncertain)


def _terms(r):
    labels = {s for ev in r.evidence for s in ev.labels}
    units = {unit for _, unit, _ in r.rules}
    for field, names in (("label", labels), ("native_unit", units)):
        for name in sorted(names):
            yield field, name, r.source, r.id


def _equation(c):
    residual = unit = None
    if isinstance(c.residual, NativeVector):
        residual = json.dumps({u: str(n) for u, n in c.residual.components})
    elif c.residual is not None:
        residual, unit = str(c.residual.number), c.residual.scale.unit
    return c.source, c.pointer, c.target, c.operation, c.status, residual, unit


def _insert(db, book):
    for r in book:
        values = _projection(r)
        placeholders = ",".join("?" for _ in values)
        db.execute(f"INSERT INTO reading VALUES ({placeholders})", values)
        db.executemany("INSERT INTO term VALUES (?,?,?,?)", _terms(r))
    db.executemany("INSERT INTO equation VALUES (?,?,?,?,?,?,?)", map(_equation, book.checks()))


def build(graph, path, mode="strict", *, messenger_oil=False):
    """Build or transactionally refresh an index owned by this package."""
    if mode not in MODES or (messenger_oil and mode != "conventional"):
        raise ValueError("invalid mode or convention")
    db = _connect(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            existing = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            owner = db.execute("PRAGMA application_id").fetchone()[0]
            if existing or owner:
                if owner != _APPLICATION or existing != {"metrology", "reading", "term", "equation"}:
                    raise ValueError("not a metrology database")
                for name in sorted(existing):
                    db.execute(f"DROP TABLE {name}")
            db.execute(f"PRAGMA application_id={_APPLICATION}")
            db.execute("CREATE TABLE metrology(version, fingerprint, mode, messenger_oil)")
            db.execute("INSERT INTO metrology VALUES (?,?,?,?)", (VERSION, _fingerprint(graph), mode, messenger_oil))
            db.execute("""CREATE TABLE reading(
                source, pointer, id, kind, function, action, state, item, term, dimension,
                unit, standard, number TEXT COLLATE rational, reason,
                per_dimension, per_unit, per_standard, population_ref, time_basis_ref,
                derived, royal, assumptions, predicate, axis, posting_uncertain, PRIMARY KEY(source,id))""")
            db.execute("CREATE TABLE term(field, name, source, id)")
            db.execute("CREATE TABLE equation(source, pointer, target, operation, status, residual TEXT, unit)")
            for book in accounts(graph, mode, messenger_oil=messenger_oil):
                _insert(db, book)
            db.execute("CREATE INDEX item_lookup ON reading(item, action)")
            db.execute("CREATE INDEX term_lookup ON reading(term, action)")
            db.execute("CREATE INDEX terms ON term(field, name, source, id)")
    finally:
        db.close()


@dataclass(frozen=True)
class Subtotal:
    source: str
    selected: tuple
    support: tuple[Reading, ...]
    value: Value | NativeVector | None
    reason: str | None


class Index:
    """Open one verified release and convention. Use as a context manager."""

    def __init__(self, graph, path):
        self.graph = graph
        self._book = None
        self.db = _connect(Path(path).resolve().as_uri() + "?mode=ro")
        try:
            # Metadata and all hits must belong to the same snapshot, even
            # while another process refreshes the database.
            self.db.execute("BEGIN")
            if self.db.execute("PRAGMA application_id").fetchone()[0] != _APPLICATION:
                raise ValueError("not a metrology database")
            metadata, = self.db.execute("SELECT * FROM metrology")
            version, fingerprint, self.mode, oil = metadata
            if self.mode not in MODES or oil not in (0, 1) or (oil and self.mode != "conventional"):
                raise ValueError("invalid index settings")
            if (version, fingerprint) != (VERSION, _fingerprint(graph)):
                raise ValueError("corpus or rules changed; rebuild the index")
            self.messenger_oil = bool(oil)
            self._metadata = tuple(metadata)
            fields = self.db.execute("SELECT * FROM reading CROSS JOIN metrology LIMIT 0")
            self._fields = tuple(c[0] for c in fields.description)
        except Exception:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def account(self, source):
        if not self._book or self._book.row["source_id"] != source:
            self._book = next(accounts(self.graph, self.mode, sources=source,
                                       messenger_oil=self.messenger_oil))
        return self._book

    def trace(self, hit):
        r = self.account(hit["source"])[hit["id"]]
        if dict(hit) != dict(zip(self._fields, _projection(r) + self._metadata, strict=True)):
            raise ValueError("hit does not match the live reading")
        return r

    def search(self, *, label=None, native_unit=None, above=None, ordered=False, **filters):
        """Conjoin exact fields. Compare amounts only within a specified scale."""
        columns = {"source", "id", "kind", "function", "action", "state", "item",
                   "term", "dimension", "unit", "standard", "reason", "per_dimension", "per_unit",
                   "per_standard", "population_ref", "time_basis_ref", "derived", "royal",
                   "predicate", "axis", "posting_uncertain"}
        if not filters.keys() <= columns:
            raise ValueError("unknown filter")
        if not filters.get("source") and (filters.get("population_ref") or filters.get("time_basis_ref")):
            raise ValueError("population and time references require a source")
        if above is not None or ordered:
            if not (filters.get("dimension") and filters.get("unit")
                    and filters.get("function") in {"amount", "relative_work", "duration"}):
                raise ValueError("specify function, dimension and unit for numerical queries")
            if self.mode != "conventional" and filters["dimension"] != "count" and not filters.get("standard"):
                raise ValueError("specify the exact standard in native or strict mode")
            filters.setdefault("standard", "ur-iii")
        terms = [f"{k} IS ?" for k in filters]
        args = list(filters.values())
        for field, name in (("label", label), ("native_unit", native_unit)):
            if name is not None:
                terms.append("(source,id) IN (SELECT source,id FROM term WHERE field=? AND name=?)")
                args.extend((field, name))
        if above is not None:
            terms.append("number > ?")
            args.append(str(exact(above)))
        if ordered:
            terms.append("number IS NOT NULL")
        order = "number,source,pointer" if ordered else "source,pointer"
        where = " AND ".join(terms) or "1"
        return self.db.execute(f"SELECT * FROM reading CROSS JOIN metrology WHERE {where} ORDER BY {order}", args)

    def checks(self, status="different"):
        return self.db.execute("SELECT * FROM equation WHERE status=? ORDER BY source,pointer", (status,))

    def subtotals(self, hits, *, reviewed=None):
        """Group an explicit selection by source, reporting every withheld group."""
        groups = defaultdict(list)
        for hit in hits:
            groups[hit["source"]].append(hit)
        for source, rows in groups.items():
            book = self.account(source)
            ids = tuple(self.trace(row).id for row in rows)
            try:
                total = book.aggregate(ids, reviewed=(reviewed or {}).get(source, ()))
                yield Subtotal(source, ids, book.support(ids), total, None)
            except Incompatible as exc:
                yield Subtotal(source, ids, book.support(ids), None, str(exc))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=build.__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("--messenger-oil", action="store_true")
    args = parser.parse_args()
    build(girsu.Graph(), args.path, args.mode, messenger_oil=args.messenger_oil)
