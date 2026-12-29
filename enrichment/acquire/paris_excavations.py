"""Compare field numbers and materials on Louvre objects, preserving the two authorities."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, write
from .louvre import inventory

PARROT = 1663095
OTHER = {
    # CDLI museum number, Louvre principal number, ARK, CDLI material, Louvre material.
    "P226530": ("AO 00036 + Ist EŞEM 00438", "AO 36", "cl010119588", "clay", "stéatite"),
    "P234639": ("AO 00058", "AO 58", "cl010121681", "limestone", "albâtre (?)"),
    "P315451": ("AO 12774", "AO 12774", "cl010137317", "clay", "pierre"),
    "P498052": ("AO 00153", "AO 153", "cl010121690", "clay", "marbre"),
    "P538727": ("AO 12901", "AO 12901", "cl010137547", "marble", "stéatite (vert : clair)"),
}
NO_MUSEUM_RECORD = {
    "P511527": ("AO —", "T 1478", "178"),
    "P512190": ("AO 15505", "T 0013", "138"),
}
NO_FIELD = {"P511424", "P511435", "P511455", "P511462"}
CONFLICTS = {
    "P511422": ("AO 15481", "T 0299", "T. 504", "034", "cl010140234"),
    "P511430": ("AO 15480", "T 0331", "T. 299", "019", "cl010140233"),
}
NEIGHBOURS = {
    "P511422": ["P511430", "P511448"],
    "P511430": ["P511422"],
    "P511448": ["P511422"],
}
EXCAVATION_DETAIL = (
    "CDLI pairs AO 15480, AO 15481 and AO 15482 with T 0331, T 0299 and T 0504 respectively. "
    "The Louvre gives T. 299, T. 504 and T. 504. The three AO inventories remain separate."
)
TELLO = "https://archive.org/download/tellovingtcampag00parr/tellovingtcampag00parr.pdf"
PATTERNS = {
    # Fragments of the museum description are validation anchors, not search terms for identification.
    "P511430": (("trois scorpions", "quatre oies nageant"),
                "The Louvre describes upper scorpions and four swimming geese below. "
                "TP 331 occurs in both groups on p. 261. TP 36 also appears in both lists."),
    "P511422": (("divinité debout", "trois oies nageant"),
                "The museum describes a standing deity above and swimming geese below. "
                "Parrot puts scorpions below on TP 504. Neither list on p. 261 confirms TP 299."),
    "P511448": (("divinité assise", "deux scorpions face à face"),
                "The Louvre describes intercession before a seated deity above and scorpions below. "
                "Parrot places TP 504 in the intercession group on p. 256 and the lower scorpion group on p. 261."),
}
SUTER = "https://www.academia.edu/3286320/A_Shulgi_Statuette_from_Tello"
SUTER_2010 = "https://www.academia.edu/3286879/Ur_III_Kings_in_Images_A_Reappraisal"
DISHSOURCE = ("https://iris.uniroma1.it/retrieve/e3835316-8bd6-15e8-e053-a505fe0a3de9/"
              "Desset_A%20Sculpted_2016.pdf")
REUSE = "Article link only. Publisher, author, museum and image rights apply."


def field_number(label):
    """Compare only complete, unqualified T or TG numbers."""
    m = re.fullmatch(r"(TG|T)\.? *(\d+)", label)
    if not m:
        raise ValueError(f"Unexpected field number {label!r}")
    return m[1], int(m[2])


def publication(record, number):
    item, = (r for r in record["publications"] if r["publication_id"] == number)
    return item


def seal_material(pid, cdli, materials, text):
    """Compare reported terms. The museum sometimes qualifies an indexed term in prose."""
    if "?" in text:
        if pid not in {"P511423", "P511429", "P511435"}:
            raise ValueError(f"Check qualified material for {pid}")
        return "qualified"
    term, = materials
    labels = {"stone": "pierre", "diorite": "diorite", "shell": "coquillage = coquille",
              "steatite": "stéatite", "serpentine": "serpentine"}
    if labels.get(cdli) == term:
        return "matching"
    if (cdli == "stone" and term in {"serpentine", "stéatite", "marbre", "schiste", "albâtre"}
            or cdli == "clay" and term == "terre cuite"):
        return "louvre_more_specific"
    if cdli == "diorite" and term == "pierre":
        return "cdli_more_specific"
    if term in {"diorite": {"serpentine", "stéatite", "chlorite", "schiste"},
                "steatite": {"serpentine"}, "quartz-dolerite": {"stéatite"},
                "stone": {"coquillage = coquille"}, "clay": {"pierre"}}.get(cdli, set()):
        return "different"
    raise ValueError(f"Review material comparison for {pid}")


def observed_values(pid, cdli, louvre):
    obj = louvre["object"]
    info = louvre["details"]
    cdli_material, = (m["material"]["material"] for m in cdli["materials"])
    museum_material = " / ".join(
        line.partition(" : ")[2] for line in obj["material"].splitlines() if line.startswith("Matériau")
    )
    if (pid != p_number(cdli["id"]) or louvre["source_id"] != pid or louvre["source"] != "louvre"
            or not any(c["collection_id"] == 647 for c in cdli["collections"])):
        raise ValueError(f"{pid} Louvre assignment changed")
    if pid in OTHER:
        values = (cdli["museum_no"], obj["museum_no"], louvre["url"].rsplit("/", 1)[-1],
                  cdli_material, museum_material)
        if values != OTHER[pid]:
            raise ValueError(f"{pid} observations changed")
        material_check = "qualified" if "?" in museum_material else "different"
    else:
        if (obj["museum_no"] != inventory(cdli["museum_no"]) or louvre["status"] != "confirmed"
                or cdli["artifact_type"]["artifact_type"] not in {"Stamp seal", "Cylinder seal"}):
            raise ValueError(f"{pid} seal identification changed")
        terms = [v["value"] for v in info["index"]["material"]]
        material_check = seal_material(pid, cdli_material, terms, museum_material)
    x, y = cdli.get("excavation_no"), obj.get("excavation_no")
    if x and y:
        field_check = "matching" if field_number(x) == field_number(y) else "different"
    else:
        field_check = "cdli_only" if x else "louvre_only" if y else None
    return compact(dict(
        checked="2026-12-26", cdli_museum_no=cdli["museum_no"], louvre_museum_no=obj["museum_no"],
        cdli_excavation_no=x, louvre_excavation_no=y, field_check=field_check,
        cdli_material=cdli_material, louvre_material=museum_material, material_check=material_check,
        louvre_url=louvre["url"], louvre_revision=info.get("updated"), louvre_sha256=info["sha256"],
        attribution="CDLI and Musée du Louvre, Collections. Derived comparison of catalogue labels.",
        louvre_license=info["license"], louvre_terms=info["terms"],
    ))


def compare_tello(row, museum):
    """Use the motifs reported in Parrot 1948 to assess, without replacing, the two inventories."""
    pid = row["source_id"]
    anchors, observation = PATTERNS[pid]
    if not all(word in museum["description"] for word in anchors):
        raise ValueError(f"Check seal iconography for {pid}")
    comparison = dict(
        checked="2026-12-27", source="André Parrot, Tello. Vingt campagnes de fouilles (1877–1933), 1948",
        reference="pp. 256 and 261", intercession_url=TELLO + "#page=286", animal_groups_url=TELLO + "#page=291",
        observation=observation,
        limit="These lists classify motifs by excavation number. They contain no AO concordance.",
    )
    row["details"]["parrot_1948_comparison"] = comparison
    labels = row["details"]
    if pid == "P511430":
        row["issues"].append(dict(
            kind="excavation_number_conflict", scheme="excavation_no",
            value=labels["louvre_excavation_no"], preferred=labels["cdli_excavation_no"],
            detail=EXCAVATION_DETAIL + " Parrot p. 261 supports CDLI T 0331 for AO 15480 by motif.",
        ))
    elif pid == "P511422":
        row["issues"].append(dict(
            kind="excavation_number_conflict", scheme="excavation_no", value=labels["cdli_excavation_no"],
            competing=labels["louvre_excavation_no"],
            detail=EXCAVATION_DETAIL + " Parrot p. 261 conflicts with T. 504 here. T 0299 remains unverified.",
        ))
        sizes = {n["type"]: n["displayDimension"] for n in museum["dimensions"]}
        if sizes != {"Hauteur": "3,3 cm", "Diamètre": "7,5 cm"}:
            raise ValueError("Check Louvre dimensions for AO 15481")
        row["issues"].append(dict(
            kind="louvre_dimension_outlier", value=sizes,
            detail="The Louvre gives a diameter over twice the reported cylinder height. Check both values and units.",
        ))
    else:
        row["issues"].append(dict(
            kind="shared_excavation_number",
            detail=EXCAVATION_DETAIL + " Parrot pp. 256 and 261 support TP 504 here by both registers.",
        ))


def seal(row, cdli, louvre, reference):
    pid = row["source_id"]
    d = row["details"]
    d["cdli_parrot_reference"] = reference
    d["cdli_publication_id"] = PARROT
    d["cdli_seal_no"] = cdli["seal_no"]
    # The Parrot numbers are CDLI's references. They are not inspections of the 1954 plates.
    if pid in NO_FIELD:
        if d["field_check"] != "cdli_only":
            raise ValueError(f"Check museum number type for {pid}")
    elif pid in CONFLICTS:
        if (d["louvre_museum_no"], d["cdli_excavation_no"], d["louvre_excavation_no"],
                reference, louvre["url"].rsplit("/", 1)[-1]) != CONFLICTS[pid]:
            raise ValueError(f"Check excavation labels for {pid}")
    elif d["field_check"] != "matching":
        raise ValueError(f"Check unmatched excavation number for {pid}")
    else:
        row["basis"] += " The CDLI and museum field numbers agree."
    if pid == "P511448":
        if (d["cdli_museum_no"], d["cdli_excavation_no"], d["louvre_excavation_no"],
                reference, louvre["url"].rsplit("/", 1)[-1]) != (
                "AO 15482", "T 0504", "T. 504", "029", "cl010140235"):
            raise ValueError("Check third Tello seal")
    if pid in NEIGHBOURS:
        compare_tello(row, louvre["object"])
        d["compare_field_labels_on"] = NEIGHBOURS[pid]
    if pid == "P511424":
        cite = publication(cdli, 99)
        if (cite["publication"]["year"] != "1920" or cite["exact_reference"] != "T.301"
                or d["cdli_excavation_no"] != "T 0301" or louvre["object"]["date_discovered"] != "1931-1932"
                or {"type": "Numéro catalogue", "value": "CCO T 301"} not in louvre["details"]["numbers"]):
            raise ValueError("Check AO 15420 chronology")
        d["louvre_catalogue_no"] = "CCO T 301"
        row["issues"].append(dict(
            kind="cdli_publication_reference_conflict", key="cdli:99", value="T.301",
            detail=("CDLI cites Delaporte, CCL 1 (1920), T.301. The Louvre dates discovery of "
                    "AO 15420 to 1931–1932 and classifies CCO T 301 as a catalogue number. "
                    "The CDLI excavation number T 0301 has a different function. Check the original edition."),
        ))
    if pid == "P511526":
        if publication(cdli, 1776129)["exact_reference"] != "32":
            raise ValueError("Check Iraq 50 no. 32")
        d["cdli_cross_reference"] = dict(
            key="cdli:1776129", reference="32", url="https://doi.org/10.2307/4200280",
            scope="CDLI refers to L. al-Gailani Werr, Iraq 50. Only publication metadata checked.",
        )


def illustration(kind, url, reference, scope, credit):
    return dict(kind=kind, url=url, reference=reference, scope=scope, credit=credit, rights=REUSE)


def statuette(row, cdli, louvre):
    if (publication(cdli, 1645537)["exact_reference"] != "01.02.055, ex. 01"
            or not any(p.get("reference") == "E3/2.1.2.55" for p in louvre["publications"])):
        raise ValueError("Check joined statuette RIME locator")
    row.update(
        basis="Suter explicitly joins AO 36 and EŞEM 438. Both numbers and the RIME text agree with CDLI.",
        status="confirmed", url="https://doi.org/10.2307/1359846",
        object=dict(museum_no="AO 36 + EŞ 438", material="steatite",
                    dimensions="Approximate height of the joined fragments 20 cm"),
        publications=[
            dict(title="A Shulgi Statuette from Tello", designation="JCS 43–45, pp. 63–70",
                 authors="Claudia E. Suter", type="edition", year="1991–1993", doi="10.2307/1359846",
                 reference="pp. 63–65, notes 1–2 and figs. 1–3", url="https://doi.org/10.2307/1359846"),
            dict(title="Ur III Kings in Images: A Reappraisal", authors="Claudia E. Suter", type="discussion",
                 designation="Your Praise is Sweet, pp. 319–349", year="2010",
                 reference="pp. 322–323, fig. 3 and n. 12", url=SUTER_2010),
        ],
        resources=[
            illustration("photo", SUTER, "JCS 43–45, p. 64 fig. 1", "lower body, Istanbul EŞEM 438", "Alex Silber"),
            illustration("photo", SUTER, "JCS 43–45, p. 64 fig. 2", "upper body, Louvre AO 36",
                         "Musée du Louvre, Département des Antiquités orientales"),
            illustration("drawing", SUTER, "JCS 43–45, p. 65 fig. 3", "joined fragments",
                         "Claudia E. Suter with Phoebe Adams"),
            illustration("drawing", SUTER_2010, "Suter 2010, p. 322 fig. 3", "joined fragments",
                         "Phoebe Adams"),
        ],
    )
    row["details"].update(
        article_url=SUTER, rights=REUSE, joined_reference="Suter 2010, p. 323 n. 12",
        measurements_reference="JCS 43–45, p. 63 and Suter 2010, p. 323",
        scope_note=("Only the upper fragment is in the cited Louvre entry. Suter describes both fragments "
                    "together. The drawing in the later discussion may repeat the earlier illustration."),
    )


def dish(row, cdli, louvre):
    doi = "10.1086/684811"
    pub = publication(cdli, 1768956)["publication"]
    measurements = {v["type"]: v["displayDimension"] for v in louvre["object"]["dimensions"]}
    if (pub["how_published"] != "https://doi.org/" + doi or measurements != {
            "Longueur": "17,8 cm", "Largeur": "13,5 cm", "Hauteur": "6 cm"}):
        raise ValueError("Check AO 153 publication and museum dimensions")
    author = "François Desset, Gianni Marchesi, Massimo Vidale and Johannes Pignatti"
    credit = "E. Loliva, courtesy Musée du Louvre"
    row.update(
        basis="The AO 153 dish is named in the article title and linked by DOI in CDLI.",
        status="confirmed", url=pub["how_published"],
        object=dict(dimensions="Surviving fragment 14 × 12 × 6 cm",
                    material="Dark grey Permian limestone with fossil corals"),
        publications=[dict(
            key="cdli:1768956", title=pub["title"], designation="JNES 75 (pp. 71-84)", type="discussion",
            authors=author, year="2016", doi=doi, reference="pp. 72–76, figs. 1–6", url=pub["how_published"],
        )],
        resources=[
            illustration("photo", DISHSOURCE, "p. 72 fig. 1", "outer surface", credit),
            illustration("photo", DISHSOURCE, "p. 73 fig. 2", "inner surface", credit),
            illustration("photo", DISHSOURCE, "p. 74 fig. 3", "section", "M. Vidale, courtesy Musée du Louvre"),
            illustration("drawing", DISHSOURCE, "p. 75 fig. 4a", "reconstruction model",
                         "A. Cherubini and M. Vidale"),
            illustration("drawing", DISHSOURCE, "p. 75 fig. 4b", "reconstruction", "M. Vidale and F. Desset"),
            illustration("photo", DISHSOURCE, "p. 76 figs. 5–6", "details of the lion", credit),
        ],
    )
    row["issues"].append(dict(
        kind="measurement_difference",
        detail=("Desset et al. p. 72 give 14 × 12 × 6 cm for the fragment. The Louvre gives length 17.8 cm, "
                "width 13.5 cm and height 6 cm. No reconciliation of the measurement axes is assumed."),
    ))
    row["details"].update(
        article_url=DISHSOURCE, rights=REUSE, measurements_reference="p. 72", material_reference="p. 74",
        reconstruction=dict(rim_diameter="about 36 cm", reference="p. 72 and fig. 4b", status="candidate"),
    )


def entry(pid, cdli, louvre, reference=None):
    d = observed_values(pid, cdli, louvre)
    row = dict(source="paris_excavations", source_id=pid, url=louvre["url"], status="asserted",
               basis="CDLI collection 647 and Louvre principal inventory agree.", details=d, issues=[])
    if d["material_check"] in ("qualified", "different"):
        note = (" The museum entry qualifies the identification." if d["material_check"] == "qualified" else "")
        if pid == "P498052":
            note += " Desset et al. identify fossiliferous limestone."
        row["issues"].append(dict(
            kind="qualified_material" if d["material_check"] == "qualified" else "material_difference",
            detail=f"CDLI gives {d['cdli_material']}. The Louvre gives {d['louvre_material']}." + note,
        ))
    if pid == "P226530":
        statuette(row, cdli, louvre)
    elif pid == "P498052":
        dish(row, cdli, louvre)
    elif pid not in OTHER:
        seal(row, cdli, louvre, reference)
    return compact(row)


def build(cdli, louvre):
    objects = {}
    for r in read(louvre):
        objects.setdefault(r["source_id"], []).append(r)
    result, missing = {}, set()
    for r in read(cdli):
        pid = p_number(r["id"])
        ref = None
        if pid not in OTHER:
            if not any(c["collection_id"] == 647 for c in r.get("collections", ())):
                continue
            if not any(p["publication_id"] == PARROT for p in r["publications"]):
                continue
            ref = publication(r, PARROT)["exact_reference"]
            if pid in NO_MUSEUM_RECORD:
                if pid in objects or NO_MUSEUM_RECORD[pid] != (r["museum_no"], r["excavation_no"], ref):
                    raise ValueError(f"Revisit missing Parrot match {pid}")
                missing.add(pid)
                continue
        obj, = objects[pid]
        if pid in result:
            raise ValueError(f"Duplicate CDLI entry {pid}")
        result[pid] = entry(pid, r, obj, ref)
    fields = Counter(r["details"].get("field_check") for pid, r in result.items() if pid not in OTHER)
    if (missing != set(NO_MUSEUM_RECORD) or not set(OTHER).issubset(result)
            or fields != {"matching": 74, "different": 2, "cdli_only": 4}):
        raise ValueError("Check Parrot and Louvre coverage")
    return [result[pid] for pid in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--louvre", type=Path, default=ROOT / "evidence/louvre.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_excavations.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.louvre)), "field number and material checks")
