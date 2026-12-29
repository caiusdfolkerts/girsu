"""Collate the RIME 3/2 exemplars in the ETCSRI and ePSD2 royal catalogues."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from zipfile import ZipFile

from ..common import ROOT, atf_profile, compact, p_number, read, sha, write
from .istanbul import publications

RIME = 1645537
ORACC = "https://oracc.museum.upenn.edu"
DIGESTS = {
    "etcsri": "66991601df193a5cb93bccf92e9051e86a98fbb668a9dd343477d14f0c9d54d6",
    "epsd2/royal": "f94bacbfecaed8741aa5cdd0239075d122976fdff2729ddac84303cfde6b997e",
}
# One inventory placeholder is an em dash in CDLI. Seven ETCSRI labels
# include a second number in parentheses, missing from the CDLI field.
ALTERNATE = {
    "P226572": ("Ist EŞEM —", "Ist EŞEM -"),
    "P226920": ("NYPLC 150", "NYPLC 150 (Eames FF1)"),
    "P226950": ("AO 11924", "AO 11924 (TG 1027)"),
    "P226951": ("AO 11925", "AO 11925 (TG 0070)"),
    "P226953": ("AO 12210", "AO 12210 (TG 0697)"),
    "P226955": ("AO 12775g", "AO 12775g (TG 3886)"),
    "P226961": ("AO 15306", "AO 15306 (T 0031 ?)"),
    "P226962": ("AO 16650", "AO 16650 (TG 1459)"),
}


def catalogue(folder, project):
    path = folder / (project.replace("/", "-") + ".zip")
    if sha(path) != DIGESTS[project]:
        raise ValueError(f"Check ORACC release for {project}")
    with ZipFile(path) as archive:
        data = json.loads(archive.read(f"{project}/catalogue.json"))
    if not data["license-url"].startswith("https://creativecommons.org/publicdomain/zero/"):
        raise ValueError(f"Check license for {project}")
    return data["members"], data["UTC-timestamp"]


def line_labels(node):
    if node.get("node") == "d" and node.get("type") == "line-start":
        yield node["label"]
    for child in node.get("cdl", ()):
        yield from line_labels(child)


def composite_text(archive, q):
    path = f"etcsri/corpusjson/{q}.json"
    if path not in archive.namelist():
        return {}
    text = json.loads(archive.read(path))
    if text["textid"] != q:
        raise ValueError(f"Wrong ETCSRI text for {q}")
    labels = list(line_labels(text))
    return dict(timestamp=text["UTC-timestamp"], numbered_lines=len(labels),
                first_label=labels[0], last_label=labels[-1])


def labels(entry, ids):
    """Treat the parallel inventory list as a hypothesis tested against CDLI."""
    inventory = entry.get("exemplar_info", "").split("; ")
    if len(inventory) != len(ids):
        return {}
    return dict(zip(ids, inventory))


def compare_inventory(p, museum, inventory, issues):
    if not inventory:
        issues.append(dict(
            kind="parallel_list_length",
            detail="ETCSRI gives four P numbers and three labels. The inventory labels are unpaired.",
        ))
        return "unpaired"
    if inventory == museum:
        return "placeholder" if museum == "unknown" or museum.startswith("Anonymous ") else "exact"
    if ALTERNATE.get(p) == (museum, inventory):
        return "placeholder" if p == "P226572" else "additional_parenthesis"
    if p == "P226982" and (museum, inventory) == ("AO —", "U -)"):
        issues.append(dict(
            kind="inventory_difference",
            detail="The ETCSRI list has U -) at this position. CDLI gives AO —. Neither is a secure inventory number.",
        ))
        return "conflicting_placeholders"
    raise ValueError(f"Check the ETCSRI inventory list at {p}")


def exemplar(p, record, q, entry, ep, inventory, context, text):
    ref, = publications(record)[RIME]
    title = entry["primary_publication"]
    composite, = record["composites"]
    if (composite["composite_no"] != q or
            p_number(composite["composite"]["id"]) != entry["cdli_composite_id"] or
            composite["composite"]["designation"] != title or
            title != "RIME 3/2." + ref.lstrip(".").split(",")[0] + " composite" or
            p not in ep["sources"].split()):
        raise ValueError(f"Check the RIME relation for {p}")
    issues = []
    check = compare_inventory(p, record["museum_no"], inventory, issues)
    details = dict(
        scope="exemplar_to_composition", catalogues=context,
        cdli_museum_no=record["museum_no"], cdli_publication_id=RIME,
        cdli_reference=ref, cdli_composite_id=entry["cdli_composite_id"],
        oracc_composite=q, etcsri_designation=entry["designation"],
        etcsri_rime_no=entry["rime_no"], etcsri_listing=inventory,
        inventory_check=check, etcsri_composite_text=text,
        etcsri_composite_provenience=entry["provenience"],
        epsd2_composite_provenience=ep["provenience"],
        epsd2_distribution=ep["distribution"],
        epsd2_designation=ep["designation"],
        epsd2_primary_edition=ep.get("primary_edition"),
    )
    atf = record.get("inscription", {}).get("atf", "")
    if atf:
        details["cdli_numbered_lines"] = atf_profile(atf)["numbered_lines"]
        details["cdli_reconstruction_marker"] = "# reconstruction" in atf
        if atf.startswith(f"&{p} = "):
            details["cdli_atf_header"] = atf.splitlines()[0].split(" = ", 1)[1]
        if "@tablet" in atf and record.get("artifact_type", {}).get("artifact_type") in (
                "cone", "canephor", "statuette"):
            issues.append(dict(
                kind="atf_object_marker",
                detail="The ATF uses @tablet. The CDLI object type is " +
                       record["artifact_type"]["artifact_type"] + ".",
            ))
    else:
        details["cdli_numbered_lines"] = 0
    if entry["provenience"] != ep["provenience"]:
        issues.append(dict(
            kind="composite_provenience_difference",
            detail="The composition catalogues give different places. The labels apply to the composition.",
        ))
    if p == "P226530":
        issues.append(dict(
            kind="material_difference",
            detail="ETCSRI describes steatite, as does the Louvre for AO 36. CDLI records clay.",
        ))
        details["etcsri_material"] = entry["material"]
        details["louvre_url"] = "https://collections.louvre.fr/ark:/53355/cl010119588"
    if p == "P226956":
        details["line_scope"] = "The ATF has 17 numbered entries and marks column 2 broken. ETCSRI lists 32 lines."
    if p == "P226963":
        details["line_scope"] = "The ATF counts an opening ellipsis as line 1′. ETCSRI starts its numbering after a gap."
    if p == "P226530":
        details["line_scope"] = "The ATF has nine numbered entries and marks the second column broken. ETCSRI lists ten lines."
    if p == "P226980":
        details["line_scope"] = "Two ATF sequences of eleven lines under a single paired exemplar number."
    if p == "P234639":
        details["etcsri_publication_history"] = entry["publication_history"]
        issues.append(dict(
            kind="attribution_difference",
            detail="ETCSRI assigns the plaque to Šulgi 99add. ePSD2 keeps Gudea as ruler and cites RIME 3/1. "
                   "The CDLI ATF header gives add91 while the catalogue gives add099.",
        ))
    if p == "P315457":
        issues.append(dict(
            kind="edition_number_difference",
            detail="ETCSRI names Šulgi 90add, ePSD2 gives an unattributed 90add, and CDLI lists add098.",
        ))
    details["etcsri_composite_object_type"] = entry["object_type"]
    details["etcsri_composite_material"] = entry["material"]
    url = f"{ORACC}/etcsri/{q}"
    publication = dict(
        key="cdli:1645537", designation="RIME 3/2", type="edition", reference=ref,
        authors="Douglas R. Frayne", title="Ur III Period (2112-2004 BC)", year="1997",
        publisher="University of Toronto Press", series="Royal Inscriptions of Mesopotamia Early Periods",
        volume="3/2",
    )
    locator = re.fullmatch(r"RIME 3/2, p\. (\d+), (E[\d/.]+)", ep.get("primary_edition", ""))
    if locator:
        publication["page"] = str(int(locator[1]))
        publication["composition_number"] = locator[2]
        details["page_scope"] = "Composition page cited in ePSD2, not verified against the book."
    return compact(dict(
        source_id=p, source="istanbul_royal", status="asserted",
        basis="Explicit P number in ETCSRI and ePSD2, checked against the CDLI composite and exemplar.",
        url=url, publications=[publication], details=compact(details), issues=issues,
    ))


def build(records, folder):
    et, et_time = catalogue(folder, "etcsri")
    ep, ep_time = catalogue(folder, "epsd2/royal")
    context = dict(
        etcsri=et_time, epsd2_royal=ep_time, rights="CC0 1.0, ORACC JSON catalogues",
        credit="Electronic Text Corpus of Sumerian Royal Inscriptions and ePSD2 Royal Inscriptions",
    )
    by_id = {p_number(row["id"]): row for row in records
             if any(item["publication_id"] == RIME for item in row.get("publications", ()))}
    result = {}
    with ZipFile(folder / "etcsri.zip") as archive:
        for q, entry in et.items():
            ids = entry.get("cdli_id_numbers", "").split("; ")
            selected = by_id.keys() & set(ids)
            if not selected or entry.get("object_type") == "seal (not impression)":
                continue
            if len(set(ids)) != len(ids) or result.keys() & selected:
                raise ValueError(f"Duplicate exemplar in {q}")
            inventory = labels(entry, ids)
            text = composite_text(archive, q)
            for p in selected:
                result[p] = exemplar(p, by_id[p], q, entry, ep[q], inventory.get(p), context, text)
    if len(result) != 94:
        raise ValueError("Check royal inscription coverage")
    return [result[p] for p in sorted(result)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--cache", type=Path, required=True, help="Local ORACC zip files")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_royal.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), args.cache)), "records")


if __name__ == "__main__":
    main()
