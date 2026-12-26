"""Deterministic mechanical reports for selections, predecessors and review attempts."""

from collections import Counter
import gzip
from importlib.metadata import version
from pathlib import Path

from . import registry, validator
from .storage import canonical, compressed, decode, digest, encode, require, rows


def runtime():
    root = Path(__file__).resolve().parents[1]
    sources = ("maintenance/validator/*.py", "maintenance/accounts.py", "maintenance/alternatives.py",
               "maintenance/receipts.py", "maintenance/storage.py", "maintenance/__init__.py",
               "docs/schema/*", "requirements.txt")
    bindings = {path.relative_to(root).as_posix(): digest(path.read_bytes())
                for part in sources for path in sorted(root.glob(part)) if path.is_file()}
    return dict(files=bindings, jsonschema_rs=version("jsonschema-rs"))


def receipt(raw, original, *, witnesses, predecessor, runtime_hash):
    record = canonical(raw)
    doc = record["document"]
    errors = validator.validate(record, original, witnesses=witnesses, predecessor=predecessor)
    require(isinstance(errors, list) and all(isinstance(e, str) for e in errors),
            "malformed mechanical report")
    result = dict(valid=not errors, errors=errors)
    prior = doc["supersedes"]
    return dict(source_id=doc["source_id"], version_hash=digest(raw), record_bytes=len(raw),
                original_hash=digest(original), original_bytes=len(original),
                predecessor=prior and prior["sha256"],
                predecessor_available=prior is not None and predecessor is not None,
                runtime_sha256=runtime_hash, result=result, result_sha256=digest(encode(result)))


def reports(root, runtime_hash):
    witnesses, _ = registry.originals(root)
    assessed = {d["version_hash"] for d in rows(root, "reviews")
                if d["verdict"] == "sound" or (d["verdict"] == "blocked" and d["findings"]
                    and all(f["family"] == "external_gap_only" for f in d["findings"]))}
    saved = {r["version_hash"]: r["record_json"].encode()
             for name in ("records", "history") for r in rows(root, name)}
    for name in ("records", "history"):
        for row in rows(root, name):
            raw = row["record_json"].encode()
            doc = decode(raw)["document"]
            prior = saved.get((doc["supersedes"] or {}).get("sha256"))
            original = witnesses[row["source_id"], row["original_hash"]]
            report = receipt(raw, original, witnesses=witnesses, predecessor=prior, runtime_hash=runtime_hash)
            require(report["version_hash"] == row["version_hash"], "mechanical binding mismatch")
            if report["version_hash"] in assessed:
                result = report["result"]
                require(result["valid"] is True and result["errors"] == [],
                        f"{row['source_id']}: reviewed version has diagnostics: {result['errors'][:3]}")
            yield dict(report, dataset=name)


def validate(root, *, write=False):
    """Report earlier defects without admitting them into the selected population."""
    path = root / "data/MECHANICAL_REPORTS.jsonl.gz"
    engine = runtime()
    pin = digest(encode(engine))
    totals = Counter()
    expected = bytearray()
    for fresh in reports(root, pin):
        name, result = fresh["dataset"], fresh["result"]
        valid = result["valid"] is True and result["errors"] == []
        require(valid or name == "history", f"{fresh['source_id']}: {result['errors'][:8]}")
        totals[name] += 1
        if not valid:
            totals["historical_with_diagnostics"] += 1
        expected.extend(encode(fresh))
    if write:
        path.write_bytes(compressed(expected))
    else:
        require(gzip.decompress(path.read_bytes()) == expected, "mechanical receipts differ")
    return dict(runtime=engine, runtime_sha256=pin, reports=dict(totals),
                jsonl_sha256=digest(expected), jsonl_bytes=len(expected))
