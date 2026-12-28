"""Reconcile the five historical review queues with actual version-specific decisions."""

from collections import Counter, defaultdict
import json

from . import provenance, review
from .storage import require, rows


QUEUES = ("awaiting_review", "paused_unverified", "self_check", "revoked", "blocked")
REVIEW_HOLDS = {"P132359", "P133097", "P133493"}  # Missing GRAIN33 controls.
OTHER = ("unverified", "prior_unverified", "researching", "in_review",
         "mapped_requires_acceptance", "needs_correction", "partial")


def _gap_lines(doc):
    """Index the physical lines required by each gap in one version."""
    scope = doc["coverage"]
    if scope["status"] != "partial":
        return {}
    anchors = {ev["id"]: {s["line"] for s in ev["spans"]} for ev in doc["evidence"]}
    required = {}
    for i, gap in enumerate(scope["gaps"]):
        refs = gap["evidence"]
        if not refs or not all(anchors.get(ref) for ref in refs):
            return {}
        required[f"/document/coverage/gaps/{i}"] = set().union(*(anchors[ref] for ref in refs))
    return required


def _evidence_block(vote, required):
    if (vote["verdict"] != "blocked" or not vote["findings"]
            or set(vote["checks"]) != {"original", "meaning", "qualifications"}):
        return False
    families = {f["family"] for f in vote["findings"]}
    if families == {"external_gap_only"}:
        return True  # Explicit pointers and spans already checked by review.fresh.
    if not required or not families <= {"source_access", "nonlinguistic"}:
        return False
    covered = set()
    for finding in vote["findings"]:
        paths = {p.strip() for p in finding["path"].split(",")}
        # A legacy document-wide finding must account for every gap itself.
        matched = required.keys() if "/document/coverage" in paths else paths & required.keys()
        if not matched:
            return False
        lines = review.span_lines(finding["span"], None)
        if not all(required[path] <= lines for path in matched):
            return False
        covered.update(matched)
    return covered == required.keys()


def disposition(source, findings, archived, coverage, *, gap_lines=None):
    """Report what was reviewed and where a later mechanical revision intervened."""
    original = provenance.baseline_source(source)
    sid = source["source_id"]
    selected = source["current_version_hash"]
    steps = source["ledger"].get("maintenance", {}).get("steps", [])
    reviewed = selected
    for step in reversed(steps):
        # A newer review on any encoding successor supersedes the earlier assessment.
        if findings.get(reviewed) or step["kind"] != "encoding":
            break
        reviewed = step["predecessor"]
    votes = findings.get(reviewed, ())
    saved = archived.get(reviewed)
    if votes:
        required = (gap_lines or {}).get(reviewed)
        if required != (gap_lines or {}).get(selected):
            required = None  # Encoding inheritance cannot carry a changed gap scope.
        if all(d["verdict"] == "sound" for d in votes):
            status = "reviewed"
        elif (coverage == "partial" and (reviewed == selected or required)
              and all(_evidence_block(d, required) for d in votes)):
            status = "blocked_missing_evidence"
        else:
            status = "unresolved_findings"
    elif saved and saved["verdict"] == "accepted" and coverage == "complete":
        status = "historical_acceptance"
    else:
        status = "no_matching_review"
    return dict(source_id=sid, baseline_version=original["current_version_hash"],
                selected_version=selected, assessed_version=reviewed,
                status=status, coverage=coverage,
                historical_decision=saved["decision_id"] if saved else None,
                reviewers=sorted(d["reviewer"] for d in votes))


def cases(root):
    decisions = defaultdict(list)
    for row in rows(root, "reviews"):
        decisions[row["version_hash"]].append(row)
    partition, _ = review._recovery(root)
    archived = {r["version_hash"]: r for r in partition if r["latest"]
                or r["relation"] == "successor" and r["verdict"] == "accepted"}
    sources = {r["source_id"]: r for r in rows(root, "sources")}
    admissions = {}
    for a in rows(root, "admission"):
        sid = a["source_id"]
        old = provenance.baseline_source(sources[sid])
        if (old["ledger"].get("scientific_graph") or {}).get("binding") == a["binding"]:
            admissions[sid] = dict(a, active=True)
    prior_coverage = {}
    gap_lines = {}
    for row in rows(root, "history"):
        if row.get("record_no"):
            doc = json.loads(row["record_json"])["document"]
            version = row["version_hash"]
            prior_coverage[version] = doc["coverage"]["status"]
            if version in decisions and prior_coverage[version] == "partial":
                gap_lines[version] = _gap_lines(doc)
    for row in rows(root, "records"):
        if not row["current"]:
            continue
        sid = row["source_id"]
        source = sources[sid]
        original = provenance.baseline_source(source)
        base = original["current_version_hash"]
        doc = json.loads(row["record_json"])["document"]
        state = doc["coverage"]["status"]
        if state == "partial":
            gap_lines[row["version_hash"]] = _gap_lines(doc)
        earlier = state if base == row["version_hash"] else prior_coverage.get(base)
        labels = review.baseline_flags(original, admissions.get(sid), earlier)
        concerns = [flag for flag in QUEUES + OTHER if flag in labels]
        steps = source["ledger"].get("maintenance", {}).get("steps", [])
        if (concerns or not base or base in decisions or state == "partial" or
                any(step["kind"] != "encoding" or step["version_hash"] in decisions
                    for step in steps)):
            yield dict(disposition(source, decisions, archived, state, gap_lines=gap_lines),
                       concerns=concerns)


