"""Rebind the restricted discovery inspection and its documented follow-up."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from frame_checks import checked_sources, snapshot
from girsu import Graph, resolve_pointer
from maintenance import review, selection
from maintenance.consistency import numbered_lines
from maintenance.storage import digest, encode, require, rows

HERE = Path(__file__).resolve().parent
READERS = ("cedar", "fir", "larch", "pine")


def indexed(path, key):
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        obj = json.loads(line)
        require(obj[key] not in result, f"duplicate {obj[key]} in {path}")
        result[obj[key]] = obj
    return result


def readings():
    notes = {}
    for reader in READERS:
        file = HERE / "readings" / reader
        batch = indexed(file.with_suffix(".jsonl"), "position")
        first = file.with_suffix(".source.txt").read_text(encoding="utf-8").splitlines()
        require(len(first) == len(batch) == 10, reader)
        for line, pos in zip(first, batch):
            number, expectation = line.split(maxsplit=1)
            require(int(number) == pos and expectation.strip() and pos not in notes, reader)
            notes[pos] = batch[pos]
    return notes


def payload(graph, sid, version, original):
    target = graph.resolve_record_pointer(version, source_id=sid, include_history=True)
    require(target["target"] is not None, f"{sid} missing {version}")
    record = target["value"]
    require(graph._source_original(record) == original, f"{sid} changed witness")
    review.bindings(sid, version, encode(record), original)
    return record


def check(base, controls, release):
    refs, _, _, _, order = snapshot(base, controls, 0)
    notes = readings()
    with (HERE / "holdout.csv").open(encoding="utf-8") as file:
        draw = list(csv.DictReader(file))
    require(len(draw) == len(order) == 40 and notes.keys() == set(range(1, 41)), "draw size")
    graph = Graph(base)
    selected = indexed(HERE / "selections.jsonl", "source_id")
    decisions = indexed(HERE / "decisions.jsonl", "source_id")
    cut = json.loads((HERE / "map52.json").read_bytes())
    require(selected.keys() == decisions.keys() <= cut.keys() <= set(order), "follow-up scope")
    final = Graph(release)
    sources = [r for r in rows(release, "sources") if r["source_id"] in order]
    changed = list(checked_sources(sources, {s: refs[s] for s in order}))
    heads = {r["source_id"]: r["current_version_hash"] for r in sources}
    steps = {r["source_id"]: {step["version_hash"]: step for step in
             r["ledger"].get("maintenance", {}).get("steps", [])} for r in sources}
    reviews = [r for r in rows(release, "reviews") if r["source_id"] in decisions]

    for pos, sid in enumerate(order, 1):
        note = notes[pos]
        start, witness = refs[sid][:2]
        expected = dict(draw="holdout", position=str(pos), source_id=sid,
                        version_hash=start, original_hash=witness)
        require(draw[pos-1] == expected and all(str(note[k]) == v for k, v in expected.items()),
                f"{sid} mismatched draw or observation")
        record = graph.evidence_record(sid)
        original = graph._source_original(record)
        require(digest(original) == witness, f"{sid} original")
        review.bindings(sid, start, encode(record), original)
        review.span_lines(note["lines"], len(original.decode().splitlines()))
        require(note["pointers"] and note["note"].strip() and note["check"].strip(), sid)
        for pointer in note["pointers"]:
            require(pointer.startswith("/"), sid)
            resolve_pointer(record, pointer)

        before, head, atf = cut.get(sid, [start, start, witness])
        require((before, atf) == (start, witness), f"{sid} candidate binding")
        require(head == start or head in steps[sid], f"{sid} candidate outside ledger")
        payload(final, sid, start, original)
        candidate = payload(final, sid, head, original)
        payload(final, sid, heads[sid], original)
        if sid in {"P109071", "P110426"}:
            for pointer in note["pointers"]:
                if pointer != "/document/dates":
                    require(resolve_pointer(record, pointer) == resolve_pointer(candidate, pointer),
                            f"{sid} retained reading changed at {pointer}")
        if sid == "P316072":
            require("rel8" in candidate["relations"][8]["scope_refs"], "missing jurisdiction scope")
        if sid in selected:
            choice = selected[sid]
            decision = decisions[sid].copy()
            version = choice["version_hash"]
            reviewed = payload(final, sid, version, original)
            require(reviewed["document"]["supersedes"]["sha256"] == start, sid)
            require(decision["version_hash"] == version and decision["verdict"] == "sound"
                    and selection.reviewed([decision], choice["author"]), sid)
            bound = review.fresh(decision.pop("reviewer"), decision, encode(reviewed), original)
            require(bound in reviews, f"{sid} review absent")
            step = steps[sid][version]
            require(step["kind"] == "research" and all(step[k] == choice[k]
                    for k in ("author", "reason")), f"{sid} selection absent")

    parallels = indexed(HERE / "parallels.jsonl", "source_id")
    require(len(parallels) == 12, "closeout parallels")
    for sid, case in parallels.items():
        raw = graph.evidence_record_bytes(sid)
        original = graph._source_original(json.loads(raw))
        require(digest(raw) == case["version_hash"] and digest(original) == case["original_hash"]
                and original.decode().splitlines()[case["line"]-1] == case["atf"],
                f"{sid} closeout witness")

    cases = (HERE / "ba-na-ti.jsonl").read_text(encoding="utf-8").splitlines()
    require(len(cases) == 17, "comparative extract")
    for line in cases:
        sid, number, phrase, *_, previous, following = json.loads(line)
        text = graph._source_original(graph.evidence_record(sid)).decode()
        n = int(number)
        lines = text.splitlines()
        require(" ".join(dict(numbered_lines(text))[n]) == phrase
                and lines[n-2] == previous and lines[n] == following, f"{sid} comparative lines")

    print("Initial readings", dict(Counter(n["assessment"] for n in notes.values())))
    print("Bound", len(notes), "sources,", len(cases), "comparative lines,", len(parallels), "closeout lines,")
    print(len(selected), "reviewed successors,", len(cut), "candidate changes")
    print("Release changes", len(changed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("controls", type=Path)
    parser.add_argument("release", type=Path)
    check(**vars(parser.parse_args()))
