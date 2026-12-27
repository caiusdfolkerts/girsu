"""Reproduce the stratified reading and successive fresh draws against exact witnesses."""

import csv
import json
from pathlib import Path

from girsu import Graph
from . import consistency, interventions, provenance, registry
from .storage import require, rows

ROUNDS = 4
BATCH = 40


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


def fresh_draw(profiles, excluded, size=BATCH):
    """Skip prior readings in the frozen random order, without hand-picking replacements."""
    eligible = [p for p in profiles if p.source not in excluded]
    eligible.sort(key=lambda p: consistency.rank("girsu-v1.2-holdout-02", p.source))
    require(len(eligible) >= size, "insufficient unseen sources")
    return eligible[:size]


def final_frame(directory, profiles, initial):
    excluded = _excluded(directory / "excluded.csv")
    frame = {k: row for k, row in initial.items() if k[0] == "reading"}
    excluded.update(row["source_id"] for row in frame.values())
    prior = {n: [] for n in range(1, ROUNDS + 1)}
    for row in _csv(directory / "prior_readings.csv"):
        number = int(row["round"])
        require(number in prior and row["basis"] in {"review", "named", "targeted"},
                "invalid exclusion")
        prior[number].append(row["source_id"])
    held = consistency.read_frame(directory / "holdout.csv")
    pending = {item.source for item in profiles} - excluded
    require(len(held) == ROUNDS * BATCH, "incomplete fresh inspection frame")
    for number, removals in prior.items():
        for sid in removals:
            require(sid in pending, f"{sid}: repeated, unknown or previously inspected exclusion")
            excluded.add(sid)
            pending.remove(sid)
        for pos, item in enumerate(fresh_draw(profiles, excluded), 1 + (number - 1) * BATCH):
            row = held.get(("holdout", pos))
            require(row and row["source_id"] == item.source and row["original_hash"] == item.original,
                    f"holdout {pos} does not reproduce")
            excluded.add(item.source)
            pending.remove(item.source)
    return {**frame, **held}


def selected_chain(graph, source_id):
    source = graph.source(source_id)
    steps = source["ledger"].get("maintenance", {}).get("steps", [])
    return [provenance.baseline_source(source)["current_version_hash"],
            *(step["version_hash"] for step in steps)]


def followups(directory, graph):
    """A sample finding needs a traceable resolution, including a reason for dissent."""
    problems = {}
    for path in directory.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            note = json.loads(line)
            require(note["assessment"] in {"defect", "divergent", "qualified", "supported", "unresolved"}
                    and note["note"].strip() and note["check"].strip() and note["pointers"],
                    f"incomplete inspection in {path}")
            problems[note["source_id"]] = note
    outcomes = {}
    for row in _csv(directory / "followups.csv"):
        sid = row["source_id"]
        require(sid in problems, f"{sid}: unexpected or repeated sample resolution")
        note = problems.pop(sid)
        old = note["version_hash"]
        new, result = row["version_hash"], row["result"]
        change = "clarified" if note["assessment"] == "unresolved" else "corrected"
        require(row["resolution"].strip() and result in {change, "reconsidered"}
                and (result != change or old != new), f"{sid}: missing resolution")
        chain = selected_chain(graph, sid)
        require(new in chain and old in chain and chain.index(new) >= chain.index(old),
                f"{sid}: resolution outside the selected chain")
        outcomes[result] = outcomes.get(result, 0) + 1
    outstanding = [s for s, note in problems.items() if note["assessment"] in {"defect", "unresolved"}]
    require(not outstanding, f"unresolved sample findings: {sorted(outstanding)}")
    return outcomes


def validate(root):
    directory = Path(root) / "maintenance/evidence/inspections"
    profiles = list(baseline_profiles(root))
    initial = original_frame(directory, profiles)
    frame = final_frame(directory, profiles, initial)
    graph = Graph(root)
    counts, missing = consistency.verify_inspections(directory, frame, graph)
    require(not missing, f"unassessed sample positions: {sorted(missing)}")
    for row in frame.values():
        sid = row["source_id"]
        require(row["version_hash"] in selected_chain(graph, sid), f"{sid}: unselected sample version")
    results = {draw: {label: n for (group, label), n in counts.items() if group == draw}
               for draw in ("reading", "holdout")}
    reserved = {row["source_id"] for (draw, _), row in initial.items() if draw == "holdout"}
    first = {frame["holdout", i]["source_id"] for i in range(1, BATCH + 1)}
    separate = interventions.validate(root, {row["source_id"] for row in frame.values()})
    return dict(results, followups=followups(directory, graph), replacements=len(first - reserved),
                interventions=separate)


if __name__ == "__main__":
    print(json.dumps(validate(Path(__file__).resolve().parents[1]), sort_keys=True))
