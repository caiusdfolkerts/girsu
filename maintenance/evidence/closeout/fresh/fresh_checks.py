"""One fixed fresh-frame inspection, separate from the successive outcome blocks.

Run with a verified release checkout, frame_checks.py and its families.py on sys.path.
"""
from collections import Counter
import csv
from pathlib import Path

from girsu import Graph
from maintenance import consistency, defaults, review, selection
from maintenance.storage import canonical, digest, encode, require, rows
from frame_checks import snapshot

SEED = "girsu-1.2-e000b36-fresh-source-first-final-40-v1"
NAME = "fresh-source-first-final"
PROTOCOL = "b58d9cf9ebcf6a1b6cef407de3cb7c453a46ba55df274111fb042aa404eb2e24"
SIZE = 40
DRAW = "draw position source_id version_hash original_hash".split()
NOTE = DRAW + "lines pointers assessment check note reader expectation".split()
FINAL = NOTE + "decision category adjudication successor effective_hash".split()
FILES = ("protocol.json", "formal.txt", "extra.txt", "freeze.json",
         "draw.jsonl", "packets.sha256", "resolved.jsonl", "delta.jsonl", "returned.jsonl")


def read_rows(path):
    return [canonical(line) for line in path.read_bytes().splitlines(True)]


def ids(path):
    raw = path.read_bytes()
    items = raw.decode().splitlines()
    require(raw == id_bytes(set(items)) and all(x and x.strip() == x for x in items),
            "invalid exclusion list")
    return set(items)


def id_bytes(items):
    return "".join(s + "\n" for s in sorted(items)).encode()


def checksum(folder):
    return digest(encode({name: digest((folder / name).read_bytes()) for name in FILES}))


def history(base, controls, blocks, comparison, folder):
    """Derive historical exclusions without looking at the fresh ranking."""
    require(type(blocks) is int and blocks > 0, "missing outcome blocks")
    refs, old, _, order, discovery = snapshot(base, controls, blocks)
    # The comparison draw allows sources already read for other purposes.
    # This final draw excludes those readings and every prior formal review.
    for name in ("followups", "prior_readings", "excluded"):
        path = base / "maintenance/evidence/inspections" / (name + ".csv")
        with path.open(encoding="utf-8", newline="") as stream:
            old.update(r["source_id"] for r in csv.DictReader(stream))
    old.update(r["source_id"] for r in rows(base, "reviews"))
    comparison_rows = read_rows(comparison)
    earlier = {r["source_id"] for r in comparison_rows}
    require(earlier and earlier <= refs.keys() and len(earlier) == len(comparison_rows),
            "missing, repeated or unknown comparison sources")
    formal, extra = ids(folder / "formal.txt"), ids(folder / "extra.txt")
    require((formal | extra) <= refs.keys(), "unknown additional exclusions")
    skip = old | earlier | formal | extra
    details = dict(blocks=blocks, original_current=len(refs),
                   excluded_before_comparison=len(old & refs.keys()),
                   comparison_sources=len(earlier), comparison_hash=digest(comparison.read_bytes()),
                   formal_sources=len(formal), extra_sources=len(extra),
                   excluded_current=len(skip & refs.keys()), excluded_hash=digest(id_bytes(skip)))
    return refs, skip, details, discovery, order[:blocks * SIZE]


def freeze(folder, refs, skip, details, heads, cut):
    """Commit to all current heads and the eligible frame before ranking."""
    require(digest((folder / "protocol.json").read_bytes()) == PROTOCOL, "changed protocol")
    require(heads.keys() == refs.keys(), "different current source population")
    eligible = {s: [heads[s], refs[s][1]] for s in refs.keys() - skip}
    require(len(eligible) >= SIZE, "insufficient eligible sources")
    meta = dict(details, protocol=PROTOCOL, seed=SEED, cut=cut, size=SIZE,
                current_hash=digest(encode(heads)), eligible=len(eligible),
                frame_hash=digest(encode(eligible)),
                formal_hash=digest((folder / "formal.txt").read_bytes()),
                extra_hash=digest((folder / "extra.txt").read_bytes()))
    return meta, eligible


def draw(eligible):
    order = sorted(eligible, key=lambda s: (consistency.rank(SEED, s), s))
    return [dict(draw=NAME, position=i, source_id=s, version_hash=eligible[s][0],
                 original_hash=eligible[s][1]) for i, s in enumerate(order[:SIZE], 1)]


def packet(row, raw, original):
    sid, version = row["source_id"], row["version_hash"]
    review.bindings(sid, version, raw, original)
    require(digest(original) == row["original_hash"], f"{sid} wrong ATF")
    obj = canonical(raw)
    default = defaults.materialize(selection.envelope(raw, number=1), original)["record"]
    return [version, original.decode(), obj, default if default != obj else None]


def verify_note(note, row, paper):
    sid = row["source_id"]
    require(set(note) == set(FINAL) and type(note["position"]) is int and
            {k: note[k] for k in DRAW} == row, f"{sid} wrong reading identity")
    version, text, obj, default = paper
    require(version == row["version_hash"], f"{sid} wrong packet")
    review.actor(note["reader"])
    review.span_lines(note["lines"], len(text.splitlines()))
    require(note["assessment"] in {"supported", "qualified", "divergent", "defect", "unresolved"}
            and all(note[k].strip() for k in ("expectation", "check", "note", "adjudication"))
            and isinstance(note["pointers"], list) and note["pointers"], f"{sid} incomplete reading")
    for path in note["pointers"]:
        review._check_path(obj, path)
    require(note["effective_hash"] == digest(encode(default or obj)), f"{sid} wrong default")
    require(note["decision"] in {"retain", "minor", "substantive"} and
            (note["decision"] != "substantive" or note["successor"]) and
            (note["category"].strip() or
             note["decision"] == "retain" and note["assessment"] in {"supported", "qualified"}
             and note["adjudication"] == note["note"]), f"{sid} incomplete adjudication")


