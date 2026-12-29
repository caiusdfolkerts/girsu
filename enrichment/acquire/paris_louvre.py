"""Reconcile additional Louvre entries, including the RTC 326 disagreement."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import louvre, paris_babylone
from ..common import ROOT, p_number, read, write

# P number, museum inventory as printed by CDLI, catalogue label, ARK,
# Louvre principal number and a further museum field where available.
REVIEWED = {
    "P108988": ("AO 02553", "DAS 256", "cl010150145", "AO 2553", "AOTc 256"),
    "P115965": ("Anonymous 115965", "MVN 10, 198", "cl010208779", "AO 32486", None),
    "P128479": ("AO 03163", "RTC 326", "cl010159102", "AO 3463", "RTC 326"),
    "P128499": ("AO 03483", "RTC 346", "cl010159153", "AO 3483", "RTC 346"),
    "P128526": ("AO 03519", "RTC 373", "cl010159683", "AO 3519", "RTC 373"),
    "P200636": ("Sb 06727", "RA 064, 072 6", "cl010180400", "SB 6727", None),
    "P226955": ("AO 12775g", "RIME 3/2.02.01.02, ex. 02", "cl010365763", "AO 12775 G", "TG 3886"),
    "P492207": ("AO 04213", "CCL 1, T.155", "cl010123849", "AO 4213", "CCO T. 155"),
}


def fetch_missing(cache, arks=None):
    """Fetch only the reviewed entry metadata. Do not fetch images."""
    cache.mkdir(parents=True, exist_ok=True)
    rules = None
    if arks is None:
        arks = [entry[2] for entry in REVIEWED.values()]
    for ark in arks:
        if not (ark.startswith("cl") and len(ark) == 11 and ark[2:].isdigit()):
            raise ValueError(f"Invalid Louvre ARK {ark}")
        path = cache / f"{ark}.json.gz"
        if path.exists():
            continue
        if rules is None:
            rules = louvre.policy()
        url = louvre.BASE + ark + ".json"
        with TemporaryDirectory(dir=cache) as scratch:
            temporary = Path(scratch) / f"{ark}.json"
            louvre.fetch(url, temporary, rules)
            packed = Path(scratch) / path.name
            packed.write_bytes(gzip.compress(temporary.read_bytes(), mtime=0))
            packed.replace(path)


def checked(item, payload, epsd, index=None):
    pid = p_number(item["id"])
    cdli_no, designation, ark, principal, additional = REVIEWED[pid]
    if (item.get("museum_no"), item.get("designation")) != (cdli_no, designation):
        raise ValueError(f"{pid} CDLI inventory or designation changed")
    transfer = pid == "P115965"
    if not transfer and 647 not in {c["collection_id"] for c in item["collections"]}:
        raise ValueError(f"{pid} outside CDLI Louvre collection")
    arks = {link["external_resource_key"] for link in item.get("external_resources", [])
            if link.get("external_resource_id") == 259}
    if arks and arks != {ark}:
        raise ValueError(f"CDLI Louvre key changed for {pid}")
    data = json.loads(payload)
    numbers = data["objectNumber"]
    primary = [o["value"] for o in numbers if o["type"] == "Numéro principal"]
    if data["arkId"] != ark or primary != [principal]:
        raise ValueError(f"Unexpected museum identity for {pid}")
    if additional and additional not in {o["value"] for o in numbers}:
        raise ValueError(f"Missing Louvre cross-check {additional}")
    refs = {b["bibliographyDetail"] for b in data["bibliography"] if not b.get("comparison")}
    if designation.startswith(("RTC ", "DAS ")) and designation not in refs:
        raise ValueError(f"Missing bibliography entry {designation}")
    if pid == "P226955" and item["excavation_no"] != additional:
        raise ValueError("Excavation number changed for AO 12775 G")

    conflict = pid == "P128479"
    if conflict:
        locator = [(p["publication_id"], p.get("exact_reference")) for p in item["publications"]]
        if ((1648732, "326") not in locator or "T 639" not in {o["value"] for o in numbers}
                or "RA 5 p. 91" not in refs or data["placeOfDiscovery"] != "Girsu = Tello"
                or epsd["source_id"] != pid or epsd["object"]["museum_no"] != "AO 03463"
                or "RTC 326" not in epsd["details"]["designation"].split(" = ")):
            raise ValueError("RTC 326 requires the reviewed Louvre and ePSD2 concordance")
    elif transfer:
        concordance = paris_babylone.sale(item, epsd, index)
        if (concordance["object"]["museum_no"] != principal
                or not {"MVN 10,198", "MVN 10,199"}.issubset(refs)
                or not any("Maniaczyk" in b["bibliographyRef"] and b["bibliographyDetail"] == "p. 168"
                           for b in data["bibliography"])
                or not all(v in data["description"] for v in ("AO 32486 B", "AO 32486 A"))
                or data["placeOfDiscovery"] != "Drehem"):
            raise ValueError("Check Louvre catalogue, findspot and bibliography for AO 32486")
    elif louvre.inventory(cdli_no).casefold() != louvre.inventory(principal).casefold():
        raise ValueError(f"Inventory mismatch for {pid}")

    # louvre.evidence expects exact case on the prefix and exact inventory.
    # Use the verified museum string for serialization only. Keep both readings.
    digest = hashlib.sha256(payload).hexdigest()
    row = louvre.evidence(dict(item, museum_no=principal), data, digest)
    row["details"]["cdli_museum_no"] = cdli_no
    row["details"]["checked"] = "2026-12-26"
    if conflict:
        row["basis"] = "Louvre catalogue and bibliography give RTC 326. ePSD2 P128479 agrees on RTC 326 and AO 3463."
        row["details"]["cross_check"] = {
            "url": epsd["url"], "museum_no": epsd["object"]["museum_no"],
            "designation": epsd["details"]["designation"],
        }
        row["issues"] = [{"kind": "cdli_inventory_conflict", "value": cdli_no,
                          "detail": f"CDLI {cdli_no} vs Musée du Louvre {principal} for RTC 326."}]
    elif transfer:
        row["status"] = "candidate"
        row["basis"] = (
            "The museum and Maniaczyk pair both MVN 10 numbers with AO 32486. BDTNS names P115965, "
            "whose CDLI record has only no. 198. The findspots and component coverage need review."
        )
        row["details"].update(
            scope="component", cdli_collection_id=1246, cross_check=dict(url=concordance["url"]),
            bdtns_url=index["url"], oracc_url=epsd["url"],
            component_description="The museum identifies B as the tablet and A as its fragmentary envelope.",
        )
        row.setdefault("issues", []).extend([
            *concordance["issues"],
            dict(kind="component_scope",
                 detail="The Louvre dimensions and images cover its combined entry for MVN 10, 198 and 199."),
            dict(kind="publication_locator_difference",
                 detail="The Louvre gives Maniaczyk p. 168. The printed concordance is on p. 169."),
        ])
    elif pid == "P226955":
        row["basis"] += " + matching excavation number TG 3886"
    elif designation.startswith("RTC "):
        row["basis"] += " + matching RTC locator"
    if arks:
        row["basis"] += " + CDLI Louvre key"
    return row


def build(cdli, oracc, cache, index=ROOT / "evidence/bdtns_index.jsonl.gz"):
    epsd = {r["source_id"]: r for r in read(oracc) if r["source_id"] in {"P115965", "P128479"}}
    transfer, = (r for r in read(index) if r["source_id"] == "P115965")
    items = {}
    for item in read(cdli):
        pid = p_number(item["id"])
        if pid in REVIEWED:
            if pid in items:
                raise ValueError(f"Duplicate CDLI source {pid}")
            items[pid] = item
    for pid, (_, _, ark, _, _) in sorted(REVIEWED.items()):
        with gzip.open(cache / f"{ark}.json.gz") as f:
            yield checked(items[pid], f.read(), epsd.get(pid), transfer if pid == "P115965" else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--index", type=Path, default=ROOT / "evidence/bdtns_index.jsonl.gz")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_louvre.jsonl.gz")
    args = parser.parse_args()
    if args.download:
        fetch_missing(args.cache)
    print(write(args.output, build(args.cdli, args.oracc, args.cache, args.index)), "Louvre entries")
