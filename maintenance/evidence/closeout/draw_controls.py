"""Replay the 12 e000b36 controls using a checkout that retains their histories."""
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys

ROOT = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))  # Load the specified checkout.
from girsu import Graph, resolve_pointer  # noqa: E402
from maintenance.storage import digest, encode, require, rows  # noqa: E402

# These commitments come from e000b367fd3edccefa36da26b50bd276ebc6491f.
# The CSV saves the step count and review flag for each then-current source.
# Reproduce it from that checkout by joining sources to reviews by source_id,
# selecting current sources and sorting by source_id. Flags are decimal 0/1.
FRAME = "a3ae8e589d284d74349bdc95dbbc2c8df8cbb079a425baa97126305e840d29fb"
HEADS = "83cf7ddd6a6958f9dea9db8a50a13990d44dc33ea34e18b46effb2a934e6a449"
POOL = "e780c2237fd1735f4dcf8f6b88a7d6f7a146d1365eb2d8dfac901e005dd6a2cc"
NOTES = "30ffd5a38961dfb2ecde44b53d4aeec13fc1c79dfd5a7d26f408c8b890506d60"


def historical_heads():
    raw = gzip.decompress((HERE / "control_frame.csv.gz").read_bytes())
    require(digest(raw) == FRAME, "changed e000b36 frame")
    cutoff = {r["source_id"]: (int(r["steps"]), bool(int(r["reviewed"])))
              for r in csv.DictReader(io.StringIO(raw.decode()))}
    reviewed = {r["source_id"] for r in rows(ROOT, "reviews")}
    current = {r["source_id"]: (r["version_hash"], r["original_hash"])
               for r in rows(ROOT, "records") if r["current"]}
    heads = {}
    excluded = set()
    for row in rows(ROOT, "sources"):
        sid = row["source_id"]
        if sid not in cutoff:
            continue
        count, has_review = cutoff.pop(sid)
        steps = row["ledger"].get("maintenance", {}).get("steps", [])
        head, original = current[sid]
        require(head == row["current_version_hash"] and count <= len(steps),
                f"{sid}: missing selection or historical steps")
        if steps:
            require(steps[-1]["version_hash"] == head, f"{sid}: wrong ledger head")
        if count < len(steps):
            head = steps[count]["predecessor"]
        if count:
            require(steps[count - 1]["version_hash"] == head, f"{sid}: wrong cutoff")
        if has_review:
            require(sid in reviewed, f"{sid}: missing historical review")
        if count or has_review:
            excluded.add(sid)
        heads[sid] = (head, original)
    require(not cutoff and digest(encode(heads)) == HEADS, "changed e000b36 selections")
    return heads, excluded


def frame():
    heads, excluded = historical_heads()
    evidence = ROOT / "maintenance/evidence"
    for name in ("excluded", "sample", "holdout", "prior_readings"):
        with (evidence / f"inspections/{name}.csv").open(encoding="utf-8") as f:
            excluded.update(row["source_id"] for row in csv.DictReader(f))
    with (evidence / "interventions.jsonl").open(encoding="utf-8") as f:
        excluded.update(json.loads(row)["source_id"] for row in f)
    pool = {sid: value for sid, value in heads.items() if sid not in excluded}
    require(len(pool) == 3253 and digest(encode(pool)) == POOL, "changed control population")
    return pool


def rank(sid):
    return hashlib.sha256(f"girsu-1.2-checkout-control|{sid}".encode()).hexdigest()


# Fixed before reading. These candidates figured in earlier targeted searches.
SKIP = frozenset("""
P201258 P203464 P455743 P206569 P456621 P203864 P131475
P457174 P455509 P204693 P127934 P111170 P207599 P131278
""".split())


def controls():
    pool = frame()
    ordered = sorted(pool, key=rank)
    selected = [s for s in ordered if s not in SKIP][:12]
    require(len(selected) == 12 and set(ordered[:26]) == set(selected) | SKIP,
            "changed pre-reading exclusions")
    for sid in selected:
        yield ordered.index(sid) + 1, sid, *pool[sid]


def check():
    graph = Graph(ROOT)
    notes = (HERE / "controls.jsonl").read_bytes()
    require(digest(notes) == NOTES, "changed original control notes")
    for draw, note in zip(controls(), map(json.loads, notes.splitlines()), strict=True):
        rank, sid, version, original = draw
        actual = tuple(note[k] for k in ("rank", "source_id", "version_hash", "original_hash"))
        require(draw == actual, f"{sid}: changed draw or evidence binding")
        if graph.record_envelope(sid)["version_hash"] == version:
            raw = graph.evidence_record_bytes(sid)
        else:
            saved = graph._history(version, sid)
            require(saved is not None, f"{sid}: unavailable historical selection")
            raw = saved["record_json"].encode()
        record = json.loads(raw)
        witness = graph._source_original(record)
        require((digest(raw), digest(witness)) == (version, original), f"{sid}: hash mismatch")
        resolve_pointer(record, note["pointer"])
        for part in note["lines"].split(","):
            limits = [int(n) for n in part.split("-")]
            require(len(limits) <= 2 and 1 <= limits[0] <= limits[-1] <= len(witness.decode().splitlines()),
                    f"{sid}: invalid physical line range")
        print(rank, sid, note["outcome"])


if __name__ == "__main__":
    check()
