"""Reproduce the separate check of large-scale corrections on exact version pairs."""

from collections import Counter, defaultdict
from pathlib import Path

from girsu import Graph, digest, resolve_pointer
from . import consistency, review
from .storage import canonical, require, rows
from .storage import digest as byte_digest


# Pin the readers' exact choice of paths and evidence, including the cases
# where the default exposes a different field from the one that changed.
ASSESSMENTS = "05c8f658bba73124dc2b668ab8228827b21b0e000d995a6b06159597ae5e43f5"


# Keep changes that could directly alter counts, actions or roles distinct from
# their much more numerous neighbours in the same encoding pass.
FAMILIES = {
    "participants": ("role",),
    "actions": ("state", "receipt_scopes"),
    "balances": ("kind",),
    "goods": ("type_id", "item_labels", "designations"),
    "livestock": ("cattle",),
    "context": ("item_context", "item_holds"),
    "rates": ("rate_material", "populations"),
    "oil": ("oil", "oil_denominations", "oil_portions"),
    "standards": ("local_designations", "operand_order"),
    "arithmetic": ("recaps",),
    "periods": ("durations", "periods"),
    "calendar": ("calendar_keys", "calendar_deletions", "ordinals"),
    "attachments": ("closing_dates", "attachments"),
    "alternatives": ("identity_options", "option_rules"),
    "qualifications": ("targets", "annotations", "absence"),
    "personal_names": ("case_endings", "held_spellings", "searches", "unreadable"),
    "offices": ("titles", "office_codes", "value/code"),
    "seals": ("attributions", "composites", "legends"),
    "relations": ("relationships", "connections", "correspondence"),
    "loss": ("fragments",),
    "wording": ("captions", "native_terms", "context"),
}


def edits(step):
    counts = Counter()
    for name, changes in step.get("edits", {}).items():
        if name == "classifications":
            counts.update(change["field"] for change in changes)
        else:
            counts[name] += len(changes)
    return counts


def candidates(sources, excluded, families=FAMILIES):
    """Use one opportunity per source and family, even if a revision repeats a rule."""
    groups = defaultdict(dict)
    for row in sources:
        sid = row["source_id"]
        if sid in excluded or not row["current_version_hash"]:
            continue
        for step in row["ledger"].get("maintenance", {}).get("steps", []):
            if step["kind"] != "encoding":
                continue
            counts = edits(step)
            for family, kinds in families.items():
                count = sum(counts[kind] for kind in kinds)
                if count:
                    groups[family].setdefault(sid, dict(
                        source_id=sid, family=family, cohort=consistency.cohort(row["ledger"]),
                        predecessor=step["predecessor"], version_hash=step["version_hash"],
                        changes=count, total=counts.total()))
    return groups


def draw(groups):
    """Reserve distinct records for each family. Sample small families first."""
    used = set()
    for name in sorted(groups, key=lambda k: (len(groups[k]), k)):
        pool = [row for sid, row in groups[name].items() if sid not in used]
        require(len(pool) >= 4, f"{name}: insufficient intervention records")
        cohorts = set()
        for stratum in ("general", "single", "high", "other_cohort"):
            eligible = pool
            if stratum == "single":
                eligible = [r for r in pool if r["changes"] == 1] or pool
            if stratum == "high":
                eligible = sorted(pool, key=lambda r: (-r["changes"], -r["total"],
                                                       r["source_id"]))[:(len(pool) + 3) // 4]
            if stratum == "other_cohort":
                eligible = [r for r in pool if r["cohort"] not in cohorts] or pool
            seed = f"girsu-1.2-corrections|{name}|{stratum}"
            pick = min(eligible, key=lambda r: consistency.rank(seed, r["source_id"]))
            yield dict(pick, stratum=stratum, eligible=len(eligible))
            used.add(pick["source_id"])
            cohorts.add(pick["cohort"])
            pool.remove(pick)


def sample(root, excluded):
    groups = candidates(rows(root, "sources"), excluded)
    require(set(groups) == set(FAMILIES), "missing intervention family")
    return list(draw(groups))


def _check_paths(note, before, after, projected):
    sid = note["source_id"]
    for field in ("before", "after", "default"):
        path = note[field]
        require(path.startswith(("/entries", "/mentions", "/relations", "/qualifications",
                                 "/reasoning", "/document/")), f"{sid}: missing {field} pointer")
    old = resolve_pointer(before, note["before"])
    new = resolve_pointer(after, note["after"])
    require(old != new, f"{sid}: no change at cited paths")
    resolve_pointer(projected, note["default"])


def _assessments(raw):
    require(byte_digest(raw) == ASSESSMENTS, "changed correction assessments")
    return [canonical(line) for line in raw.splitlines(keepends=True)]


def validate(root, excluded):
    """Check the draw, distinct readers, cited change and contemporary default."""
    root = Path(root)
    graph = Graph(root)
    path = root / "maintenance/evidence/interventions.jsonl"
    notes = _assessments(path.read_bytes())
    reviewers = defaultdict(set)
    for row in rows(root, "reviews"):
        reviewers[row["version_hash"]].add(review.actor(row["reviewer"]))
    results = Counter()
    for pick, note in zip(sample(root, excluded), notes, strict=True):
        sid = pick["source_id"]
        require(all(note[k] == v for k, v in pick.items()), f"{sid}: changed correction sample")
        steps = graph.source(sid)["ledger"]["maintenance"]["steps"]
        chain = [steps[0]["predecessor"], *(s["version_hash"] for s in steps)]
        version = note["effective"]
        end = chain.index(version)
        require(end >= chain.index(pick["version_hash"]), f"{sid}: wrong version order")
        involved = {review.actor(s["author"]) for s in steps[:end]}
        for v in chain[:end + 1]:
            involved.update(reviewers[v])
        require(review.actor(note["reader"]) not in involved, f"{sid}: overlapping reviewer")

        def fetch(v):
            row = graph.resolve_record_pointer(v, source_id=sid, include_history=True)
            require(row["target"] is not None, f"{sid}: missing sampled version")
            return row["value"]

        before, after = fetch(pick["predecessor"]), fetch(pick["version_hash"])
        original = graph._source_original(after)
        require(all(obj["document"]["source_version"]["sha256"] == note["original_hash"]
                    for obj in (before, after)), f"{sid}: changed original")
        review.span_lines(note["lines"], len(original.decode().splitlines()))
        if graph.record_envelope(sid)["version_hash"] == version:
            projected = graph.record(sid)
        else:
            from . import defaults, selection
            from .storage import encode
            row = selection.envelope(encode(fetch(version)), number=1)
            projected = defaults.materialize(row, original)["record"]
        require(note["default_hash"] == digest(projected), f"{sid}: changed projection")
        _check_paths(note, before, after, projected)
        require(note["evidence"].strip() and note["effect"].strip(), f"{sid}: missing assessment")
        result = note["result"]
        require(result in {"supported", "qualified", "corrected"}, f"{sid}: open finding")
        if result == "corrected":
            require(note["successor"] in chain[end + 1:] and note["resolution"].strip(),
                    f"{sid}: missing corrective revision")
        results[result] += 1
    return dict(results)
