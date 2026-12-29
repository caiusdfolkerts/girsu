"""Reconcile immutable review evidence. No automatic scientific decisions.

The historical recovery command requires the original private checkpoint and
transport objects. Reading and testing the released evidence is fully offline.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import tarfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "maintenance/evidence/reviews"
BASE = "f22104f3deb148b2a05964afe0cff5b50e683e0d"
# Logical digests independent of the regenerated file manifest.
PARTITION = "276ec49c7fb0fb82b5ac3699d1d0b80ae8da888773ce1aa53ea5d02344d64734"
INTAKE = "51421fb27c2f755f2d950fafca612b2a74434096d695d9fbda85c37266e54a4d"
RECOVERY = {
    "cf_partition_review_evidence.jsonl.gz":
        "f348c6594e5dac4c10b95db6c413188cb77ba3744f73f7604601b7c019b8948d",
    "local-reviewers-root-adjudications-20261026T0411.json":
        "e00df55e8919057e852dddabb85368f6877a6f30ac5b61ec0a92e9c916c01083",
    "extraction-20261029-summary-db9533fae42297831c5dc91822c110b2dcd4377422b0aaec01d56cd218ce4182.json":
        "db9533fae42297831c5dc91822c110b2dcd4377422b0aaec01d56cd218ce4182",
}
CHECKS = ("complete_original_reviewed", "structured_meaning_checked", "qualifications_checked")
POLICY = ("QUALITY_OUTPUT", "REVIEWER_QUALITY_AND_OUTPUT", "REVIEWER_JOB_AND_THROUGHPUT",
          "FEEDBACK_CAUSES")
HEX = re.compile("[0-9a-f]{64}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def policy():
    return {f"prompts/{name}.md": digest((ROOT / "prompts" / (name + ".md")).read_bytes())
            for name in POLICY}


def save_rows(path, rows):
    with path.open("wb") as target, gzip.GzipFile(
            filename="", fileobj=target, mode="wb", mtime=0) as stream:
        for row in rows:
            stream.write(encode(row) + b"\n")


def stream(path):
    with gzip.open(path) as source:
        for line in source:
            yield json.loads(line)


def table(base, name):
    for path in sorted((base / "data" / name).glob("part*.gz")):
        yield from stream(path)


def bindings(source_id, version_hash, raw, original):
    require(digest(raw) == version_hash, f"{source_id} record hash")
    doc = json.loads(raw)["document"]
    require(doc["source_id"] == source_id, f"{source_id} record identity")
    oh = digest(original)
    require(doc["source_version"] == {"sha256": oh, "bytes": len(original), "encoding": "utf-8"},
            f"{source_id} original identity")
    prev = doc.get("supersedes") or {}
    if prev:
        require(prev["source_id"] == source_id and prev["revision"] + 1 == doc["revision"],
                f"{source_id} predecessor identity")
    else:
        require(doc["revision"] == 1, f"{source_id} missing predecessor")
    return dict(source_id=source_id, version_hash=version_hash, original_hash=oh,
                record_bytes=len(raw), original_bytes=len(original), revision=doc["revision"],
                predecessor=prev.get("sha256"))


def baseline_flags(source, admission=None, coverage=None):
    """Report version-local conditions independently. Never infer admission."""
    v = source["current_version_hash"]
    ledger = source["ledger"]
    if not v:
        return ["no_current_version"]
    labels = []
    state = source["canonical_state"]
    if state != "accepted":
        labels.append(state)
    decision = ledger.get("current_decision") or {}
    delivery = ledger.get("current_delivery") or {}
    audit = ledger.get("audit") or {}
    if delivery.get("state") == "revoked" and delivery["version_hash"] == v:
        labels.append("revoked")
    if audit and audit["status"] in ("paused_unverified", "unverified"):
        labels.append(("" if audit["anchor_hash"] == v else "prior_") + audit["status"])
    if any(p["version_hash"] == v for p in ledger.get("partition_hold_all_rows", [])):
        labels.append("partition_history" if audit.get("status") == "cleared"
                      and audit.get("anchor_hash") == v else "partition_reconciliation")
    held = ledger.get("recovery_hold")
    resolved = ledger.get("recovery_hold_resolution")
    if held and not (
        resolved and resolved["held_version_hash"] == held["version_hash"]
        and resolved["accepted_version_hash"] == v
        and resolved["decision_id"] == decision.get("id")
        and resolved["source_id"] == source["source_id"]
    ):
        labels.append("recovery_hold" if held["version_hash"] == v
                      else "prior_recovery_without_resolution")
    if ledger.get("reconstruction91_origin"):
        labels.append("reconstruction_history")
    if admission and admission["active"] and admission["version_hash"] == v:
        ad = admission["admission"]
        if ad.get("independent_scientific_review_performed") is False:
            labels.append("self_check")
        if (decision.get("version_hash") == v and ad.get("author")
                and ad["author"] == decision.get("reviewer")):
            labels.append("same_finalization_label")
    if coverage == "partial":
        labels.append("partial")
    return labels


def _archives(folder, members):
    """Read named bytes only, without restoring a queue or extracting paths."""
    for archive, names in sorted(members.items()):
        require(HEX.fullmatch(archive), "bad archive hash")
        package = json.loads((folder / "packages" / (archive + ".json")).read_bytes())
        raw = base64.b64decode(package["base64"], validate=True)
        require(archive == package["sha256"] == digest(raw) and len(raw) == package["bytes"],
                f"{archive} archive binding")
        payloads = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
            for info in tar:
                if info.name not in names:
                    continue
                require(info.isfile() and info.name not in payloads, f"{archive} member identity")
                value = tar.extractfile(info).read()
                require(digest(value) == names[info.name], f"{archive} {info.name}")
                payloads[info.name] = value
        require(payloads.keys() == names.keys(), f"{archive} missing review evidence")
        yield archive, payloads


def _qualified(canaries, reviewer, at):
    return {c["case_kind"] for c in canaries if c["owner"] == reviewer == c["context_id"]
            and c["adjudicated_at"] < at and c["passed"] is True
            and c["material_findings_resolved"] is True and c["whole_original_checked"] is True
            } >= {"sound", "defective"}


def _decision(decision, finalization, canaries, bound):
    h, p, a, archive = decision
    fh, f, fa, final_archive = finalization
    r, fr, batch = p["row"], f["row"], p["batch"]
    sid, v = bound["source_id"], bound["version_hash"]
    require(fa == a and r["id"] == fr["decision_id"] and r["batch_id"] == fr["batch_id"]
            and v == r["version_hash"] == fr["version_hash"] and r["verdict"] == fr["outcome"]
            and r["reviewer"] == batch["owner"] == f["batch"]["owner"], f"{sid} finalization")
    require(a["author"] and a["author"] != r["reviewer"] and
            _qualified(canaries, r["reviewer"], r["created"]), f"{sid} calibration or labels")
    report = json.loads(r["findings"])
    checks, findings = report["checks"], report["findings"]
    require(all(checks.get(k) is True for k in CHECKS), f"{sid} review scope")
    require("original_hash" not in checks or checks["original_hash"] == bound["original_hash"],
            f"{sid} conflicting original")
    require(r["verdict"] in ("accepted", "needs_correction") and isinstance(findings, list)
            and (r["verdict"] == "accepted") == (not findings), f"{sid} conflicting verdict")
    for item in findings:
        require(all(item[k] == bound[k] for k in ("source_id", "version_hash", "original_hash")),
                f"{sid} finding identity")
    note = (checks.get("whole_source_closure") or checks.get("coverage_and_meaning") or
            checks.get("whole_source_scope") or
            " ".join(checks.get(k, "") for k in ("coverage", "meaning")).strip())
    require(note, f"{sid} missing assessment")
    return dict(**bound, reviewer=r["reviewer"], author=a["author"], created=r["created"],
                decision_id=r["id"], batch_id=r["batch_id"], batch_state=batch["state"],
                verdict=r["verdict"], checks_original_hash="original_hash" in checks,
                decision_payload_sha256=h, finalization_payload_sha256=fh,
                archive_sha256=archive, finalization_archive_sha256=final_archive,
                checks={k: checks[k] for k in CHECKS}, assessment=note, findings=findings,
                mechanical_report_sha256=(checks.get("mechanical_report") or {}).get("sha256"),
                historical_only=True)


def recover(folder, base):
    """Rebuild the historical evidence table using pinned archived private inputs."""
    for name, h in RECOVERY.items():
        require(digest((folder / name).read_bytes()) == h, f"unrecognized input {name}")
    evidence, adjudications, summary = [folder / k for k in RECOVERY]
    cases = json.loads(adjudications.read_bytes())["adjudications"]
    data = json.loads(summary.read_bytes())
    compressed = base64.b64decode(data["base64"], validate=True)
    raw = gzip.decompress(compressed)
    require(digest(compressed) == data["gzip_sha256"] and digest(raw) == data["decoded_sha256"],
            "invalid extraction summary")
    histories = {x["source_id"]: x["ledger"]["historical_saved_mac_lifecycle"]
                 for x in table(base, "sources") if x["ledger"].get("historical_saved_mac_lifecycle")}
    selected = {x["source_id"]: x["version_hash"] for x in table(base, "records") if x["current"]}
    require(len(selected) == 18409, f"recover against original {BASE} snapshot")
    members = defaultdict(dict)
    packets = defaultdict(list)
    for m in stream(evidence):
        h, archive = m["member_sha256"], m["archive_sha256"]
        require(digest(m["payload"].encode()) == h, "member payload hash")
        members[archive][m["path"]] = h
        p = json.loads(m["payload"])
        if m["path"] == "review_partition/SNAPSHOT.json":
            continue
        require(p["kind"] in ("decision", "finalization") and p["execution_location"] == "local"
                and p["remote_acceptance"] is False and p["reconciliation_required"] is True
                and p["batch"]["id"] == p["row"]["batch_id"], "unexpected review packet")
        for a in p["members"]:
            for name in ("record", "original"):
                members[archive][a[name]["path"]] = a[name]["sha256"]
        packets[archive].append((h, p))
    records, decisions, finals, scopes = {}, {}, {}, {}
    for archive, files in _archives(folder, members):
        for h, p in packets[archive]:
            r = p["row"]
            v = r["version_hash"]
            member, = [a for a in p["members"] if a["version_hash"] == v]
            record = files[member["record"]["path"]]
            original = files[member["original"]["path"]]
            require(member["record"]["sha256"] == v and len(record) == member["record"]["bytes"]
                    and len(original) == member["original"]["bytes"], "review member byte counts")
            bound = bindings(member["source_id"], v, record, original)
            require(scopes.setdefault(v, bound) == bound, f"{v} inconsistent binding")
            records[v] = json.loads(record)["document"]
            target, key = ((decisions, r["id"]) if p["kind"] == "decision" else
                           (finals, r["decision_id"]))
            require(key not in target, f"duplicate historical event {key}")
            target[key] = (h, p, member, archive)
    require(decisions.keys() == finals.keys(), "unpaired event")
    chains = {}
    for item in json.loads(raw)["descendant_bindings"]:
        sid = item["source_id"]
        cand, = item["accepted_label_descendants"]
        chain = cand["chain"][:cand["chain"].index(selected[sid]) + 1]
        require(candidate_bound(chain, scopes, sid) and chain[0] == cand["version_hash"]
                and item["cloud"]["original_hash"] == scopes[chain[0]]["original_hash"],
                f"{sid} inconsistent successor")
        for v, previous in zip(chain, chain[1:]):
            require(records[v]["supersedes"]["bytes"] == scopes[previous]["record_bytes"],
                    f"{sid} predecessor size")
        chains[sid] = chain
    rows = []
    for key, decision in decisions.items():
        v = decision[2]["version_hash"]
        row = _decision(decision, finals[key], cases, scopes[v])
        sid = row["source_id"]
        hist = histories.get(sid) or {}
        current = selected.get(sid) == v
        latest = hist.get("decision_payload_sha256") == row["decision_payload_sha256"]
        if latest:
            require(current and hist["latest_saved_current_decision"]["id"] == key and
                    row["finalization_payload_sha256"] in hist["matching_finalization_payload_sha256"]
                    and hist["original_hash"] == row["original_hash"], f"{sid} lifecycle mismatch")
        if current:
            relation = "selected"
        elif sid not in selected:
            relation = "archival"
        elif v in chains.get(sid, ()):
            relation = "successor" if v == chains[sid][0] else "intermediate"
        else:
            relation = "prior_or_alternate"
        rows.append(dict(**row, current=current, latest=latest, relation=relation))
    rows.sort(key=lambda x: (x["source_id"], x["created"], x["decision_id"]))
    check_partition(rows, cases)
    meta = dict(baseline=BASE, inputs=RECOVERY, cases=cases, archive_count=len(members),
                historical_decisions=len(rows), source_count=len({r["source_id"] for r in rows}),
                successor_chains=chains)
    return rows, meta


def candidate_bound(chain, scopes, sid):
    if len(chain) < 2 or len(set(chain)) != len(chain):
        return False
    return all(scopes[v]["source_id"] == scopes[p]["source_id"] == sid
               and scopes[v]["original_hash"] == scopes[p]["original_hash"]
               and scopes[v]["predecessor"] == p
               and scopes[v]["revision"] == scopes[p]["revision"] + 1
               for v, p in zip(chain, chain[1:]))


def check_partition(rows, cases):
    seen = set()
    for r in rows:
        key = r["decision_id"]
        require(key not in seen and r["historical_only"] is True, f"duplicate or promoted {key}")
        seen.add(key)
        require(_qualified(cases, r["reviewer"], r["created"]) and r["reviewer"] != r["author"]
                and all(r["checks"].get(k) is True for k in CHECKS), f"{key} historical checks")
        require(r["verdict"] in ("accepted", "needs_correction") and
                bool(r["findings"]) == (r["verdict"] == "needs_correction"), f"{key} findings")
        for k in ("version_hash", "original_hash", "decision_payload_sha256",
                  "finalization_payload_sha256", "archive_sha256", "finalization_archive_sha256"):
            require(HEX.fullmatch(r[k]), f"{key} bad {k}")
    last = {r["source_id"]: r for r in rows if r["latest"]}
    require(len(last) == sum(r["latest"] for r in rows) and
            all(r["current"] for r in last.values()), "conflicting selected lifecycle")
    for r in rows:
        if r["relation"] == "successor":
            prev = last[r["source_id"]]
            require(prev["verdict"] == "needs_correction" and r["verdict"] == "accepted"
                    and r["created"] > prev["created"] and prev["original_hash"] == r["original_hash"],
                    "successor chronology")


def _check_path(record, path):
    require(isinstance(path, str) and path.startswith("/"), f"bad path {path!r}")
    node = record
    for part in path[1:].split("/"):
        require(not re.search(r"~(?![01])", part), f"bad escape {path!r}")
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            require(re.fullmatch("0|[1-9][0-9]*", key) and int(key) < len(node),
                    f"missing array index {path}")
            node = node[int(key)]
        else:
            require(isinstance(node, dict) and key in node, f"missing path {path}")
            node = node[key]


def actor(label):
    """Compare actor labels without granting independence for case or spacing."""
    require(isinstance(label, str) and label and label == label.strip()
            and all(c.isprintable() for c in label), "missing or malformed actor label")
    return " ".join(unicodedata.normalize("NFKC", label).casefold().split())


def span_lines(span, nlines):
    """Parse physical line ranges. The bound can be omitted on an already checked review."""
    lines = set()
    for part in span.split(","):
        match = re.fullmatch(r"L?(\d+)(?:-L?(\d+))?", part.strip())
        require(match, f"bad source span {part!r}")
        start, end = int(match[1]), int(match[2] or match[1])
        require(1 <= start <= end and (nlines is None or end <= nlines), f"bad source span {part!r}")
        lines.update(range(start, end + 1))
    return lines


def fresh(reviewer, decision, raw_record_bytes, original_bytes):
    """Bind a submitted judgment. A mechanical check never creates a verdict."""
    required = {"source_id", "version_hash", "verdict", "checks", "assessment", "findings"}
    require(set(decision) == required, "incomplete or unexpected decision fields")
    sid = decision["source_id"]
    bound = bindings(sid, decision["version_hash"], raw_record_bytes, original_bytes)
    record = json.loads(raw_record_bytes)
    actor(reviewer)
    verdict = decision["verdict"]
    require(verdict in {"sound", "correction", "blocked"}, f"{sid} unknown verdict")
    checks = decision["checks"]
    allowed = {"original", "meaning", "qualifications"}
    require(isinstance(checks, list) and len(set(checks)) == len(checks)
            and set(checks) <= allowed and (verdict == "blocked" or set(checks) == allowed),
            f"{sid} missing or invalid explicit checks")
    if verdict == "sound":
        scope = record["document"]["coverage"]
        require(scope["status"] == "complete" and not scope["gaps"], f"{sid} incomplete record")
    note = decision["assessment"]
    require(isinstance(note, str) and note.strip(), f"{sid} missing assessment")
    findings = decision["findings"]
    require(isinstance(findings, list) and bool(findings) == (verdict != "sound"),
            f"{sid} verdict disagrees with findings")
    nlines = len(original_bytes.decode("utf-8").splitlines())
    held = set()
    for item in findings:
        require(set(item) == {"family", "path", "span", "issue", "impact", "repair"}
                and all(isinstance(v, str) and v.strip() for v in item.values()),
                f"{sid} incomplete finding")
        paths = {path.strip() for path in item["path"].split(",")}
        for path in paths:
            _check_path(record, path)
        lines = span_lines(item["span"], nlines)
        if item["family"] == "external_gap_only":
            doc = record["document"]
            require(verdict == "blocked" and set(checks) == allowed and
                    doc["coverage"]["status"] == "partial", f"{sid} bad external gap review")
            anchors = {ev["id"]: {s["line"] for s in ev["spans"]} for ev in doc["evidence"]}
            matched = set()
            for i, gap in enumerate(doc["coverage"]["gaps"]):
                path = f"/document/coverage/gaps/{i}"
                if path in paths:
                    require(gap["evidence"] and all(lines & anchors.get(ref, set())
                            for ref in gap["evidence"]), f"{sid} gap span mismatch")
                    held.add(i)
                    matched.add(path)
            require(matched, f"{sid} missing explicit gap pointer")
            require(matched == paths, f"{sid} external gap finding includes a non-gap target")
    if held:
        require(len(held) == len(record["document"]["coverage"]["gaps"]) and
                all(x["family"] == "external_gap_only" for x in findings),
                f"{sid} additional gaps or findings")
    return {**bound, **decision, "reviewer": reviewer, "policy_sha256": digest(encode(policy()))}


def _recovery(root):
    folder = Path(root) / "maintenance/evidence/reviews"
    rows = list(stream(folder / "partition.jsonl.gz"))
    metadata = json.loads((folder / "calibration.json").read_bytes())
    require(digest(encode([rows, metadata])) == PARTITION, "altered historical review projection")
    require(metadata["inputs"] == RECOVERY and metadata["baseline"] == BASE, "recovery provenance")
    check_partition(rows, metadata["cases"])
    scopes = {r["version_hash"]: r for r in rows}
    chains = metadata["successor_chains"]
    for sid, chain in chains.items():
        require(candidate_bound(chain, scopes, sid), f"broken chain {sid}")
        require(scopes[chain[0]]["relation"] == "successor" and
                scopes[chain[-1]]["relation"] == "selected", f"chain endpoints {sid}")
    require(set(chains) == {x["source_id"] for x in rows if x["relation"] == "successor"},
            "successor set")
    require(metadata["historical_decisions"] == len(rows) == 1460 and
            len(scopes) == 1452 and len(chains) == 131 and
            metadata["source_count"] == len({x["source_id"] for x in rows}) == 1116,
            "historical counts")
    return rows, chains


def assessed(decision):
    """All supplied content passed review, with any external gap still blocking."""
    return decision["verdict"] == "sound" or (
        decision["verdict"] == "blocked" and bool(decision["findings"])
        and all(f["family"] == "external_gap_only" for f in decision["findings"]))


def check_withdrawals(withdrawn, decisions, records, originals, current):
    """Retain a mistaken initial judgment only alongside the same reviewer's correction."""
    seen = set()
    for item in withdrawn:
        old, reviewer = item["decision"], item["reviewer"]
        sid, version = old["source_id"], old["version_hash"]
        key = sid, version, actor(reviewer)
        amended = decisions.get(key)
        require(key not in seen and (sid, version) not in current and assessed(old) and amended
                and amended["reviewer"] == reviewer and amended["verdict"] == "correction",
                f"{sid}: missing or inconsistent review amendment")
        seen.add(key)
        fresh(reviewer, old, records[sid, version], originals[sid, amended["original_hash"]])
    return len(seen)


