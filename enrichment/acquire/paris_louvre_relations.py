"""Reciprocal Louvre catalogue links to related objects, kept apart from P identities."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from typing import NamedTuple

from . import louvre, paris_louvre
from ..common import ROOT, p_number, read, write


class Pair(NamedTuple):
    cdli_no: str
    inventory: str
    ark: str
    other_ark: str
    other_inventory: str
    link: str
    inverse: str
    modified: str
    digest: str


REVIEWED = {
    "P226933": Pair(
        "AO 00191", "AO 191", "cl010143866", "cl010144428", "AO 197", "Fragment", "Fragment",
        "2026-05-19", "a1939153671aea8c4288f7c7d598a7645f883d9ef4c693fc438bac16e9763aab",
    ),
    "P498052": Pair(
        "AO 00153", "AO 153", "cl010121690", "cl010210609", "AOmg 219", "Copie", "Original",
        "2026-07-27", "4727df8490f6f4cef2e252cc1890a5c0a85dc9a507bbe9c4338168a03008db7f",
    ),
}


def validate_target(payload, pair, source):
    """Optionally compare the hand-checked table with the downloaded JSON."""
    target = json.loads(payload)
    if (hashlib.sha256(payload).hexdigest() != pair.digest or target["arkId"] != pair.other_ark
            or target["url"] != louvre.BASE + pair.other_ark or target["collection"] != louvre.DEPARTMENT
            or (target.get("modified ") or target["modified"]) != pair.modified
            or target["relatedWork"] != [dict(objectUrl=source["url"], type=pair.inverse)]
            or target["objectNumber"] != [dict(value=pair.other_inventory, type="Numéro principal")]):
        raise ValueError(f"Review changes at {pair.other_ark}")
    if pair.link == "Fragment":
        if (target["dimension"] != source["object"]["dimensions"]
                or target["materialsAndTechniques"] != source["object"]["material"]
                or "Dédicace à Lukami du roi Shulgi" not in target["inscriptions"]
                or [p["bibliographyDetail"] for p in target["bibliography"]] !=
                ["E2.1.4.41", "FAOS 7 - Naramsin 14 Text H"]):
            raise ValueError("Check AO 197 description and references")
    else:
        if (target["title"] != "Moulage et reconstitution du plat AO 153"
                or "plâtre" not in target["materialsAndTechniques"]
                or [n["displayDimension"] for n in target["dimension"]] != ["36 cm", "6 cm"]):
            raise ValueError("Check AOmg 219 cast description")


def checked(item, source, cache=None):
    pid = p_number(item["id"])
    pair = REVIEWED[pid]
    url = louvre.BASE + pair.other_ark
    if (item["museum_no"] != pair.cdli_no
            or not any(c["collection_id"] == 647 for c in item["collections"])
            or source["source_id"] != pid or source["url"] != louvre.BASE + pair.ark
            or source["object"]["museum_no"] != pair.inventory or source["status"] != "confirmed"
            or source["details"]["related_work"] != [dict(objectUrl=url, type=pair.link)]):
        raise ValueError(f"Review Louvre related work at {pid}")
    if cache:
        with gzip.open(cache / f"{pair.other_ark}.json.gz", "rb") as f:
            validate_target(f.read(), pair, source)

    fragment = pair.link == "Fragment"
    details = dict(
        checked="2026-12-26", attribution=louvre.SOURCE, license="Etalab Open Licence (entry text only)",
        terms=louvre.TERMS, related_metadata_url=url + ".json", related_sha256=pair.digest,
        related_updated=pair.modified, source_museum_number=pair.inventory, source_ark=pair.ark,
        related_museum_number=pair.other_inventory, scope="related_work",
        limit="Related entry only. Its inventory and images are kept separate from the CDLI record.",
    )
    row = dict(
        source_id=pid, source="paris_louvre_relations", status="confirmed", url=source["url"],
        basis="The two Louvre records link to each other in relatedWork.",
        relations=[dict(
            target=pair.other_ark, target_scheme="louvre", url=url, identity_merge=False,
            kind="related_fragment" if fragment else "has_reconstruction",
            evidence=f"{pair.inventory} → {pair.other_inventory} ({pair.link}), reverse link ({pair.inverse}).",
            forward_label=pair.link, reverse_label=pair.inverse,
        )],
        details=details,
    )
    if fragment:
        if ("Dédicace de Lukami pour la vie de Shulgi" not in source["object"]["inscriptions"] or
                not any(p.get("reference") == "E3/2.1.2.2010" for p in source["publications"])):
            raise ValueError("Check AO 191 inscription and bibliography")
        details.update(
            agreement="Both entries report the same dimensions, alabaster and a dedication naming Lukami and Shulgi.",
            source_reference="E3/2.1.2.2010", related_references=["E2.1.4.41", "FAOS 7 - Naramsin 14 Text H"],
        )
        row["issues"] = [dict(kind="related_entry_difference", detail=(
            "AO 191 names Lukami as dedicator. AO 197 reverses that reading and lists Akkadian royal texts "
            "alongside a Shulgi date. The reciprocal fragment links leave the physical relationship open."
        ))]
    else:
        details.update(
            related_type="Painted plaster cast and reconstruction of AO 153",
            related_dimensions=dict(diameter="36 cm", height="6 cm"),
            limit="The dimensions and photographs on AOmg 219 concern the reconstruction alone.",
        )
    return row


def build(cdli, louvre_evidence, cache=None):
    sources = {}
    for r in read(louvre_evidence):
        if r["details"].get("related_work"):
            pid = r["source_id"]
            if pid in sources:
                raise ValueError(f"Review repeated link at {pid}")
            sources[pid] = r
    if sources.keys() != REVIEWED.keys():
        raise ValueError("Louvre related links changed")
    result = {}
    for item in read(cdli):
        pid = p_number(item["id"])
        if pid in sources:
            if pid in result:
                raise ValueError(f"Duplicate CDLI entry at {pid}")
            result[pid] = checked(item, sources[pid], cache)
    if result.keys() != sources.keys():
        raise ValueError("Missing linked object")
    return [result[pid] for pid in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--louvre", type=Path, default=ROOT / "evidence/louvre.jsonl.gz")
    parser.add_argument("--cache", type=Path, help="Also validate the reviewed related entry JSON files.")
    parser.add_argument("--download", action="store_true", help="Fetch the two related entries if missing.")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_louvre_relations.jsonl.gz")
    args = parser.parse_args()
    if args.download:
        if not args.cache:
            parser.error("--download requires --cache")
        paris_louvre.fetch_missing(args.cache, [v.other_ark for v in REVIEWED.values()])
    print(write(args.output, build(args.cdli, args.louvre, args.cache)), "reciprocal museum relations")
