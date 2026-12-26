"""Read-only searches at object, accounting entry and catalogue source grain."""

from itertools import groupby
import json
from pathlib import Path
import sqlite3

from girsu import Graph
from .build import APPLICATION_ID, DATABASE, ROOT, inputs
from .normalize import extract_span
from .regnal import position
from .arithmetic import endpoint_gap

# User input never becomes SQL. Every condition in a search belongs to one
# candidate and, where requested, one attachment of that very same object.
_COMMON = "ruler year month intercalary day".split()
_READING = ("calendar standard_month standard_formula year_rule year_basis year_status "
            "month_status precision certainty").split()
_TEMPORAL = ("source_id date_id kind evidence_kind evidence_formula evidence_day year_formula "
             "month_name year_number month_number relation start_ref end_ref base_ref").split()
VIA = {"start": "start_ref", "end": "end_ref", "base": "base_ref"}


def _where(filters, columns, alias):
    tests, args = [], []
    for key, value in filters.items():
        if key in ("start", "end") and alias:
            tests.append(alias + (".position >= ?" if key == "start" else ".position <= ?"))
            args.append(position(value))
        elif key in columns:
            tests.append(columns[key] + " IS ?")
            args.append(value)
        else:
            raise TypeError(f"Unknown filter: {key}")
    if "start" in filters and "end" in filters and position(filters["start"]) > position(filters["end"]):
        raise ValueError("Reversed year range")
    return tests, args