def selection_pin(sid, steps):
    """Bind the complete ordered ledger through a particular selection."""
    return [len(steps), digest(encode([sid, steps]))]


def check_selections(expected, sources):
    """A retained proposal and its review cannot substitute for its selection."""
    pending = dict(expected)
    for source in sources:
        sid = source["source_id"]
        if sid in pending:
            pin = pending.pop(sid)
            steps = source["ledger"].get("maintenance", {}).get("steps", [])
            require(steps and selection_pin(sid, steps[:pin[0]]) == pin and
                    steps[-1]["version_hash"] == source["current_version_hash"],
                    f"{sid}: missing or changed selection in review intake")
    require(not pending, f"missing selection sources: {sorted(pending)[:3]}")


def load_intake(root):
    """Verify the same immutable inventory in either independent release check."""
    path = Path(root) / "maintenance/evidence/reviews/intake.json.gz"
    intake = json.loads(gzip.decompress(path.read_bytes()))
    require(digest(encode(intake)) == INTAKE, "altered review intake")
    return intake


def submitted_fields(row):
    return {k: row[k] for k in ("source_id", "version_hash", "verdict", "checks",
                                "assessment", "findings")}


def decision_hash(row):
    return digest(encode([row["reviewer"], submitted_fields(row)]))


def check_intake(expected, versions, decisions, withdrawn):
    """Keep the original intake even when a proposal and its only vote are superseded."""
    actual = dict(versions=versions, decisions=decisions,
                  withdrawn={digest(encode(row)) for row in withdrawn})
    for kind, saved in actual.items():
        missing = set(expected[kind]) - saved
        require(not missing, f"lost {kind} from the review intake: {sorted(missing)[:3]}")


