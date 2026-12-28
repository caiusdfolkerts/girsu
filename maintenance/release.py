"""Rebuild or independently verify the complete portable corpus."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import nullcontext
import json
from pathlib import Path
import shutil
import sys

from girsu import GRAPH_DATASETS, SOURCE_DATASETS, Graph, manifest_paths, resolve_pointer
from . import (assessments, comparisons, coverage, defaults, derive, graph, inspections, links,
               provenance, receipts, registry, review, selection, storage)
from .storage import decode, encode, require, rows, write_json

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.2.0"
STATIC = ("originals", "catalogue", "availability", "aliases")
REPORTS = ("SOURCE_CERTIFICATE.json", "graph/certificate.json", "KNOWN_ENCODING_ISSUES.json",
           "VALIDATION.json", "MECHANICAL_REPORTS.jsonl.gz", "PROJECTION_CHANGES.jsonl.gz")


def physical(root):
    """The file manifest alone cannot establish that an index points to the right rows."""
    counts = {}
    expected = {"data/" + name for name in REPORTS}
    for name in sorted(SOURCE_DATASETS | GRAPH_DATASETS):
        folder = storage.folder(root, name)
        counts[name] = storage.verify_parts(root, name)
        indexes = ("manifest.json", "index.json.gz") if name in GRAPH_DATASETS else ("index.json",)
        expected.update((folder / f).relative_to(root).as_posix() for f in indexes)
        expected.update(f.relative_to(root).as_posix() for f in folder.glob("part-*.jsonl.gz"))
    # Reports are generated after the tables. Verification checks those files separately.
    actual = {f for f in manifest_paths(root) if f.startswith("data/")}
    require(not actual - expected, f"unexpected data files: {sorted(actual - expected)}")
    return counts


def population(root):
    counts = coverage.reconcile(Graph(root))
    expected = {"research": coverage.SCOPES["research"], "blocked": len(coverage.SURFACES)}
    require(counts["now_current_by_scope"] == expected,
            "admitted an excluded source or missed an eligible one")
    require(counts["current"] + counts["without_current"] == counts["registered"],
            "inconsistent registered population")
    return counts


def addressed_options(root):
    """Follow each originally invalid option by stable ID across revisions."""
    original = decode((provenance.BASE / "KNOWN_ENCODING_ISSUES.json").read_bytes())
    reader = Graph(root)
    fixed = []
    for issue in original["issues"]:
        sid = issue["source_id"]
        old = reader.resolve_record_pointer(issue["version_hash"], issue["qualification_pointer"],
                                            sid, include_history=True)
        require(old["target"] and old["target"]["dataset"] == "history", f"{sid}: missing former set")
        q = old["value"]
        suffix = issue["option_pointer"].removeprefix(issue["qualification_pointer"])
        require(resolve_pointer(q, suffix)["id"] == issue["option_id"], f"{sid}: old option ID")
        current = reader.record_envelope(sid)
        record = json.loads(current["record_json"])
        i, = (i for i, item in enumerate(record["qualifications"]) if item["id"] == q["id"])
        options = record["qualifications"][i]["alternatives"]["options"]
        j, = (j for j, opt in enumerate(options) if opt["id"] == issue["option_id"])
        fixed.append(dict(source_id=sid, version_hash=current["version_hash"],
                          qualification_id=q["id"], option_id=issue["option_id"],
                          option_pointer=f"/qualifications/{i}/alternatives/options/{j}"))
    sets = {(f["source_id"], f["qualification_id"]) for f in fixed}
    require(len(sets) == original["sets"] == 8 and len(fixed) == original["options"] == 13
            and len({(f["source_id"], f["option_pointer"]) for f in fixed}) == 13,
            "original option population")
    return dict(sets=0, options=0, issues=[], retained_options=fixed,
                baseline="maintenance/evidence/baseline/KNOWN_ENCODING_ISSUES.json")


def apply_changes(store, directory):
    """Import exact revisions and explicit assessments. No decision is inferred."""
    for path in sorted((directory / "versions").glob("*.json")):
        row = selection.envelope(path.read_bytes())
        require(path.stem == row["version_hash"], f"version file mismatch: {path.name}")
        store.retain(row)
    for line in (directory / "decisions.jsonl").read_bytes().splitlines():
        decision = decode(line)
        store.decide(decision.pop("reviewer"), decision)
    selected = set()
    for line in (directory / "selections.jsonl").read_bytes().splitlines():
        choice = decode(line)
        row = store.archive[choice["version_hash"]]
        require(choice["source_id"] == row["source_id"], "selection source mismatch")
        store.select(row, choice["author"], choice["reason"])
        selected.add(row["source_id"])
    return selected


def prepare(store, changes):
    """Replay changes before checking the versions chosen for publication."""
    selected = apply_changes(store, changes) if changes else ()
    store.normalize()
    store.amend()
    # A reviewed revision can itself have a pinned encoding successor.
    # Check the final selection before writing any revised corpus tables.
    for sid in sorted(selected):
        row = store.records[sid]
        selection.check_publication(row, store.witness(row))


def rebuild(base, output, changes=None):
    """Only materialize in a new, disjoint directory. Never replace the input tree."""
    base, output = base.resolve(), output.resolve()
    require(not output.is_relative_to(base) and not base.is_relative_to(output),
            "build in a separate directory")
    output.mkdir(parents=True, exist_ok=False)
    for name in manifest_paths(base):
        if not name.startswith("data/"):
            (output / name).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(base / name, output / name)
    data = output / "data"
    data.mkdir()
    shutil.copyfile(base / "data/PROJECTION_CHANGES.jsonl.gz", data / "PROJECTION_CHANGES.jsonl.gz")
    for name in STATIC:
        storage.write_dataset(output, name, rows(base, name))
    store = selection.Inventory(base)
    prepare(store, changes)
    for name, stream in store.tables():
        storage.write_dataset(output, name, stream)
    del store
    for name, count in derive.rebuild(output):
        print(f"Built {name} ({count:,} rows)", file=sys.stderr, flush=True)


def checks(root, *, jobs, write):
    tasks = {
        "mechanical": (receipts.validate, {"write": write}),
        "graphs": (graph.validate, {}),
        "pointers": (links.validate, {}),
        "tables": (physical, {}),
        "defaults": (defaults.validate, {}),
        "policy": (links.default_policy, {}),
        "registry": (registry.validate, {"semantics": False}),
        "population": (population, {}),
        "provenance": (provenance.validate, {}),
        "selection": (selection.validate, {}),
        "reviews": (review.validate, {}),
        "dispositions": (assessments.validate, {}),
        "drafts": (assessments.drafts, {}),
        "inspections": (inspections.validate, {}),
        "comparisons": (comparisons.validate, {}),
    }
    results = {}
    with (ProcessPoolExecutor(jobs) if jobs > 1 else nullcontext()) as pool:
        if pool:
            pending = {pool.submit(fn, root, **kwargs): name
                       for name, (fn, kwargs) in tasks.items()}
            finished = ((pending[f], f.result()) for f in as_completed(pending))
        else:
            finished = ((name, fn(root, **kwargs)) for name, (fn, kwargs) in tasks.items())
        for name, result in finished:
            results[name] = result
            print(f"Checked {name}", file=sys.stderr, flush=True)
    return {name: results[name] for name in tasks}


def reconcile(result):
    tables = result["tables"]
    records = result["registry"]
    require(result["graphs"] == {k: tables[k] for k in GRAPH_DATASETS}, "graph row counts")
    require(records["records"] == result["defaults"] == tables["default_records"]
            == tables["records"] == tables["connected"] == tables["shared_incidences"]
            == result["pointers"]["connected"]["records"], "record population mismatch")
    require(records["current"] == result["policy"]["current"]["records"]
            == result["population"]["current"], "current population mismatch")
    compared = result["comparisons"]["sources"]
    require(compared["paired"] + compared["added"] == records["current"]
            and compared["unselected"] == result["population"]["without_current"]
            and compared["added"] == sum(result["population"]["now_current_by_scope"].values())
            and sum(compared.values()) == tables["sources"], "comparison population mismatch")
    current, archival = records["current_objects"], records["archival_objects"]
    decisions = result["policy"]["decisions"]
    require(current["alternative_sets"] + archival.get("alternative_sets", 0) ==
            decisions.get("typed_selected", 0) + decisions.get("typed_held", 0),
            "canonical and default alternative populations disagree")
    citations = result["pointers"]["documentary"]
    require(current["supporting_sources"] + archival.get("supporting_sources", 0) ==
            citations["exact"] + citations["unresolved"], "documentary citation population mismatch")
    require(tables["reviews"] == result["reviews"]["fresh_decisions"], "review count")
    for key in ("records", "history"):
        require(tables[key] == result["mechanical"]["reports"][key], f"missing {key} receipts")
    for key in SOURCE_DATASETS - {"reviews", "default_records"}:
        require(tables[key] == records["catalogue_only" if key == "catalogue" else key],
                f"registry count for {key}")


def upstream():
    base = decode((provenance.BASE / "SOURCE_CERTIFICATE.json").read_bytes())
    return {key: base[key] for key in ("source_database_sha256", "source_release_commit")}


def certify(root, *, jobs=1, write=False):
    """Write certificates only on a fresh build. Compare them on a separate verification."""
    data = root / "data"
    inventory = root / "MANIFEST.json"
    if write:
        require(not inventory.exists(), "refusing to overwrite an existing manifest")
        write_json(data / "SOURCE_CERTIFICATE.json", upstream())
        write_json(inventory, storage.manifest(root))
    else:
        Graph(root).verify()
    result = checks(root, jobs=jobs, write=write)
    reconcile(result)
    reports = {
        "SOURCE_CERTIFICATE.json": dict(version=VERSION, **upstream(), counts=result["registry"],
                                        coverage=result["population"], changes=result["selection"]),
        "graph/certificate.json": dict(version=VERSION, **upstream(), rows=result["graphs"],
                                       checks=result["pointers"]),
        "KNOWN_ENCODING_ISSUES.json": addressed_options(root),
        "VALIDATION.json": dict(version=VERSION, **result),
    }
    for name, expected in reports.items():
        path = data / name
        raw = (json.dumps(expected, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
               + "\n").encode()
        if write:
            path.write_bytes(raw)
        else:
            require(path.read_bytes() == raw, f"stale or invalid {name}")
    manifest = storage.manifest(root)
    if write:
        write_json(inventory, manifest)
    require(encode(decode(inventory.read_bytes())) == encode(manifest), "manifest differs")
    final = Graph(root).verify()
    return dict(version=VERSION, **final, manifest_sha256=storage.digest(inventory.read_bytes()),
                population=result["population"], reviews=result["dispositions"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify", help="recompute and compare all stored outputs and checks")
    build = sub.add_parser("rebuild", help="produce a new checkout from version-bound evidence")
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--changes", type=Path, help="directory with reviewed revisions")
    for command in (verify, build):
        command.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    writing = args.command == "rebuild"
    if writing:
        rebuild(ROOT, args.output, args.changes)
    print(json.dumps(certify(args.output if writing else ROOT, jobs=args.jobs, write=writing),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
