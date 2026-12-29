"""Distinguish two Genouillac transfers at Rouen and the historical HG siglum."""
import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, write

SOURCE = "europe_rouen"
MUSEUM = "Musée des Antiquités, Rouen"
NETWORK = "https://archeologie.culture.gouv.fr/antiquites-orientales/fr/musee-des-antiquites-de-rouen"
IRAQ = ("https://www.cambridge.org/core/journals/iraq/article/abs/"
        "tablettes-de-la-collection-de-michel-de-genouillac/0F5F5E9DD62450665D89B7A7023897A0")
SIGLA = "https://uu.diva-portal.org/smash/get/diva2%3A503415/FULLTEXT01.pdf#page=37"
IMPRINT = "https://www.diva-portal.org/smash/get/diva2%3A503415/FULLTEXT01.pdf#page=4"
# Authoritative article references in the supplied CDLI catalogue.
# The publication concerns the nephew's group. Its abstract does not
# identify each tablet or give individual accession numbers.
MICHEL = {
    507790: "112-114 10", 507791: "114-115 11", 507793: "115-117 13",
    507794: "116-118 14", 507795: "117-119 15", 507796: "118-119 16",
    507797: "118-120 17", 507798: "119-120 18", 507799: "119-121 19",
}
HG = {104798: "09, HG 01", 104799: "10, HG 02", 104806: "11, HG 09"}


def check(row):
    pid = row["id"]
    work, reference, inventory = ((226199, MICHEL[pid], "MAR —") if pid in MICHEL
                                  else (12330, HG[pid], HG[pid].split(", ")[1]))
    match = [p for p in row["publications"] if p["publication_id"] == work
             and p["publication"]["id"] == work and p["entity_id"] == pid
             and p.get("exact_reference", "").strip() == reference and p["publication_type"] == "primary"]
    if len(match) != 1 or row["museum_no"] != inventory or {c["collection_id"] for c in row["collections"]} != {761}:
        raise ValueError(f"Check Rouen link for {p_number(pid)}")


def record(pid):
    details = dict(retrieved="2026-12-27", scope="collection",
                   rights="Source texts and photographs remain with their rights holders. Links only.")
    base = dict(source=SOURCE, source_id=p_number(pid), details=details, status="asserted")
    if pid in MICHEL:
        ref = MICHEL[pid]
        details.update(transfer_year=2017, donor="Michel de Genouillac",
                       previous_owner="Henri de Genouillac", source_credit="Réseau des antiquités orientales en France",
                       transfer_source=NETWORK, publication_source=IRAQ, cdli_reference=ref,
                       context="The abstract identifies the nephew's group. The museum network dates his gift to Rouen.")
        base.update(url=NETWORK, basis="Publication group and museum collection history",
                    object=dict(collection=MUSEUM, acquisition="Michel de Genouillac gift, 2017 (collection)"))
        base["publications"] = [dict(key="cdli:226199", designation="Iraq 79", type="edition", year="2017",
                                     authors="Camille Lecompte and Christine Pariselle",
                                     title="Tablettes de la collection de Michel de Genouillac",
                                     reference=ref, doi="10.1017/irq.2017.8", url=IRAQ)]
    else:
        plate, mark = HG[pid].split(", ")
        details.update(source_credit="Jakob Andersson", siglum="HG", siglum_reference="Abbreviations and Sigla, HG",
                       imprint_source=IMPRINT,
                       historical_collection="French private collection", cdli_reference=HG[pid],
                       museum_history=NETWORK, earlier_bequest_year=1941, later_gift_year=2017)
        base.update(url=SIGLA, basis="Matching edition, plate range and historical HG siglum")
        # Preserve the existing key. The thesis imprint and defence both give 2012.
        base["publications"] = [dict(key="andersson:2013:kingship", designation="Studia Semitica Upsaliensia 28",
                                     year="2012", type="reference", authors="Jakob Andersson",
                                     title="Kingship in the Early Mesopotamian Onomasticon, 2800–2200 BCE",
                                     reference="Abbreviations and Sigla, HG", url=SIGLA)]
        base["issues"] = [dict(kind="transfer_review", detail=(
            f"{mark} on plate {plate} is a historical label. The available sources do not assign this "
            "tablet to either the 1941 bequest or the 2017 gift individually."))]
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    found = set()
    for row in read(args.cdli):
        pid = row["id"]
        if pid in MICHEL or pid in HG:
            check(row)
            if pid in found:
                raise ValueError("Repeated Rouen tablet")
            found.add(pid)
    if found != MICHEL.keys() | HG.keys():
        raise ValueError("Incomplete Rouen selection")
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", (record(pid) for pid in sorted(found))), SOURCE)


if __name__ == "__main__":
    main()