def validate(root):
    """Check all new and archived reviews against the release's exact bytes."""
    from .storage import rows
    root = Path(root)
    archived, chains = _recovery(root)
    submitted = list(rows(root, "reviews"))
    required = {(r["source_id"], r["version_hash"]) for r in archived + submitted}
    witnesses = {(r["source_id"], r["original_hash"]) for r in archived + submitted}
    originals = {}
    for x in rows(root, "originals"):
        key = x["source_id"], x["sha256"]
        if key in witnesses:
            original = base64.b64decode(x["original_bytes_b64"], validate=True)
            require(digest(original) == x["sha256"], f"{key} original hash")
            originals[key] = original
    require(originals.keys() == witnesses, "review witness missing")
    records, current, versions = {}, set(), set()
    for name in ("records", "history"):
        for x in rows(root, name):
            key = x["source_id"], x["version_hash"]
            versions.add(key[1])
            if key in required:
                raw = x["record_json"].encode()
                require(digest(raw) == key[1], f"{key} record hash")
                require(x["original_hash"] == json.loads(raw)["document"]["source_version"]["sha256"],
                        f"{key} record witness mismatch")
                records[key] = raw
                if x["current"]:
                    current.add(key)
    require(records.keys() == required, f"reviewed version missing {sorted(required-records.keys())[:3]}")
    for r in archived:
        sid, v = r["source_id"], r["version_hash"]
        fields = bindings(sid, v, records[sid, v], originals[sid, r["original_hash"]])
        require(all(r[k] == value for k, value in fields.items()), f"{sid} review binding")
        for finding in r["findings"]:
            require(all(finding[k] == r[k] for k in ("source_id", "version_hash", "original_hash")),
                    f"{sid} historical finding mismatch")
    decisions, fingerprints = {}, set()
    for r in submitted:
        sid, v = r["source_id"], r["version_hash"]
        identity = sid, v, actor(r["reviewer"])
        require(identity not in decisions, f"{sid} duplicate fresh review")
        decisions[identity] = r
        fields = submitted_fields(r)
        expected = fresh(r["reviewer"], fields, records[sid, v], originals[sid, r["original_hash"]])
        require(encode(r) == encode(expected), f"{sid} fresh review binding")
        fingerprints.add(decision_hash(r))
    folder = root / "maintenance/evidence/reviews"
    prior = list(map(json.loads, (folder / "withdrawn.jsonl").read_bytes().splitlines()))
    withdrawn = check_withdrawals(prior, decisions, records, originals, current)
    intake = load_intake(root)
    check_intake(intake, versions, fingerprints, prior)
    check_selections(intake["selections"], rows(root, "sources"))
    return dict(historical_decisions=len(archived), historical_versions=len(
        {x["version_hash"] for x in archived}), successor_chains=len(chains),
        latest_partition=dict(Counter(x["verdict"] for x in archived if x["latest"])),
        withdrawn_initial_judgments=withdrawn, fresh_decisions=len(submitted),
                fresh_verdicts=dict(Counter(x["verdict"] for x in submitted)),
        fresh_current_verdicts=dict(Counter(x["verdict"] for x in submitted
                                            if (x["source_id"], x["version_hash"]) in current)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recover", type=Path, help="directory with the pinned private inputs")
    parser.add_argument("--baseline", type=Path, help=f"read-only checkout of {BASE}")
    args = parser.parse_args()
    if args.recover:
        if not args.baseline:
            parser.error("--recover needs --baseline")
        rows, meta = recover(args.recover, args.baseline)
        OUT.mkdir(exist_ok=True, parents=True)
        save_rows(OUT / "partition.jsonl.gz", rows)
        (OUT / "calibration.json").write_text(
            json.dumps(meta, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    rows, chains = _recovery(ROOT)
    print(json.dumps(dict(decisions=len(rows), successors=len(chains),
                          latest=Counter(x["verdict"] for x in rows if x["latest"]))))


if __name__ == "__main__":
    main()