def validate(root):
    inventory = list(cases(root))
    pending = [row["source_id"] for row in inventory
               if row["status"] in {"unresolved_findings", "no_matching_review"}]
    require(not pending, f"{len(pending)} outstanding review cases: {pending[:15]}")
    queues = [row for row in inventory if any(f in QUEUES for f in row["concerns"])]
    totals = {flag: sum(flag in row["concerns"] for row in queues) for flag in QUEUES}
    require(len(queues) == 3251 and list(totals.values()) == [1135, 2532, 623, 77, 62],
            f"historical queue mismatch: {totals}, union {len(queues)}")
    return dict(baseline_queues=totals, baseline_union=len(queues),
                dispositions=dict(Counter(row["status"] for row in queues)),
                all_cases=len(inventory), exact_heads=sum(r["selected_version"] == r["assessed_version"]
                                                          for r in inventory),
                all_dispositions=dict(Counter(row["status"] for row in inventory)))


def check_draft(item, observation, history, decisions):
    """Check a non-current reading against the historical block and the exact review."""
    from .selection import reviewed

    sid = item["source_id"]
    version = item["version_hash"]
    record = history.get(version)
    require(record and record["source_id"] == sid and record["current"] is False
            and record["original_hash"] == observation["original_sha256"],
            f"{sid}: missing or misbound draft")
    require(item["author"].strip() and item["reason"].strip(), f"{sid}: unidentified draft")
    votes = decisions.get(version, ())
    require(reviewed(votes, item["author"]), f"{sid}: unresolved draft assessment")
    doc = json.loads(record["record_json"])["document"]
    scope = doc["coverage"]["status"]
    require((scope == "complete") == (sid in REVIEW_HOLDS),
            f"{sid}: unexpected draft coverage for this hold")
    if scope == "partial":
        require(all(v["verdict"] == "blocked" for v in votes), f"{sid}: missing draft block")
    else:
        require(observation["scope"] == "blocked" and all(v["verdict"] == "sound" for v in votes),
                f"{sid}: draft cannot resolve missing evidence")
    prior = item.get("recovered_version_hash")
    if doc["supersedes"]:
        require(prior == doc["supersedes"]["sha256"], f"{sid}: undeclared recovered draft")
    if prior:
        old = history.get(prior)
        require(old and old["source_id"] == sid and old["original_hash"] == record["original_hash"]
                and (version == prior or (doc["supersedes"] or {}).get("sha256") == prior),
                f"{sid}: recovered draft chain")
    return scope


def drafts(root):
    """Keep earlier and newly assessed drafts searchable only as version history."""
    from . import coverage
    from .storage import decode

    blocked = {s: row for s, row in coverage.baseline().items()
               if row["scope"] in {"blocked", "missing_evidence"} and s not in coverage.SURFACES}
    path = root / "maintenance/evidence/reviews/drafts.jsonl"
    items = list(map(decode, path.read_bytes().splitlines()))
    require(Counter(x["source_id"] for x in items) == Counter(blocked.keys()),
            "missing or repeated draft")
    history = {r["version_hash"]: r for r in rows(root, "history") if r["source_id"] in blocked}
    decisions = defaultdict(list)
    for row in rows(root, "reviews"):
        if row["source_id"] in blocked:
            decisions[row["version_hash"]].append(row)
    for source in rows(root, "sources"):
        sid = source["source_id"]
        if sid in blocked:
            require(source["current_version_hash"] is None and
                    source["canonical_state"] == blocked[sid]["baseline_state"],
                    f"{sid}: draft changed the historical disposition")
    scopes = Counter(check_draft(x, blocked[x["source_id"]], history, decisions) for x in items)
    return dict(without_current=len(items), extraction_coverage=dict(scopes),
                recovered_drafts=sum("recovered_version_hash" in x for x in items))
