"""Verify neighbouring P numbers without enlarging the Girsu population."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

from ..access import cdli_pointer
from ..common import PID, ROOT, compact, p_number, read
from ..publications import WORK_TABLES
from .cdli import artifact, identifier, physical
from .cdli_inputs import project
from .cdli_api import CDLI
from .cdli_gaps import inspect
from .cdli_rdf import batches, ENDPOINT, ENTITY

# Edition identifiers to check even if an old title has not been made into
# a relation. These are lookup leads from the two Marburg AST editions.
EDITION_LEADS = {
    "P331063", "P355640", "P124759", "P201184", "P117639", "P128583",
    "P202799", "P110499", "P111352", "P133445", "P133622", "P212369",
    "P143069", "P113197", "P256589", "P127441",
    # Földi and Molina 2023 §4, disputed Nisaba 33, 584 / 585.
    "P362378", "P362380", "P361857",
}
OBJECT_LEADS = {
    # BDTNS alternatives to P109176 and P109177. Compare dimensions
    # without transferring them to the Girsu records.
    "P491804", "P491805",
    # Other spellings or competing CDLI numbers on BDTNS detail pages.
    # A designation alone will not distinguish these two inventory claims.
    "P492075", "P272763", "P206265", "P141933", "P142585",
    # eBL joins at BM.100485 and envelope of LB.2291.
    "P584302", "P600950", "P389995",
    # Leiden accession numbers that also occur as separate LB inventories.
    "P390168", "P389966", "P388667", "P388715", "P389402",
}
# A Pinches text number and an old inventory can have the same form.
# Check the published items even if only the inventory is in Girsu.
PINCHES_LEADS = {
    "P212598", "P212599", "P212600", "P212601", "P105723", "P105724",
    "P100839", "P100843", "P100845",
}


def museum_pointers(directory):
    path = directory / "bm.jsonl.gz"
    if not path.exists():
        return
    for row in read(path):
        for item in row.get("publications", ()):
            pid = cdli_pointer(item.get("designation"))
            if pid and pid != row["source_id"]:
                yield row, item, pid


def requested(directory):
    inside = {item["source_id"] for item in read(directory / "girsu.jsonl.gz")}
    found = EDITION_LEADS | OBJECT_LEADS | PINCHES_LEADS
    found.update(pid for _, _, pid in museum_pointers(directory))
    for row in outside_studies(directory):
        found.add(row["source_id"])
    for path in sorted(directory.glob("*.jsonl.gz")):
        if path.name.removesuffix(".jsonl.gz") in WORK_TABLES:
            continue
        with gzip.open(path) as f:
            for line in f:
                if b'"relations"' in line:
                    found.update(r["target"] for r in json.loads(line).get("relations", ()))
                if path.name == "bdtns.jsonl.gz" and b'"linked_p_ids"' in line:
                    found.update(json.loads(line)["details"]["linked_p_ids"])
                if path.name in ("ebl.jsonl.gz", "ebl_supplement.jsonl.gz") and b'"cdli_mismatch"' in line:
                    found.update(issue["detail"].partition(" reports ")[2]
                                 for issue in json.loads(line).get("issues", ())
                                 if issue["kind"] == "cdli_mismatch")
    return {k for k in found-inside if PID.fullmatch(k)}


def outside_studies(directory):
    source = directory.parent / "inputs/joins_outside.json"
    return json.loads(source.read_bytes()) if source.exists() else []


def label_batch(cache, ids, receipts, *, offline=False):
    records = {key: {"rdf_entity": ENTITY + key, "url": artifact(key)} for key in sorted(ids)}
    identifiers = {}
    evidence = defaultdict(dict)
    for pid, p, obj in batches(cache, ids, "targets", 500, receipts, offline=offline):
        row = records[pid]
        if p.endswith("#type"):
            row["entity_type"] = obj
        if p.endswith("#label"):
            row["designation"] = obj
        elif p.endswith("/P1_is_identified_by") and obj.startswith(ENTITY + pid + "#identifier/"):
            identifiers[obj[len(ENTITY):]] = pid
        elif p.endswith("/P46i_forms_part_of") and obj.startswith(ENTITY + "collections/"):
            row.setdefault("collection_ids", []).append(int(obj.rsplit("/", 1)[1]))
        elif p.endswith(("/P31i_was_modified_by", "/P16i_was_used_for")) and "#impression/" in obj:
            row.setdefault("impressions", []).append(obj.removeprefix(ENTITY))
    for key, p, obj in batches(cache, identifiers, "target_identifiers", 600, receipts, offline=offline):
        if p.endswith("/P190_has_symbolic_content"):
            evidence[key]["value"] = obj
        if p.endswith("/P1i_identifies"):
            evidence[key]["owner"] = obj.removeprefix(ENTITY)
    for key, item in sorted(evidence.items()):
        pid = identifiers[key]
        if "owner" in item and item["owner"] != pid:
            raise ValueError(f"Unexpected subject for external identifier {item}")
        if "value" in item:
            suffix = key.split("#identifier/")[1]
            records[pid].setdefault("identifiers", {})[suffix] = item["value"]
    for row in records.values():
        for key in ("collection_ids", "impressions"):
            if key in row:
                row[key].sort()
    return records


def external_record(client, pid):
    path, receipt = client.get("external-" + pid, artifact(pid))
    record, = read(path)
    row = project(record)
    if p_number(row["id"]) != pid:
        raise ValueError(f"Different external record returned for {pid}")
    issues = []
    return compact(dict(receipt=receipt, designation=row.get("designation"), object=physical(row, issues),
                        identifiers=[identifier(item, issues) for item in row.get("external_resources", ())],
                        issues=issues))


def cached_record(cache, pid, item):
    if (cache / f"external-{pid}.json").exists():
        if not (cache / f"external-{pid}.gz").is_file():
            raise FileNotFoundError(f"Missing CDLI response body for {pid}")
        item["catalogue"] = external_record(CDLI(cache), pid)
    if (path := cache / f"gap-{pid}.json").exists():
        item["record_check"] = json.loads(path.read_bytes())


def collect(cache, archive, wanted, *, offline=False):
    archive.mkdir(parents=True, exist_ok=True)
    accumulated = archive / "batches.json"
    batches_done = json.loads(accumulated.read_bytes()) if accumulated.is_file() else []
    known = {pid for batch in batches_done for pid in batch}
    if wanted - known:
        batches_done.append(sorted(wanted - known))
    observations, receipts = {}, []
    for group in batches_done:
        observations.update(label_batch(archive, group, receipts, offline=offline))
    if not offline:
        accumulated.write_text(json.dumps(batches_done) + "\n")
    for p in wanted:
        cached_record(cache, p, observations[p])
    return {"endpoint": ENDPOINT, "requests": receipts,
            "targets": {k:observations[k] for k in sorted(wanted)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linked", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-missing", action="store_true")
    mode.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    output = args.evidence / "cdli_targets.json"
    wanted = requested(args.evidence)
    boundary = args.evidence / "bdtns_boundary.json"
    known = json.loads(boundary.read_bytes())["retained"] if boundary.exists() else {}
    data = collect(args.cache, args.linked, wanted - known.keys(), offline=args.offline)
    for pid in sorted(wanted.intersection(known)):
        item = known[pid]
        item["rdf_receipt"] = "bdtns_boundary.json"
        cached_record(args.cache, pid, item)
        data["targets"][pid] = item
    for row in outside_studies(args.evidence):
        if row["source_id"] in data["targets"]:
            data["targets"][row["source_id"]].setdefault("studies", []).append(row)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    if args.check_missing:
        client = CDLI(args.cache)
        pointers = {p for _, _, p in museum_pointers(args.evidence)}
        for key, row in data["targets"].items():
            if ("designation" not in row or key in EDITION_LEADS or key in pointers) and "record_check" not in row:
                row["record_check"] = inspect(client, key)
                print(key, row["record_check"].get("status"), row["record_check"].get("target"), flush=True)
            if ((key in OBJECT_LEADS or key in pointers) and "catalogue" not in row
                    and row.get("record_check", {}).get("status", 200) == 200):
                row["catalogue"] = external_record(client, key)
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    print(len(wanted), "external P targets or editorial leads")


if __name__ == "__main__":
    main()