def release_cut(graph, refs, delta):
    """Allow only documented post-cut changes along the selected ledger."""
    heads, chains = {}, {}
    for src in graph.rows("sources"):
        sid = src["source_id"]
        if not src["current_version_hash"]:
            continue
        require(sid in refs and sid not in heads, "unknown or duplicate source")
        first, witness, cohort, n, prefix = refs[sid]
        ledger = src["ledger"]
        steps = ledger.get("maintenance", {}).get("steps", [])
        require(ledger["canonical"]["original_hash"] == witness
                and consistency.cohort(ledger) == cohort and digest(encode(steps[:n])) == prefix,
                f"{sid} changed witness or history")
        chain = [first]
        for step in steps[n:]:
            require(step["predecessor"] == chain[-1] and step["version_hash"] not in chain,
                    f"{sid} broken extension")
            chain.append(step["version_hash"])
        require(chain[-1] == ledger["canonical"]["current_hash"] == src["current_version_hash"],
                f"{sid} wrong release head")
        heads[sid] = delta.get(sid, chain[-1])
        require(heads[sid] in chain and (sid not in delta or heads[sid] != chain[-1]),
                f"{sid} invalid rollback")
        chains[sid] = chain[chain.index(heads[sid]):]
    require(delta.keys() <= heads.keys(), "unknown post-cut change")
    return heads, chains


def check(base, release, folder, controls, comparison, expected):
    """Verify the sealed sidecars against the fully verified reference and release trees."""
    folder = Path(folder)
    require(checksum(folder) == expected, "changed fresh companion")
    meta = canonical((folder / "freeze.json").read_bytes())
    refs, skip, details, _, _ = history(Path(base), Path(controls), meta["blocks"],
                                        Path(comparison), folder)
    graph = Graph(Path(release))
    changes = read_rows(folder / "delta.jsonl")
    delta = dict(changes)
    require(changes == [list(pair) for pair in sorted(delta.items())], "invalid delta")
    heads, chains = release_cut(graph, refs, delta)
    sealed, eligible = freeze(folder, refs, skip, details, heads, meta["cut"])
    require(sealed == meta, "changed frame")
    picks = draw(eligible)
    require(read_rows(folder / "draw.jsonl") == picks, "changed fresh draw")
    inspected = {row["source_id"] for row in picks}
    returned = {}
    for sid, v, author, reviewer, fingerprint in read_rows(folder / "returned.jsonl"):
        require(sid in inspected and len(chains[sid]) > 1 and v not in chains[sid]
                and review.actor(author) != review.actor(reviewer) and v not in returned,
                f"{sid} invalid returned proposal")
        returned[v] = sid, reviewer, fingerprint
    formal = ids(folder / "formal.txt")
    old_reviews = {r["source_id"] for r in rows(Path(base), "reviews")}
    for vote in graph.rows("reviews"):
        sid = vote["source_id"]
        if sid in refs and sid not in old_reviews and sid not in formal:
            version = vote["version_hash"]
            if version in chains[sid][1:]:
                continue
            # A returned submission stays off the selected chain. Bind the exact
            # criticism and require a separately selected child of the read version.
            require(version in returned and vote["verdict"] == "correction"
                    and returned.pop(version) == (sid, vote["reviewer"], review.decision_hash(vote)),
                    f"{sid} missing formal exclusion")
            result = graph.resolve_record_pointer(version, source_id=sid, include_history=True)
            require(result["target"] and result["value"]["document"]["supersedes"]["sha256"]
                    == chains[sid][0], f"{sid} wrong returned parent")
            review.bindings(sid, version, encode(result["value"]), graph._source_original(result["value"]))
    require(not returned, "missing returned proposal")
    notes = read_rows(folder / "resolved.jsonl")
    counts, decisions, packets = Counter(), Counter(), []
    for row, note in zip(picks, notes, strict=True):
        sid = row["source_id"]
        chain = chains[sid]
        original, previous = None, None
        for n, version in enumerate(chain):
            result = graph.resolve_record_pointer(version, source_id=sid, include_history=True)
            require(result["target"] is not None, f"{sid} missing selected or historical payload")
            obj = result["value"]
            witness = graph._source_original(obj)
            review.bindings(sid, version, encode(obj), witness)
            require(digest(witness) == row["original_hash"], f"{sid} changed ATF")
            if n == 0:
                original = witness
                paper = packet(row, encode(obj), original)
                verify_note(note, row, paper)
                packets.append(digest(encode(paper)))
                if len(chain) == 1:
                    require(encode(graph.record(sid)) == encode(paper[3] or obj),
                            f"{sid} wrong current default")
            else:
                prior = obj["document"]["supersedes"]
                require(witness == original and prior["sha256"] == chain[n-1]
                        and prior["bytes"] == len(encode(previous))
                        and prior["revision"] == previous["document"]["revision"],
                        f"{sid} wrong predecessor")
            previous = obj
        require(note["successor"] is None or note["successor"] in chain[1:],
                f"{sid} wrong adjudicated successor")
        counts[note["assessment"]] += 1
        decisions[note["decision"]] += 1
    packet_hash = digest(encode(packets))
    require((folder / "packets.sha256").read_bytes() == (packet_hash + "\n").encode(),
            "wrong source-first packet inventory")
    return dict(cut=meta["cut"], eligible=len(eligible), size=SIZE, assessments=dict(counts),
                decisions=dict(decisions), packets=packet_hash,
                changed_after_cut=sum(len(chains[r["source_id"]]) > 1 for r in picks))
