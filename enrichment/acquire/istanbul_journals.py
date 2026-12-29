"""Reconcile ZAs and JCS edition labels with ORACC and BDTNS without changing provenance."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul import publications

ZA_12, NAMRAK, ZA_53, JCS_54 = 49494, 49499, 49508, 117385
WORKS = {
    ZA_53: dict(
        designation="ZA 53", year="1959", pages="51–92",
        authors="M. Çiğ, H. Kızılyay, A. Falkenstein",
        title="Neue Rechts- und Gerichtsurkunden der Ur III-Zeit aus Lagaš aus den Sammlungen der Istanbuler Archäologischen Museen",
        doi="10.1515/zava.1959.53.1.51",
    ),
    JCS_54: dict(
        designation="JCS 54", year="2002", pages="1–23",
        authors="Tohru Ozaki, Fatma Yıldız",
        title="Neue Ur-III Texte in den Nippur- und Puzriš-Dagan-Sammlungen der Archäologischen Museen zu Istanbul",
        doi="10.2307/1360039",
    ),
}

# P, CDLI inventory, exact edition reference, published page and item
# as independently indexed by ORACC. Do not normalize 17a and 17b together.
ZA_LEGAL = (
    (142537, "11063", "p. 052 01", "52 no. 1"),
    (142538, "11070", "p. 054 02", "54 no. 2"),
    (142539, "11074", "p. 054 03", "54 no. 3"),
    (142540, "11079", "p. 055 04", "55 no. 4"),
    (142541, "11050", "p. 056 05", "56 no. 5"),
    (332629, "11061", "p. 061 06", "61 no. 6"),
    (142542, "11089", "p. 063 07", "63 no. 7"),
    (142543, "11090", "p. 066 08", "66 no. 8"),
    (142544, "11066", "p. 068 09", "68 no. 9"),
    (142545, "11069", "p. 069 10", "69 no. 10"),
    (142546, "11071", "p. 070 11", "70 no. 11"),
    (142547, "11072", "p. 072 12", "72 no. 12"),
    (142548, "11073", "p. 072 13", "72 no. 13"),
    (142549, "11077", "p. 073 14", "73 no. 14"),
    (142550, "11075", "p. 074 15", "74 no. 15"),
    (142551, "11076", "p. 074 16", "74 no. 16"),
    (142552, "11004", "p. 075 17", "75 no. 17a"),
    (500221, "11067", "p. 075 17b", "75 no. 17b"),
    (142553, "11060", "p. 078 18", "78 no. 18"),
    (142554, "11059", "p. 079 19", "79 no. 19"),
    (142555, "11051", "p. 080 20", "80 no. 20"),
    (142556, "11078", "p. 081 21", "81 no. 21"),
    (142557, "11053", "p. 083 22", "83 no. 22"),
    (142558, "11056", "p. 085 23", "85 no. 23"),
    (142559, "11065", "p. 086 24", "86 no. 24"),
    (142560, "11068", "p. 089 25", "89 no. 25"),
    (142561, "11062", "p. 090 26", "90 no. 26"),
)
JCS = (
    (332230, "Ni 02031", "p. 4 no. 25"),
    (332248, "Ni 02198", "p. 6 no. 43"),
    (332253, "Ni 05506", "p. 7 no. 49"),
    (332257, "PD 0914", "p. 9 no. 53"),
    (332260, "PD 0945", "p. 9 no. 56"),
    (332278, "PD 1110", "p. 11 no. 74"),
    (332279, "PD 1111", "p. 11 no. 75"),
    (332281, "PD 1196", "p. 11 no. 77"),
)
SCHEIL = (
    (142520, "Ist —", ZA_12, "260 2", "260 no. 2"),
    (142521, "unknown", ZA_12, "260 3", "260 no. 3"),
    (142522, "Ist —", ZA_12, "261 4", "261 no. 4"),
    (142525, "unknown", ZA_12, "265 1", "265"),
    (142526, "unknown", NAMRAK, "267 no. 65", "267 no. 65"),
    (142527, "unknown", NAMRAK, "267 no. 66", "267 no. 66"),
)
NIPPUR = {142553, 142555, 142556, 142561, 332248}
ORACC_ONLY = {142554}


def references():
    for pid, m, ref, loc in ZA_LEGAL:
        yield pid, "Ist L " + m, ZA_53, ref, "ZA 53, p. " + loc
    for pid, m, ref in JCS:
        yield pid, "Ist " + m, JCS_54, ref, "JCS 54, " + ref
    for pid, m, pub, ref, loc in SCHEIL:
        yield pid, m, pub, ref, "ZA 12, p. " + loc


def collect(records, wanted):
    result = {}
    for row in records:
        pid = row["id"] if "id" in row else int(row["source_id"][1:])
        if pid in wanted:
            if pid in result:
                raise ValueError(f"Duplicate row for {pid}")
            result[pid] = row
    if set(result) != wanted:
        raise ValueError(f"Missing source rows: {sorted(wanted - result.keys())}")
    return result


def compare_oracc(pid, row, museum, label):
    designation = row["details"]["designation"]
    obj = row["object"]
    place = "Nippur" if pid in NIPPUR else "Girsu"
    if obj["provenience"] != place:
        raise ValueError(f"Check ORACC provenance at {pid}")
    if pid == 142554:
        if designation != "Ist L 11059 = ZA 053, 079 19":
            raise ValueError("Check designation for ZA 53 no. 19")
    elif not designation.startswith(label + " = ") and designation != label:
        raise ValueError(f"Check ORACC edition at {pid}")
    inventory = obj.get("museum_no")
    if museum.startswith("Ist L "):
        expected = museum.replace("Ist L ", "L. ") if pid != 142554 else museum
    elif museum.startswith("Ist Ni "):
        expected = f"Ni. {int(museum.split()[-1])}"
    elif museum.startswith("Ist PD "):
        expected = f"P. {int(museum.split()[-1])}"
    elif museum == "Ist —":
        expected = "Const. ---"
    else:
        expected = None
    if inventory != expected or row["status"] not in ("asserted", "confirmed"):
        raise ValueError(f"Check ORACC inventory at {pid}")
    return compact(dict(source="oracc", designation=designation, url=row["url"],
                        museum_no=inventory, provenience=place))


def compare_bdtns(pid, row, museum, label):
    obj = row["object"]
    inventory = obj.get("museum_no")
    if museum.startswith("Ist PD "):
        expected = f"PD {int(museum.split()[-1])}"
    elif museum == "Ist —":
        expected = "Const. –––"
    elif museum == "unknown":
        expected = None
    else:
        expected = museum.removeprefix("Ist ")
    if expected != inventory:
        raise ValueError(f"Check BDTNS inventory at {pid}")
    place = "Nippur" if pid in NIPPUR else "Ĝirsu"
    if pid in (332260, 332281):
        place = "Ĝirsu (?)"
    if row["status"] != "confirmed" or obj["provenience"] != place:
        raise ValueError(f"Check BDTNS link and provenance at {pid}")
    edition = next(x for x in row["publications"] if x["designation"] == label)
    collection = obj["collection"]
    if ("(?)" in collection) != (museum == "unknown"):
        raise ValueError(f"Check BDTNS collection qualification at {pid}")
    return compact(dict(
        source="bdtns", url=row["url"], museum_no=inventory,
        provenience=place, collection=collection, designation=label,
        genre=row["details"].get("genre"), formats=edition.get("formats"),
    ))


def issues(pid, museum):
    if pid in NIPPUR:
        yield dict(kind="provenience_difference",
                   detail="CDLI gives Girsu. ORACC and BDTNS give Nippur. The series label alone cannot settle the origin.")
    if pid == 142552:
        yield dict(kind="reference_suffix", detail="CDLI prints 17. BDTNS and ORACC distinguish 17a from 17b.")
    elif pid == 142554:
        yield dict(kind="absent_bdtns_key", detail="CDLI and ORACC agree on the label but give no BDTNS number.")
    if museum == "unknown":
        yield dict(kind="uncertain_collection", detail="BDTNS qualifies the Istanbul attribution. No inventory number is known.")
    if pid == 142525:
        yield dict(kind="article_difference",
                   detail="CDLI cites p. 265 under the article on pp. 258–264. BDTNS assigns p. 265 to the following article.")


def build(records, folder):
    refs = list(references())
    wanted = {r[0] for r in refs}
    cdli = collect(records, wanted)
    oracc = collect(read(folder / "oracc.jsonl.gz"), wanted)
    bdtns = collect(read(folder / "bdtns.jsonl.gz"), wanted - ORACC_ONLY)
    for pid, museum, pub, ref, label in sorted(refs):
        record = cdli[pid]
        if (record["museum_no"] != museum or ref not in publications(record).get(pub, ())
                or record["provenience"]["id"] != 88):
            raise ValueError(f"Check CDLI evidence for {pid}")
        if museum != "unknown" and 326 not in {x["collection_id"] for x in record["collections"]}:
            raise ValueError(f"Check CDLI collection for {pid}")
        authority = compare_oracc(pid, oracc[pid], museum, label)
        supporting = [authority]
        source = bdtns.get(pid)
        if source:
            supporting.append(compare_bdtns(pid, source, museum, label))
        keys = {x["external_resource_key"] for x in record["external_resources"] if x["external_resource_id"] == 1}
        for witness in [oracc[pid], source]:
            if witness and keys != {x["value"] for x in witness["identifiers"] if x["scheme"] == "bdtns"}:
                raise ValueError(f"Check BDTNS reference for {pid}")
        entries = []
        if pub in WORKS:
            work = WORKS[pub]
            entries.append(dict(
                **work, key="doi:" + work["doi"], type="edition", reference=label.split(", ", 1)[1],
                url="https://doi.org/" + work["doi"], cdli_publication_id=pub, cdli_reference=ref,
                scope="catalogue_reference", status="asserted",
            ))
        else:
            edition = next(x for x in source["publications"] if x["designation"] == label)
            entries.append(dict(
                key=edition["key"], designation=label, type=edition["type"],
                authors=edition["authors"], year=edition["year"], reference=edition["reference"],
                url=edition["url"], scope="catalogue_reference", status="asserted",
            ))
        status = "candidate" if museum == "unknown" else "asserted"
        details = compact(dict(
            scope="edition_concordance", cdli_museum_no=museum, cdli_publication_id=pub,
            cdli_reference=ref, cdli_provenience=record["provenience"]["provenience"],
            supporting=supporting, nippur_conflict=pid in NIPPUR or None, bdtns_id=next(iter(keys), None),
        ))
        yield compact(dict(
            source="istanbul_journals", source_id=p_number(pid), status=status,
            basis="Concordance of the edition, inventory and catalogue labels.",
            url=entries[0]["url"], publications=entries, details=details,
            issues=list(issues(pid, museum)),
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_journals.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
