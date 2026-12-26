"""Reproduce the corpus consistency screens and the stratified reading frame.

Run from the repository root with Python 3.11+. The screens generate leads
for source review. Neither a shared passage nor a discrepant code determines
historical identity, equivalence, or a correction.
"""
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from girsu import Graph


NUMBERED = re.compile(r"^[ \t]*[0-9]+[A-Za-z'′?]*\.[ \t]*")
MARKED = re.compile(r"[#?\[\]]|\bx\b")


def numbered_lines(original):
    """Keep the original physical line numbers and the exact printed tokens."""
    for line, raw in enumerate(original.replace("\r\n", "\n").split("\n"), 1):
        prefix = NUMBERED.match(raw)
        if prefix:
            yield line, tuple(re.findall(r"[^ \t]+", raw[prefix.end():]))


def cohort(ledger):
    prior = ledger.get("maintenance", {}).get("prior_fields", {})
    if prior:
        if prior["canonical"]["current_hash"] is None:
            return "added"
        ledger = dict(ledger, **prior)
    canonical = ledger["canonical"]
    if ledger["reconstruction91_origin"]:
        return "reconstructed"
    if "finalized" in canonical["state"]:
        return "self"
    if not ledger["current_decision"]:
        return "pending"
    return canonical["work_kind"]


def documents(graph):
    """Yield current evidence and the exact witness, never a registration fallback."""
    ledgers = {row["source_id"]: (row["current_version_hash"], cohort(row["ledger"]))
               for row in graph.rows("sources") if row["current_version_hash"]}
    for row in graph.rows("records"):
        if not row["current"]:
            continue
        source = row["source_id"]
        version, group = ledgers.pop(source)
        raw = row["record_json"].encode("utf-8")
        if version != row["version_hash"] or hashlib.sha256(raw).hexdigest() != version:
            raise ValueError(f"{source}: record binding mismatch")
        record = json.loads(raw)
        document = record["document"]
        if (document["source_id"] != source or
                document["source_version"]["sha256"] != row["original_hash"]):
            raise ValueError(f"{source}: witness binding mismatch")
        original = graph._source_original(record).decode("utf-8")
        yield source, version, group, record, original
    if ledgers:
        raise ValueError(f"{len(ledgers)} missing current records")


@dataclass(frozen=True)
class Profile:
    source: str
    version: str
    original: str
    cohort: str
    coverage: str
    lines: int
    marked: bool

    @property
    def stratum(self):
        if self.coverage == "partial":
            return "partial"
        size = "short" if self.lines <= 8 else "medium" if self.lines <= 20 else "long"
        return f"{self.cohort}/{size}/{'marked' if self.marked else 'plain'}"


def profile(source, version, group, record, lines):
    doc = record["document"]
    return Profile(source, version, doc["source_version"]["sha256"], group,
                   doc["coverage"]["status"], len(lines),
                   any(MARKED.search(" ".join(tokens)) for _, tokens in lines))


def rank(seed, source):
    return hashlib.sha256(f"{seed}|{source}".encode("utf-8")).hexdigest()


def allocate(sizes, count):
    """Give each cell one draw, then use sqrt(N) weights without replacement."""
    if not len(sizes) <= count <= sum(sizes.values()):
        raise ValueError("Insufficient eligible records for stratified draw")
    draws = dict.fromkeys(sizes, 1)
    for _ in range(count - len(draws)):
        eligible = (cell for cell in sorted(sizes) if draws[cell] < sizes[cell])
        winner = max(eligible, key=lambda cell: sizes[cell] / (draws[cell] + 1) ** 2)
        draws[winner] += 1
    return draws


def sample(profiles, excluded, count=360, holdout=40):
    """Reserve a simple random sample before stratifying the remaining frame."""
    pool = [item for item in profiles if item.source not in excluded]
    if not 0 <= holdout < len(pool):
        raise ValueError("Invalid holdout size")
    pool.sort(key=lambda item: rank("girsu-v1.2-holdout-02", item.source))
    cells = defaultdict(list)
    for item in pool[holdout:]:
        cells[item.stratum].append(item)
    sizes = {cell: len(rows) for cell, rows in cells.items()}
    quotas = allocate(sizes, count)
    selected = []
    seed = "girsu-v1.2-reading-02"
    for cell, rows in sorted(cells.items()):
        rows.sort(key=lambda item: rank(seed, item.source))
        selected.extend(rows[:quotas[cell]])
    selected.sort(key=lambda item: rank(seed + "-order", item.source))
    for name, draw in (("reading", selected), ("holdout", pool[:holdout])):
        for position, item in enumerate(draw):
            eligible = len(pool) if name == "holdout" else sizes[item.stratum]
            size = holdout if name == "holdout" else quotas[item.stratum]
            yield (name, position // 30 + 1, position + 1, item.source, item.version,
                   item.original, item.stratum, eligible, size,
                   item.cohort, item.coverage, item.lines, item.marked)