class Chronology:
    """Open a matching index, current sources only unless archival is requested."""

    def __init__(self, path=DATABASE, *, root=ROOT, include_archival=False):
        self.graph = Graph(root)
        self.include_archival = include_archival
        self.db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row
        try:
            if self.db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
                raise ValueError("Not a Girsu chronology index")
            snapshot = self.db.execute("SELECT value FROM metadata WHERE key='inputs'").fetchone()
            if not snapshot or json.loads(snapshot[0]) != inputs(self.graph.root):
                raise ValueError("Stale chronology index. Rebuild with python -m chronology build")
        except Exception:
            self.close()
            raise

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _select(self, filters, *, entries=False, via=None):
        columns = {k: "t." + k for k in _TEMPORAL}
        columns.update({k: "r." + k for k in _READING + _COMMON if k != "day"})
        columns["day"] = "t.day"
        sql = " FROM temporal t JOIN reading r USING(source_id,date_id) JOIN document d USING(source_id)"
        target = "t"
        if via is not None:
            if via not in VIA:
                raise ValueError(f"Unknown temporal relationship: {via}")
            # The entry cites p, whose endpoint or relative base is t.
            # Only follow the requested, explicit source-local reference.
            sql += (f" JOIN temporal p ON p.source_id=t.source_id AND p.{VIA[via]}=t.date_id"
                    " JOIN reading pr ON pr.source_id=p.source_id AND pr.date_id=p.date_id")
            columns["via_id"] = "p.date_id"
            target = "p"
        if entries or via is not None or "role" in filters or "entry_id" in filters:
            # Search the smaller set of dated objects before fanning out to entries.
            sql += (" CROSS JOIN attachment a INDEXED BY by_date"
                    f" ON a.source_id=t.source_id AND a.date_id={target}.date_id")
            columns.update(role="a.role", entry_id="a.entry_id")
            # Take the weakest step along one path. The textual order is
            # definite < possible < unresolved. A separate path may be stronger.
            parent = "pr.certainty," if via is not None else ""
            columns["certainty"] = (f"max(r.certainty,{parent}"
                                    "CASE WHEN a.issues='[]' THEN 'definite' ELSE 'possible' END)")
        tests, args = _where(filters, columns, "r")
        if not self.include_archival:
            tests.append("d.current=1")
        where = " WHERE " + " AND ".join(tests) if tests else ""
        return sql + where, args, columns["certainty"]

    def dates(self, *, via=None, **filters):
        """One result per temporal object. Only matching readings appear in its list."""
        sql, args, certainty = self._select(filters, via=via)
        key = "t.source_id,t.date_id,r.candidate"
        grouping = ""
        if via is not None or "role" in filters or "entry_id" in filters:
            # Multiple links can apply. In an unfiltered slice report the
            # strongest matching attachment, using definite < possible.
            certainty = f"min({certainty})"
            grouping = " GROUP BY " + key
        rows = self.db.execute(
            "SELECT t.*, d.version_hash, r.*, " + certainty + " AS match_certainty" + sql +
            grouping + " ORDER BY " + key, args)
        for _, group in groupby(rows, lambda r: (r["source_id"], r["date_id"])):
            matches = list(group)
            first = dict(matches[0])
            keys = list(first)
            start = keys.index("candidate")
            item = {k: first[k] for k in keys[:start]}
            item["raw"] = json.loads(item["raw"])
            item["issues"] = json.loads(item["issues"])
            item["readings"] = [{k: row[k] for k in keys[start:]} for row in matches]
            yield item

    def sources(self, *, via=None, **filters):
        """One source ID per match, even with repeated objects and alternatives."""
        sql, args, _ = self._select(filters, via=via)
        rows = self.db.execute("SELECT DISTINCT t.source_id" + sql + " ORDER BY t.source_id", args)
        return (r[0] for r in rows)

    def entries(self, *, via=None, **filters):
        """One handle per entry, linked directly or through a specified temporal reference."""
        sql, args, _ = self._select(filters, entries=True, via=via)
        for row in self.db.execute(
                "SELECT DISTINCT a.source_id, d.version_hash, a.entry_id, "
                "substr(a.pointer,1,instr(a.pointer,'/dates/')-1) AS pointer" +
                sql + " ORDER BY a.source_id,a.entry_id", args):
            yield dict(row)

    def attachments(self, source_id, **filters):
        """Inspect roles, qualifications and null targets independently of date search."""
        columns = {k: "a." + k for k in ("entry_id", "date_id", "link_id", "role")}
        tests, args = _where(filters, columns, None)
        for r in self.db.execute(
                "SELECT a.* FROM attachment a JOIN document d USING(source_id)"
                " WHERE source_id=? AND (d.current OR ?)" +
                "".join(" AND " + t for t in tests) + " ORDER BY a.link_id",
                [source_id, self.include_archival, *args]):
            yield dict(r, raw=json.loads(r["raw"]), issues=json.loads(r["issues"]))

    def attributed(self, *, scope="origin", **filters):
        """One result per source with matching external assignments and raw records."""
        columns = {k: "a." + k for k in _COMMON + ["source_id", "authority", "scope", "raw"]}
        for field in ("external_id", "date", "provenience", "original_id", "match_by", "link_ref"):
            columns[field] = "c." + field
        if scope is not None:
            filters["scope"] = scope
        tests, args = _where(filters, columns, "a")
        rows = self.db.execute(
            "SELECT a.*, c.* FROM attribution a JOIN catalogue c USING(source_id,authority,locator)"
            " JOIN document d USING(source_id) WHERE (d.current OR ?)" +
            "".join(" AND " + t for t in tests) +
            " ORDER BY a.source_id,a.authority,a.locator,a.candidate", [self.include_archival, *args])
        for sid, group in groupby(rows, lambda r: r["source_id"]):
            yield {"source_id": sid, "assignments": [dict(r, flags=json.loads(r["flags"])) for r in group]}

    def catalogues(self, source_id):
        """All matching external rows, including those with no assigned origin."""
        return [dict(row) for row in self.db.execute(
            "SELECT c.* FROM catalogue c JOIN document d USING(source_id)"
            " WHERE source_id=? AND (d.current OR ?) ORDER BY authority,locator",
            (source_id, self.include_archival))]

    def inspect(self, source_id, pointer, *, version_hash=None):
        """Resolve a handle against the bound default, canonical reading and witness."""
        current = not self.include_archival
        row = self.db.execute("SELECT * FROM document WHERE source_id=?", (source_id,)).fetchone()
        if version_hash is not None and (not row or version_hash != row["version_hash"]):
            raise ValueError("The saved handle belongs to a different source version")
        field = self.graph.inspect(source_id, pointer, current)
        if not row or (field["version_hash"], field["default_record_sha256"], field["original_hash"]) != (
                row["version_hash"], row["default_hash"], row["original_hash"]):
            raise ValueError("Mismatched evidence version")
        record = self.graph.record(source_id, current)
        lines = self.graph._source_original(record).decode("utf-8").split("\n")
        value = field["value"]
        ids = value.get("evidence", []) if isinstance(value, dict) else []
        field["anchors"] = [dict(ev, text="\n".join(extract_span(lines, s) for s in ev["spans"]))
                            for ev in record["document"]["evidence"] if ev["id"] in ids]
        reasons = {q["reasoning_ref"] for q in field.get("qualifications", [])}
        field["reasons"] = [r for r in record["reasoning"] if r["id"] in reasons]
        return field

    def orderings(self, source_id):
        """Return source-local orders and offsets with premise IDs, including conditional paths."""
        for r in self.db.execute(
                "SELECT o.* FROM ordering o JOIN document d USING(source_id)"
                " WHERE source_id=? AND (d.current OR ?) ORDER BY earlier,later,rule,proof",
                (source_id, self.include_archival)):
            yield dict(r, proof=json.loads(r["proof"]))

    def interval(self, source_id, date_id):
        """Inspect the stated ends and any compatible difference. Never count inclusively."""
        dates = {d["date_id"]: d for d in self.dates(source_id=source_id)}
        period = dates[date_id]
        if period["kind"] != "interval":
            raise ValueError(f"{date_id} is not an interval")
        start, end = dates.get(period["start_ref"]), dates.get(period["end_ref"])
        gap = endpoint_gap(start, end, self.orderings(source_id))
        if gap and period["issues"]:
            gap["qualified"] = True
        return dict(interval=period, start=start, end=end, gap=gap)
