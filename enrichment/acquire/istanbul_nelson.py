"""Audit references to Nelson’s catalogue of tablet-container labels."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, write

NELSON = 1643628
KEIBI = "https://vergil.uni-tuebingen.de/keibi/Record/KEI00077120"
KM = {
    "P115804": ("KM 89046", "no. 071", "220 071"),
    "P115808": ("KM 89075", "no. 194", "351 194"),
    "P234868": ("KM 89078", "p. 037 KM 89078", "183 037"),
}
EXCLUDED = {"P104927", "P116272", "P119715", "P129850"}


def select(records):
    chosen = {}
    groups = defaultdict(list)
    for record in records:
        for link in record.get("publications", ()):
            if link["publication_id"] != NELSON:
                continue
            p = p_number(record["id"])
            if p in chosen or record["artifact_type"]["artifact_type"] != "tag":
                raise ValueError(f"Check CDLI label {p}")
            chosen[p] = record, link
            ref = link.get("exact_reference")
            if p in EXCLUDED:
                if link.get("publication_comments") != "unusable" or ref not in (None, "p. 435"):
                    raise ValueError(f"Check rejected label {p}")
            elif p in KM:
                if (record["museum_no"], ref) != KM[p][:2]:
                    raise ValueError(f"Check KM reference {p}")
                groups[KM[p][2].split()[1]].append(p)
            else:
                number = re.fullmatch(r"no\. ([0-9]{3})", ref)
                if number is None:
                    if (p, ref) != ("P315760", "no. 182`"):
                        raise ValueError(f"Check Nelson number {p}")
                    groups["182"].append(p)
                else:
                    groups[number[1]].append(p)
    duplicates = {k: sorted(v) for k, v in groups.items() if len(v) > 1}
    if len(chosen) != 180 or duplicates != {"180": ["P129824", "P316280"]}:
        raise ValueError("Check label coverage and repeated numbers")
    return chosen


def provenance(folder, chosen):
    data = {}
    for name in ("bdtns", "oracc", "bdtns_remarks", "istanbul_toledo"):
        data[name] = {r["source_id"]: r for r in read(folder / f"{name}.jsonl.gz") if r["source_id"] in chosen}
    if set(data["oracc"]) != set(chosen) or len(data["bdtns"]) != 154:
        raise ValueError("Check linked label catalogues")
    return data


def comparison(p, record, reference, data):
    ora = data["oracc"][p]
    if "pisan-dub-ba" not in ora["details"]["subgenre"]:
        raise ValueError(f"Check ORACC subgenre at {p}")
    bdt = data["bdtns"].get(p, {})
    links = [x for x in bdt.get("publications", ()) if x.get("key") == "bdtns:B000697"]
    details = dict(
        cdli_museum_no=record["museum_no"], cdli_publication_id=NELSON, cdli_reference=reference,
        oracc_url=ora["url"], oracc_subgenre=ora["details"]["subgenre"], bdtns_url=bdt.get("url"),
    )
    if not links:
        if bool(bdt) != (p in EXCLUDED) or not record["museum_no"].startswith("BM "):
            raise ValueError(f"Check omitted catalogue reference at {p}")
        details["comparison"] = "CDLI reference only"
        return details
    link, = links
    if bdt["status"] != "confirmed" or bdt["details"]["genre"] != "pisan dub-ba":
        raise ValueError(f"Check BDTNS record {p}")
    details.update(bdtns_reference=link["reference"], comparison="CDLI and BDTNS")
    if p in KM:
        code = KM[p][2]
        if link["reference"] != code or link["designation"] not in ora["details"]["designation"].split(" = "):
            raise ValueError(f"Check Nelson primary designation at {p}")
        note = data["bdtns_remarks"][p]
        fact = note["details"]["remarks"][0]["facts"][0]
        if fact["kind"] != "published_number" or fact["value"] != "UofM " + record["museum_no"][3:]:
            raise ValueError(f"Check historical inventory at {p}")
        details.update(published_inventory=fact["value"], reference_source=note["url"],
                       oracc_designation=ora["details"]["designation"])
    elif int(link["reference"].split()[-1]) != int(reference.split()[-1]):
        raise ValueError(f"Check catalogue reference at {p}")
    return details


def build(records, folder):
    chosen = select(records)
    data = provenance(folder, chosen)
    for p, (record, link) in sorted(chosen.items()):
        ref = link.get("exact_reference")
        details = comparison(p, record, ref, data)
        issues = []
        if p in EXCLUDED:
            details["cdli_publication_comment"] = link["publication_comments"]
            details["scope"] = "historical exclusion"
        if p in KM:
            details["scope"] = "primary edition citation"
            if p == "P234868":
                issues.append(dict(
                    kind="page_number_difference",
                    detail="CDLI labels 037 as a page. BDTNS and ORACC give 183 037, with 037 in the item position.",
                ))
        if p in ("P129824", "P316280"):
            note = data["bdtns_remarks"]["P129824"]
            facts = note["details"]["remarks"][0]["facts"]
            if facts[0]["inventories"] != ["BM 015089", "BM 015035"] or facts[1]["inventory"] != "BM 015001":
                raise ValueError("Check the BM label comparison")
            details["comparison_note"] = dict(url=note["url"], facts=facts)
            issues.append(dict(
                kind="shared_reference", detail="CDLI gives no. 180 to both BM 015035 and BM 015089. "
                "The BDTNS note discusses copies and the separate BM 015001. The inventory numbers stay distinct.",
            ))
        if p == "P315760":
            issues.append(dict(kind="reference_punctuation", detail="The trailing mark in the CDLI locator is retained."))
        if p == "P104756":
            toledo = data["istanbul_toledo"][p]
            pages = next(x["reference"] for x in toledo["publications"] if x["key"] == f"cdli:{NELSON}")
            if pages != "pp. 308–309":
                raise ValueError("Check Toledo pagination")
            details["museum_citation"] = dict(url=toledo["url"], reference=pages)
        publication = dict(
            key=f"cdli:{NELSON}", designation="Nelson pisan-dub-ba",
            title="Pisan-dub-ba Texts from the Sumerian Ur III Dynasty",
            authors="Richard Carroll Nelson", year="1976", institution="University of Minnesota",
            type="history" if p in EXCLUDED else "study", url=KEIBI,
            reference=ref, microfilm="76-27,824",
        )
        if p in KM:
            publication["type"] = "edition"
            publication["reference"] = details["bdtns_reference"]
        yield compact(dict(
            source_id=p, source="istanbul_nelson", status="asserted",
            basis="CDLI publication record checked against the ORACC subgenre and available BDTNS citations.",
            url=KEIBI, publications=[compact(publication)], details=compact(details), issues=issues,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_nelson.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