def write_sample(directory, profiles, excluded):
    header = ("draw", "batch", "position", "source_id", "version_hash", "original_hash",
              "stratum", "eligible", "draw_size", "cohort", "coverage", "lines", "marked")
    with (directory / "sample.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(sample(profiles, excluded))


FORMULAS = {
    "source": (r"ki [^ ]+-ta", "source"),
    "intermediary": (r"giri3 [^ ]+", "intermediary"),
    "recipient": (r"[^ ]+ szu ba-ti", "recipient"),
    "custody": (r"[^ ]+ i3-dab5", "custodian"),
    "supervisor": (r"ugula [^ ]+", "supervisor"),
    "origin": (r"[^ ]+-ta du-ni", "origin"),
    "destination": (r"[^ ]+-sze3 du-ni", "destination"),
    "seal": (r"kiszib3 [^ ]+", None),
}
FORMULAS = {key: (re.compile(pattern), role) for key, (pattern, role) in FORMULAS.items()}
NUMERAL = re.compile(r"[0-9]+(?:/[0-9]+)?\([^()]+\)(?:-ta)?")
COEFFICIENT = re.compile(r"^[0-9]+(?:/[0-9]+)?(?=\()")
MONTH = re.compile(r"iti .+")
YEAR = re.compile(r"mu .+")
CLOSURE = re.compile(r"(?:szu-)?nigin2?|szunigin2?|sze-bi|la2-ia3")


def normalized(tokens):
    """Match runs with the same signs, leaving names and editorial marks intact."""
    return tuple(COEFFICIENT.sub("*", token) for token in tokens)


def make_signature(record):
    """Compare code distributions independently of local ID order."""
    entries = record["entries"]
    actions = [(e.get("action") or {}) for e in entries]
    measurements = [m for e in entries for m in e.get("measurements") or []]
    return {
        "genre": record["document"]["document_type"],
        "entries": len(entries),
        "actions": sorted(str(a.get("type")) + "/" + str(a.get("state")) for a in actions),
        "roles": sorted(str(p["role"]) for e in entries for p in e.get("participants") or []),
        "items": sorted(str(i["type_id"]) for e in entries for i in e.get("items") or []),
        "measurements": len(measurements),
        "functions": sorted(str(m["function"]) for m in measurements),
        "dates": sorted(str(d["kind"]) for d in record["document"]["dates"]),
        "relations": sorted(r["type"] for r in record["relations"]),
    }


def difference(left, right):
    return [key for key, value in left.items() if right[key] != value]


def comparisons(bodies, signatures):
    """Exhaustive exact grouping and a bounded near-match candidate search."""
    exact = defaultdict(list)
    postings = defaultdict(list)
    bags = {}
    for source, body in sorted(bodies.items()):
        if not body:
            continue
        exact[body].append(source)
        bag = bags[source] = Counter(map(normalized, body))
        for line in bag:
            if len(line) >= 3:
                postings[line].append(source)
    for group in exact.values():
        if len(group) < 2:
            continue
        for left, right in combinations(group, 2):
            yield ("exact", left, right, len(bodies[left]), len(bodies[left]),
                   difference(signatures[left], signatures[right]))
    candidates = set()
    for group in postings.values():
        if 2 <= len(group) <= 64:
            candidates.update(combinations(group, 2))
    for left, right in sorted(candidates):
        if bodies[left] == bodies[right]:
            continue
        a, b = bags[left], bags[right]
        common = sum((a & b).values())
        union = len(bodies[left]) + len(bodies[right]) - common
        if common >= 4 and 5 * common >= 4 * union:
            yield ("near", left, right, common, union,
                   difference(signatures[left], signatures[right]))


def occurrences(record):
    """Index the physical lines covered by each evidence object."""
    anchors = {a["id"]: {s["line"] for s in a["spans"]}
               for a in record["document"]["evidence"]}

    def lines(ids):
        return set().union(*(anchors[i] for i in ids or []))

    mentions = defaultdict(set)
    roles = defaultdict(set)
    for mention in record["mentions"]:
        for line in lines(mention["evidence"]):
            mentions[line].add(mention["id"])
    for entry in record["entries"]:
        for field in ("participants", "places"):
            for link in entry.get(field) or []:
                roles[link["ref"]].add(str(link["role"]))
    return lines, mentions, roles


def scope_screen(record, body, lines):
    """Check lines with written numbers and measured entries with a closing date."""
    doc = record["document"]
    entries = record["entries"]
    terms = set()
    measurements = defaultdict(list)
    dates = set()
    for date in doc["dates"]:
        dates.update(lines(date["evidence"]))
    for ei, entry in enumerate(entries):
        for mi, measurement in enumerate(entry.get("measurements") or []):
            path = f"/entries/{ei}/measurements/{mi}"
            expression = measurement.get("expression")
            if not expression:
                continue
            ids = tuple(e for term in expression["terms"] for e in term["evidence"])
            cited = sorted(lines(ids))
            terms.update(cited)
            if ids:
                measurements[ids].append(path)
            if entry["kind"] == "calculation" and any(
                body.get(n) and CLOSURE.fullmatch(body[n][0]) for n in cited
            ):
                yield ("written_calculation", cited, path)
    for ids, paths in measurements.items():
        if len(paths) > 1:
            yield ("shared_terms", sorted(lines(ids)), ",".join(paths))
    if doc["coverage"]["status"] != "complete":
        return
    for line, tokens in body.items():
        if tokens and NUMERAL.fullmatch(tokens[0]) and line not in terms | dates:
            yield ("unmatched_number_line", [line], "")
    calendars = [d for d in doc["dates"] if d["kind"] == "calendar"]
    if len(calendars) != 1 or not body:
        return
    calendar = calendars[0]
    cited = lines(calendar["evidence"])
    if not cited or not any(MONTH.fullmatch(" ".join(body.get(n, ()))) or
                            YEAR.fullmatch(" ".join(body.get(n, ()))) for n in cited):
        return
    last = max(body)
    if max(cited) < last - 3:
        return
    attached = {calendar["id"]}
    changed = True
    while changed:
        before = len(attached)
        attached.update(d["id"] for d in doc["dates"] if d.get("base_ref") in attached)
        changed = len(attached) != before
    for i, entry in enumerate(entries):
        if not entry.get("measurements") or entry["kind"] == "calculation":
            continue
        if not any(a.get("ref") in attached and a["role"] == "document_date"
                   for a in entry.get("dates") or []):
            yield ("closing_date", sorted(lines(entry["evidence"]) | cited), f"/entries/{i}")


def formula_screen(body, mentions, roles):
    for line, tokens in body.items():
        text = " ".join(tokens)
        if MARKED.search(text):
            continue
        for key, (pattern, expected) in FORMULAS.items():
            if pattern.fullmatch(text):
                linked = set().union(*(roles[ref] for ref in mentions[line]))
                yield key, line, text, sorted(linked), expected in linked if expected else None


def write_csv(directory, name, columns, rows):
    with (directory / (name + ".csv")).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def run(graph, directory, excluded):
    profiles = []
    signatures = {}
    bodies = {}
    formula_rows = []
    scope_rows = []
    item_rows = []
    structure_rows = []
    for source, version, group, record, original in documents(graph):
        body = dict(numbered_lines(original))
        item = profile(source, version, group, record, list(body.items()))
        profiles.append(item)
        bodies[source] = tuple(body.values())
        signatures[source] = signature = make_signature(record)
        lines, mentions, roles = occurrences(record)
        for key, line, text, linked, hit in formula_screen(body, mentions, roles):
            formula_rows.append((source, group, key, line, text, "|".join(linked), hit))
        for key, cited, path in scope_screen(record, body, lines):
            scope_rows.append((source, group, key, ",".join(map(str, cited)), path))
        for ei, entry in enumerate(record["entries"]):
            for ii, obj in enumerate(entry.get("items") or []):
                if obj["native_term_id"]:
                    item_rows.append((source, group, f"/entries/{ei}/items/{ii}",
                                      obj["native_term_id"], str(obj["type_id"])))
        structure_rows.append((source, version, item.original, item.stratum, item.lines,
                               len(record["mentions"]), len(record["relations"]),
                               len(record["document"]["dates"]), len(record["qualifications"]),
                               signature["entries"], signature["measurements"]))
    write_sample(directory, profiles, excluded)
    write_csv(directory, "structure", ("source_id", "version_hash", "original_hash", "stratum",
              "lines", "mentions", "relations", "dates", "qualifications", "entries", "measurements"),
              sorted(structure_rows))
    write_csv(directory, "formulas", ("source_id", "cohort", "formula", "line", "text",
              "roles", "expected_role_present"), sorted(formula_rows))
    write_csv(directory, "items", ("source_id", "cohort", "pointer", "native_term_id", "type_id"),
              sorted(item_rows))
    write_csv(directory, "scope", ("source_id", "cohort", "screen", "lines", "pointers"),
              sorted(scope_rows))
    pairs = list(comparisons(bodies, signatures))
    write_csv(directory, "pairs", ("method", "left", "right", "common", "union", "differences"),
              ((method, left, right, common, union, "|".join(delta))
               for method, left, right, common, union, delta in pairs))
    exact_groups = defaultdict(list)
    for source, body in sorted(bodies.items()):
        if body:
            exact_groups[body].append(source)
    groups = [sources for sources in exact_groups.values() if len(sources) > 1]
    summary = {
        "exact_groups": len(groups),
        "exact_group_sources": sum(map(len, groups)),
        "largest_exact_group": max(map(len, groups), default=0),
        "documents": len(profiles),
        "cohorts": Counter(p.cohort for p in profiles),
        "excluded": sum(p.source in excluded for p in profiles),
        "strata": Counter(p.stratum for p in profiles),
        "scopes": Counter(row[2] for row in scope_rows),
        "scope_sources": {key: len({row[0] for row in scope_rows if row[2] == key})
                          for key in sorted({row[2] for row in scope_rows})},
        "formulas": Counter(row[2] for row in formula_rows),
        "formula_role_hits": Counter(row[2] for row in formula_rows if row[-1]),
        "pairs": Counter(row[0] for row in pairs),
        "pair_differences": {method: Counter(field for m, _, _, _, _, fields in pairs
                                             if m == method for field in fields)
                             for method in ("exact", "near")},
        "item_occurrences": len(item_rows),
        "item_types": Counter(row[-1] for row in item_rows),
    }
    (directory / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def read_frame(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    frame = {(r["draw"], int(r["position"])): r for r in rows}
    if len(frame) != len(rows) or len({r["source_id"] for r in rows}) != len(rows):
        raise ValueError("Repeated sample position or source")
    return frame


def current_holdout(frame, graph):
    """Keep the original draw and bind the chosen sources to their current records."""
    for (draw, _), row in frame.items():
        if draw != "holdout":
            continue
        source = row["source_id"]
        record = graph.evidence_record(source)
        original = graph._source_original(record)
        if hashlib.sha256(original).hexdigest() != row["original_hash"]:
            raise ValueError(f"{source}: changed witness on holdout")
        yield dict(row, version_hash=graph.record_envelope(source)["version_hash"])


def verify_inspections(directory, frame, graph):
    """Reconcile exact witnesses, version bindings and RFC6901 paths."""
    from girsu import resolve_pointer
    seen = set()
    counts = Counter()
    for path in sorted(directory.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            note = json.loads(line)
            key = note["draw"], note["position"]
            row = frame[key]
            if key in seen or any(note[k] != row[k] for k in ("source_id", "version_hash", "original_hash")):
                raise ValueError(f"{path}: duplicated or mismatched inspection {key}")
            seen.add(key)
            source = row["source_id"]
            counts[key[0], note["assessment"]] += 1
            resolved = graph.resolve_record_pointer(row["version_hash"], source_id=source, include_history=True)
            if resolved["target"] is None:
                raise ValueError(f"{source}: unavailable inspection version")
            record = resolved["value"]
            raw = graph._source_original(record)
            if hashlib.sha256(raw).hexdigest() != row["original_hash"]:
                raise ValueError(f"{source}: original mismatch")
            n = len(raw.decode().splitlines())
            spans = [tuple(map(int, segment.split("-"))) for segment in note["lines"].split(",")]
            if not all(len(span) <= 2 and 1 <= span[0] <= span[-1] <= n for span in spans):
                raise ValueError(f"{source}: invalid lines")
            for pointer in note["pointers"]:
                resolve_pointer(record, pointer)
    return counts, set(frame) - seen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory for generated results")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--exclude", type=Path, action="append", default=[], help="CSV with previously sampled source_id values")
    parser.add_argument("--inspections", type=Path, help="directory of version-bound reading notes")
    parser.add_argument("--frame", type=Path, help="verify a pinned draw without recomputing the screens")
    parser.add_argument("--current-holdout", action="store_true", help="bind reserved positions to current versions")
    args = parser.parse_args()
    if args.current_holdout and not args.frame:
        parser.error("--current-holdout requires --frame")
    if args.frame and args.exclude:
        parser.error("--frame already fixes the excluded population")
    excluded = set()
    for path in args.exclude:
        with path.open(encoding="utf-8", newline="") as stream:
            excluded.update(row["source_id"] for row in csv.DictReader(stream))
    args.directory.mkdir(parents=True, exist_ok=True)
    graph = Graph(args.root)
    if args.frame:
        frame = read_frame(args.frame)
    else:
        print(json.dumps(run(graph, args.directory, excluded), sort_keys=True))
        frame = read_frame(args.directory / "sample.csv")
    if args.current_holdout:
        rows = list(current_holdout(frame, graph))
        if not rows:
            raise ValueError("No reserved sources in this draw")
        write_csv(args.directory, "holdout", tuple(rows[0]), (row.values() for row in rows))
        frame.update({("holdout", int(row["position"])): row for row in rows})
    if args.inspections:
        counts, missing = verify_inspections(args.inspections, frame, graph)
        print("Inspection outcomes", counts)
        print("Uninspected positions", sorted(missing))


if __name__ == "__main__":
    main()
