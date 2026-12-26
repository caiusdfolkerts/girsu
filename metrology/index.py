"""Optional local search index. Store rationals as reduced text, never REAL."""
import hashlib
import json
from pathlib import Path
import sqlite3

from . import accounts, exact, VERSION


def _fingerprint(graph):
    h = hashlib.sha256((graph.root / "MANIFEST.json").read_bytes())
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


def _insert(db, book):
    for r in book:
        v = r.value
        a = r.native or {}
        dim = (a.get("numerator") or a).get("dimension")
        per = v.per if v else None
        values = (
            r.source, r.pointer, r.id, r.kind, r.function,
            r.action.get("type"), r.action.get("state"), r.item.get("type_id"),
            r.item.get("native_term_id"), dim, v.scale.unit if v else None,
            v.scale.standard if v else None, str(v.number) if v else None, r.reason,
            per.dimension if per else None, per.unit if per else None, per.standard if per else None,
            a.get("population_ref"), a.get("time_basis_ref"), bool(r.measurement.get("derivation")),
            r.evidence[0].royal, json.dumps(r.assumptions), r.action.get("native_label"),
            r.measurement.get("geometric_axis"))
        placeholders = ",".join("?" for _ in values)
        db.execute(f"INSERT INTO reading VALUES ({placeholders})", values)
        for label in sorted({s for ev in r.evidence for s in ev.labels}):
            db.execute("INSERT INTO designation VALUES (?,?,?)", (r.source, r.id, label))
    for c in book.checks():
        db.execute("INSERT INTO equation VALUES (?,?,?,?,?,?,?)", (
            c.source, c.pointer, c.target, c.operation, c.status,
            str(c.residual.number) if c.residual else None, c.residual.scale.unit if c.residual else None))


def build(graph, path, mode="strict", *, messenger_oil=False):
    """Build or transactionally refresh an index owned by this package."""
    db = _connect(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            existing = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if existing:
                if existing != {"metrology", "reading", "designation", "equation"}:
                    raise ValueError("not a metrology database")
                for name in sorted(existing):
                    db.execute(f"DROP TABLE {name}")
            db.execute("CREATE TABLE metrology(version, fingerprint, mode, messenger_oil)")
            db.execute("INSERT INTO metrology VALUES (?,?,?,?)", (VERSION, _fingerprint(graph), mode, messenger_oil))
            db.execute("""CREATE TABLE reading(
                source, pointer, id, kind, function, action, state, item, term, dimension,
                unit, standard, number TEXT COLLATE rational, reason,
                per_dimension, per_unit, per_standard, population_ref, time_basis_ref,
                derived, royal, assumptions, predicate, axis, PRIMARY KEY(source,id))""")
            db.execute("CREATE TABLE designation(source, id, label)")
            db.execute("CREATE TABLE equation(source, pointer, target, operation, status, residual TEXT, unit)")
            for book in accounts(graph, mode, messenger_oil=messenger_oil):
                _insert(db, book)
            db.execute("CREATE INDEX item_lookup ON reading(item, action)")
            db.execute("CREATE INDEX term_lookup ON reading(term, action)")
            db.execute("CREATE INDEX designations ON designation(label, source, id)")
    finally:
        db.close()


class Index:
    """Open one verified release and convention. Use as a context manager."""

    def __init__(self, graph, path):
        self.graph = graph
        self._book = None
        self.db = _connect(Path(path).resolve().as_uri() + "?mode=ro")
        try:
            version, fingerprint, self.mode, oil = self.db.execute("SELECT * FROM metrology").fetchone()
            if (version, fingerprint) != (VERSION, _fingerprint(graph)):
                raise ValueError("corpus or rules changed; rebuild the index")
            self.messenger_oil = bool(oil)
        except Exception:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def trace(self, hit):
        if not self._book or self._book.row["source_id"] != hit["source"]:
            self._book = next(accounts(self.graph, self.mode, sources=hit["source"],
                                       messenger_oil=self.messenger_oil))
        r = self._book[hit["id"]]
        if r.pointer != hit["pointer"] or (str(r.value.number) if r.value else None) != hit["number"]:
            raise ValueError("hit does not match the live reading")
        return r

    def search(self, *, label=None, above=None, ordered=False, **filters):
        """Conjoin exact fields. Compare amounts only within a specified scale."""
        columns = {"source", "id", "kind", "function", "action", "state", "item",
                   "term", "dimension", "unit", "standard", "reason", "per_dimension", "per_unit",
                   "per_standard", "population_ref", "time_basis_ref", "derived", "royal",
                   "predicate", "axis"}
        if not filters.keys() <= columns:
            raise ValueError("unknown filter")
        if above is not None or ordered:
            if not (filters.get("dimension") and filters.get("unit")
                    and filters.get("function") in {"amount", "relative_work", "duration"}):
                raise ValueError("specify function, dimension and unit for numerical queries")
            filters.setdefault("standard", "ur-iii")
        terms = [f"{k} IS ?" for k in filters]
        args = list(filters.values())
        if label is not None:
            terms.append("(source,id) IN (SELECT source,id FROM designation WHERE label=?)")
            args.append(label)
        if above is not None:
            terms.append("number > ?")
            args.append(str(exact(above)))
        if ordered:
            terms.append("number IS NOT NULL")
        order = "number,source,pointer" if ordered else "source,pointer"
        where = " AND ".join(terms) or "1"
        return self.db.execute(f"SELECT * FROM reading WHERE {where} ORDER BY {order}", args)

    def checks(self, status="different"):
        return self.db.execute("SELECT * FROM equation WHERE status=? ORDER BY source,pointer", (status,))
