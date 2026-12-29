"""Reproduce the supplemental, stratified inspection of written-unit citations."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SEED = "girsu-final-literal-unit-citations-v1"


def rows(path):
    return [json.loads(b) for b in path.read_bytes().splitlines()]


def exclusions():
    return {r["source_id"] for part in ("fresh", "inspections")
            for r in rows(HERE / part / "draw.jsonl")}


def draw(events):
    used = exclusions()
    groups = defaultdict(list)
    for event in events:
        sid, version, term, measure, line, pos, unit, adjacent, extend = event
        if sid not in used:
            groups[unit, adjacent, extend].append(event)
    if len(groups) != 12:
        raise ValueError("unexpected citation strata")

    def rank(event):
        sid, _, term, *_ = event
        return sha256(f"{SEED}|{sid}|{term}".encode()).digest(), sid, term

    result = []
    for group in sorted(groups, key=lambda g: (len(groups[g]), g)):
        start = len(result)
        for event in sorted(groups[group], key=rank):
            if event[0] not in used:
                used.add(event[0])
                result.append(event)
            if len(result) == start + 3:
                break
        if len(result) != start + 3:
            raise ValueError(f"short stratum {group}")
    return result


def events(root, graph):
    from maintenance.validator import local_index
    plans = rows(root / "maintenance/evidence/unit_citations.jsonl")
    pending = {sid: (v, plan) for sid, v, plan in plans}
    if len(plans) != len(pending):
        raise ValueError("repeated source")
    for row in graph.rows("records"):
        sid = row["source_id"]
        if sid not in pending:
            continue
        predecessor, plan = pending.pop(sid)
        obj = json.loads(row["record_json"])
        index = local_index(obj)
        if obj["document"]["supersedes"]["sha256"] != predecessor:
            raise ValueError(f"{sid} wrong prior version")
        for term, measure, n, p, extend in plan:
            ref, sign = index[term]["evidence"]
            span, = index[ref]["spans"]
            if span["line"] != n or index[sign]["spans"] != [
                    dict(line=n, token_start=p, token_end=p + 1)]:
                raise ValueError(f"{sid} wrong token")
            yield [sid, predecessor, term, measure, n, p, index[term]["unit"],
                   span["token_end"] == p, extend]
    if pending:
        raise ValueError("unaccounted sources")


def check(root):
    sys.path.insert(0, str(root))
    from girsu import Graph
    from maintenance.storage import digest, require
    from maintenance.validator import line_tokens, source_lines

    graph = Graph(root)
    notes = rows(HERE / "unit_readings.jsonl")
    for position, (event, note) in enumerate(zip(draw(events(root, graph)), notes, strict=True), 1):
        sid, previous, term, _, n, pos, unit, _, _ = event
        require(note["position"] == position and note["event"] == event, f"{sid} changed draw")
        raw = graph.evidence_record_bytes(sid)
        b = graph._source_original(json.loads(raw))
        require(note["current"] == digest(raw) and note["original"] == digest(b)
                and line_tokens(source_lines(b)[n - 1])[pos] == unit, f"{sid} sign or binding")
        require(note["reader"] and note["expectation"].strip() and note["note"].strip()
                and note["result"] in {"supported", "qualified"}, f"{sid} unresolved check")
        prior = graph.resolve_record_pointer(previous, source_id=sid, include_history=True)
        require(prior["target"] and prior["value"]["document"]["source_id"] == sid,
                f"{sid} missing prior version")
    print(f"Verified {len(notes)} written-unit readings in 12 strata")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
