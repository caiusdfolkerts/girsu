"""Reproduce the two reading frames against preserved versions and exact witnesses."""

import csv
import json
from pathlib import Path

from girsu import Graph
from . import consistency, provenance, registry
from .storage import require, rows


def baseline_profiles(root):
    """Sample from the original population even after corrections to selected records."""
    ledgers = {}
    for row in rows(root, "sources"):
        original = provenance.baseline_source(row)
        if original["current_version_hash"]:
            ledgers[original["current_version_hash"]] = consistency.cohort(original["ledger"])
    witnesses, _ = registry.originals(root)
    for dataset in ("records", "history"):
        for row in rows(root, dataset):
            version = row["version_hash"]
            if version not in ledgers:
                continue
            sid = row["source_id"]
            text = witnesses[sid, row["original_hash"]].decode()
            yield consistency.profile(sid, version, ledgers.pop(version),
                                      json.loads(row["record_json"]),
                                      list(consistency.numbered_lines(text)))
    require(not ledgers, "missing original selection in reading frame")


def _csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _excluded(path):
    data = _csv(path)
    sources = {r["source_id"] for r in data}
    require(len(sources) == len(data), f"duplicate exclusion in {path}")
    return sources


def original_frame(directory, profiles):
    excluded = _excluded(directory / "excluded.csv")
    frame = consistency.read_frame(directory / "sample.csv")
    expected = list(consistency.sample(profiles, excluded))
    require(len(frame) == len(expected) and all(
        tuple(frame[draw, position].values()) == tuple(map(str, (draw, batch, position, *detail)))
        for draw, batch, position, *detail in expected), "initial draw does not reproduce")
    return frame


def fresh_draw(profiles, excluded, size=40):
    """Skip prior readings in the frozen random order, without hand-picking replacements."""
    eligible = [p for p in profiles if p.source not in excluded]
    eligible.sort(key=lambda p: consistency.rank("girsu-v1.2-holdout-02", p.source))
    require(len(eligible) >= size, "insufficient unseen sources")
    return eligible[:size]


def final_frame(directory, profiles, initial):
    exclusions = _excluded(directory / "excluded.csv") | _excluded(directory / "prior_readings.csv")
    frame = {k: row for k, row in initial.items() if k[0] == "reading"}
    exclusions.update(row["source_id"] for row in frame.values())
    held = consistency.read_frame(directory / "holdout.csv")
    require(len(held) == 40, "expected 40 fresh inspections")
    for pos, item in enumerate(fresh_draw(profiles, exclusions), 1):
        row = held["holdout", pos]
        require(row["source_id"] == item.source and row["original_hash"] == item.original,
                f"holdout {pos} does not reproduce")
    return {**frame, **held}


def followups(directory, graph):
    """A sample finding needs a traceable resolution, including a reason for dissent."""
    problems = {}
    for path in directory.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            note = json.loads(line)
            require(note["assessment"] in {"defect", "divergent", "qualified", "supported", "unresolved"}
                    and note["note"].strip() and note["check"].strip() and note["pointers"],
                    f"incomplete inspection in {path}")
            if note["assessment"] in {"defect", "unresolved"}:
                problems[note["source_id"]] = note
    outcomes = {}
    for row in _csv(directory / "followups.csv"):
        sid = row["source_id"]
        require(sid in problems, f"{sid}: unexpected or repeated sample resolution")
        note = problems.pop(sid)
        old = note["version_hash"]
        new, result = row["version_hash"], row["result"]
        change = "corrected" if note["assessment"] == "defect" else "clarified"
        require(row["resolution"].strip() and result in {change, "reconsidered"}
                and (result != change or old != new), f"{sid}: missing resolution")
        source = graph.source(sid)
        steps = source["ledger"].get("maintenance", {}).get("steps", [])
        chain = [provenance.baseline_source(source)["current_version_hash"],
                 *(step["version_hash"] for step in steps)]
        require(new in chain and old in chain and chain.index(new) >= chain.index(old),
                f"{sid}: resolution outside the selected chain")
        outcomes[result] = outcomes.get(result, 0) + 1
    require(not problems, f"unresolved sample findings: {sorted(problems)}")
    return outcomes


def validate(root):
    directory = Path(root) / "maintenance/evidence/inspections"
    profiles = list(baseline_profiles(root))
    initial = original_frame(directory, profiles)
    frame = final_frame(directory, profiles, initial)
    graph = Graph(root)
    counts, missing = consistency.verify_inspections(directory, frame, graph)
    require(not missing, f"unassessed sample positions: {sorted(missing)}")
    results = {draw: {label: n for (group, label), n in counts.items() if group == draw}
               for draw in ("reading", "holdout")}
    return dict(results, followups=followups(directory, graph), replacements=sum(
        row["source_id"] != initial[k]["source_id"] for k, row in frame.items()))
