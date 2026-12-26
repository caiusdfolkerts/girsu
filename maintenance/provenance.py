"""Audit the upstream projection and prove lossless baseline recovery."""

from collections import Counter, defaultdict
from hashlib import sha256
import gzip
from pathlib import Path
import re

from .storage import decode, digest, encode, require, rows


BASELINE = "f22104f3deb148b2a05964afe0cff5b50e683e0d"
BASE = Path(__file__).with_name("evidence") / "baseline"
OMIT = "omit_workflow_field"
REENCODE = "reencode_same_string_type_after_exact_workflow_redaction"


def logical_digest(records):
    """Object key order and gzip headers are irrelevant. Record strings remain exact."""
    h = sha256()
    n = 0
    for n, row in enumerate(records, 1):
        h.update(encode(row))
    return dict(rows=n, sha256=h.hexdigest())


def finalizations(admission):
    if value := admission.get("local_author_finalization"):
        yield "admission/local_author_finalization", value
    parent = admission.get("cloud_maintenance_finalization") or {}
    if value := parent.get("original_mac_origin_receipt"):
        yield "admission/cloud_maintenance_finalization/original_mac_origin_receipt", value


def check_receipt(value, name, binding):
    raw = bytes.fromhex(value[name + "_hex"])
    require(digest(raw) == value[binding], f"{name}: historical hash")
    actual = decode(raw)
    token = actual.pop("token", None) if name == "raw_local_receipt" else None
    require(actual == value[name], f"{name}: receipt changed")
    return raw, token


def project(admission, omissions):
    """Remove redundant receipt bytes only after proving the upstream omission."""
    sid = admission["source_id"]
    for path, block in finalizations(admission["admission"]):
        raw, token = check_receipt(block, "raw_local_receipt", "local_receipt_sha256")
        if token is not None:
            require((sid, path + "/raw_local_receipt/token", digest(encode(token))) in omissions,
                    f"{sid}: receipt omission differs from projection log")
            del block["raw_local_receipt_hex"]
            block["raw_local_receipt_bytes"] = len(raw)
    return admission


def check_finalizations(admission):
    for _, block in finalizations(admission["admission"]):
        check_receipt(block, "raw_local_validation", "validation_sha256")
        check_receipt(block, "raw_selfcheck", "selfcheck_sha256")
        require("token" not in block["raw_local_receipt"], "unexpected receipt token")
        if "raw_local_receipt_hex" in block:
            _, token = check_receipt(block, "raw_local_receipt", "local_receipt_sha256")
            require(token is None and "raw_local_receipt_bytes" not in block,
                    "unprojected duplicate workflow receipt")
        else:
            require(type(block["raw_local_receipt_bytes"]) is int and block["raw_local_receipt_bytes"] > 0
                    and re.fullmatch(r"[a-f0-9]{64}", block["local_receipt_sha256"]),
                    "missing receipt binding")


def changes(root):
    path = root / "data/PROJECTION_CHANGES.jsonl.gz"
    with gzip.open(path) as stream:
        for line in stream:
            yield decode(line)


def omissions(root):
    return {(r["source_id"], r["path"], r["original_value_sha256"])
            for r in changes(root) if r["operation"] == OMIT}


def resolve(obj, parts):
    for part in parts:
        if part == "JSON":
            obj = decode(obj.encode())
        else:
            obj = obj[int(part)] if isinstance(obj, list) else obj[part]
    return obj


def check_projection(root, sources, admissions):
    tables = {"ledger": defaultdict(list), "admission": defaultdict(list), "aliases": defaultdict(list)}
    for row in sources.values():
        tables["ledger"][row["source_id"]].append(row["ledger"])
    for row in admissions:
        tables["admission"][row["source_id"]].append(row["admission"])
        check_finalizations(row)
    for row in rows(root, "aliases"):
        tables["aliases"][row["source_id"]].append(row["provenance"])
    counts = Counter()
    seen = Counter()
    for change in changes(root):
        sid, path = change["source_id"], change["path"]
        top, *parts, key = path.split("/")
        targets = tables[top][sid]
        seen[sid, path] += 1
        parents = []
        for obj in targets:
            try:
                parents.append(resolve(obj, parts))
            except (KeyError, IndexError, TypeError):
                # Multiple admission versions need not contain the same receipt paths.
                continue
        require(0 < seen[sid, path] <= len(parents), f"{sid}: duplicate or unknown projection {path}")
        if change["operation"] == OMIT:
            require(all(key not in parent for parent in parents)
                    and re.fullmatch("[a-f0-9]{64}", change["original_value_sha256"]),
                    f"{sid}: unremoved field {path}")
            counts[re.sub(r"/[0-9]+/", "/*/", path)] += 1
        else:
            require(change["operation"] == REENCODE
                    and re.fullmatch("[a-f0-9]{64}", change["original_string_sha256"])
                    and all(digest(parent[key].encode()) == change["exported_string_sha256"]
                            for parent in parents), f"{sid}: projected string {path}")
    certificate = decode((BASE / "SOURCE_CERTIFICATE.json").read_bytes())
    require(counts == certificate["projection_removed_field_counts"], "wrong projection counts")
    return seen.total()


def baseline_source(row):
    """Undo just the explicitly saved head changes. Preserve all old holds and receipts."""
    if "maintenance" not in row["ledger"]:
        return row
    ledger = row["ledger"].copy()
    update = ledger.pop("maintenance")
    ledger.update(update["prior_fields"])
    old = ledger["canonical"]
    return dict(row, ledger=ledger, current_version_hash=old["current_hash"],
                canonical_state=old["state"], coverage_status=ledger["coverage_status"])


def validate(root):
    """Check all baseline populations, including rows superseded since f22104f."""
    expected = decode((BASE / "logical.json").read_bytes())
    require(digest((root / "data/PROJECTION_CHANGES.jsonl.gz").read_bytes())
            == expected["projection_sha256"], "upstream projection log changed")
    sources = {r["source_id"]: baseline_source(r) for r in rows(root, "sources")}
    prior = {r["version_hash"]: r for r in rows(root, "history") if r.get("record_no")}

    def original_selections():
        for r in rows(root, "records"):
            sid = r["source_id"]
            old = sources[sid]["current_version_hash"]
            if not r["current"] or r["version_hash"] == old:
                yield r
            elif old:
                yield dict(prior[old], current=True)

    admissions = []
    for r in rows(root, "admission"):
        head = sources[r["source_id"]]["ledger"].get("scientific_graph") or {}
        admissions.append(dict(r, active=head.get("binding") == r["binding"]))
    derived = dict(records=original_selections(), admission=admissions, sources=sources.values())
    for name in ("sources", "records", "admission", "originals", "availability", "aliases", "catalogue"):
        require(logical_digest(derived.get(name, rows(root, name))) == expected[name],
                f"{name}: upstream evidence changed or missing")
    return dict(baseline=BASELINE, projection_changes=check_projection(root, sources, admissions),
                omitted_duplicate_receipts=sum("raw_local_receipt_bytes" in b for a in admissions
                                                for _, b in finalizations(a["admission"])))
