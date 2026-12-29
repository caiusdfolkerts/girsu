"""Small, explicit checks of competing inventory labels in French collections."""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from . import louvre

CHECKED = {
    # CDLI museum number, designation, collection, BDTNS key, BDTNS inventory
    "P115920": ("BV 15", "MVN 10, 150", 247, "023248", "BV 15 (= AF 308)"),
    "P115921": ("BV 16", "MVN 10, 151", 247, "023249", "BV 16 (= AF 303)"),
    "P116011": ("CB 17", "MVN 10, 244", 789, "023339", "CB 16"),
    "P116013": ("CB 09", "MVN 10, 246", 789, "023341", "CB 17"),
    "P127714": ("ICP —", "RA 019, 043 113", 71, "006107", "L –––"),
    "P128030": ("CFC 106", "RA 075, 087 10", 1062, "023351", "CFC 106 (= AF 330)"),
    "P133559": ("Ist L — ?", "TÉL 051", 326, "015414", None),
    "P212403": ("ICP 0449", "ICP 0449", 71, "059937", "ICP 449 (=AF 192)"),
    "P254402": ("AO —", "AO — unpublished unassigned ?", 647, "195276", "AO –––"),
}
AF = {
    # Explicit labels in the BDTNS index. ePSD2 has an edition locator but lacks the AF number.
    "P115920": ("BV 15", "MVN 10 150", 23176, "150", "AF 308"),
    "P115921": ("BV 16", "MVN 10 151", 23176, "151", "AF 303"),
    "P128030": ("CFc ---", "RA 75, p. 87 no. 10", 35224, "p. 87 10", "AF 330"),
}
BEGHIN = {
    "P116011": ("244", "p. 238 20", "OrAnt 18, p. 238 no. 20"),
    "P116013": ("246", "p. 239 22", "OrAnt 18, p. 239 no. 22"),
}
PLATE = {
    # Plate number, BDTNS record, museum label and additional P id named in the photo credit.
    "P109176": ("5", "000006", "AO 00433", "P491804"),
    "P109177": ("6", "000007", "AO 00440", "P491805"),
}
HUBER = ("https://openscience.ub.uni-mainz.de/server/api/core/bitstreams/"
         "a463ff06-c5be-4697-a786-8a9859927453/content")


def verify(pid, record, epsd, index):
    museum_no, title, cid, key, label = CHECKED[pid]
    if (p_number(record["id"]) != pid or record["museum_no"] != museum_no
            or record["designation"] != title or {c["collection_id"] for c in record["collections"]} != {cid}
            or not any(r["external_resource_id"] == 1 and r["external_resource_key"] == key
                       for r in record["external_resources"])):
        raise ValueError(f"{pid} CDLI references changed")
    if epsd["source_id"] != pid:
        raise ValueError("Wrong ORACC source")
    if label is not None:
        if (index["source_id"] != pid or index["object"]["museum_no"] != label
                or index["details"].get("p_labels") != [pid]
                or index["status"] not in ("asserted", "confirmed")
                or not all(any(i["scheme"] == "bdtns" and i["value"] == key
                               for i in r["identifiers"]) for r in (index, epsd))):
            raise ValueError(f"{pid} BDTNS reference changed")
        expected = AF[pid][0] if pid in AF else label.replace("–", "-")
        if epsd["object"]["museum_no"] != expected:
            raise ValueError(f"{pid} ORACC inventory changed")


def entry(pid, record, epsd, index):
    verify(pid, record, epsd, index)
    cdli_no, title, _, key, label = CHECKED[pid]
    details = compact(dict(
        checked="2026-12-26", cdli_museum_no=cdli_no, cdli_designation=title, cdli_bdtns_key=key,
        oracc_url=epsd["url"], oracc_designation=epsd["details"]["designation"],
        bdtns_index_url=index["url"] if index else None, bdtns_museum_no=label,
        attribution="CDLI, BDTNS and ORACC. Derived comparison of catalogue labels.",
    ))
    row = dict(source="paris_review", source_id=pid, url=epsd["url"], status="asserted", details=details)
    titles = epsd["details"]["designation"].split(" = ")
    citations = {(p["publication_id"], p.get("exact_reference")) for p in record["publications"]}
    if pid in BEGHIN:
        number, reference, parallel = BEGHIN[pid]
        if (not {(23176, number), (1652139, reference)}.issubset(citations)
                or parallel not in titles or f"MVN 10 {number}" not in titles):
            raise ValueError(f"{pid} Béghin edition agreement changed")
        row["basis"] = "BDTNS and ePSD2 agree on the label. CDLI and ePSD2 agree on both edition numbers."
        row["object"] = dict(museum_no=label)
        row["issues"] = [dict(
            kind="cdli_inventory_conflict", value=cdli_no, preferred=label,
            detail=(f"CDLI gives {cdli_no}. BDTNS {key} and ePSD2 give {label} for MVN 10 {number}. "
                    "The original Béghin inventory remains unchecked."),
        )]
        row["details"]["other_record_using_cb_17"] = "P116013" if pid == "P116011" else "P116011"
    elif pid in AF:
        oracc_label, title, work, ref, alternate = AF[pid]
        if (title not in titles or (work, ref) not in citations or label != f"{cdli_no} (= {alternate})"):
            raise ValueError(f"{pid} AF concordance changed")
        row["url"] = index["url"]
        row["basis"] = "BDTNS explicitly pairs the CDLI museum number with an AF number on this P label."
        row["object"] = dict(museum_no=alternate)
        row["details"].update(scope="alternate", oracc_museum_no=oracc_label,
                              limit="Only BDTNS gives the AF number here. CDLI and ePSD2 agree on the edition.")
    elif pid == "P212403":
        row["basis"] = "Both the BDTNS P label and ORACC explicitly pair ICP 449 with AF 192."
        row["details"]["scope"] = "alternate"
        row["details"]["limit"] = "The catalogue equivalence alone supplies no transfer history."
        row["object"] = dict(museum_no="AF 192")
    elif pid == "P254402":
        if (record.get("accession_no") != "AOTb 305 ?" or epsd["object"].get("accession_no") != "AOTb 305 ?"
                or record["period"]["name"] != "Ur III" or epsd["details"].get("period") != "Ur III"
                or [x["language"]["language"] for x in record["languages"]] != ["Sumerian"]
                or epsd["details"].get("subgenre") != "metro-mathematical"):
            raise ValueError("Check AOTb 305 and the proposed date and classification")
        row.update(
            status="unresolved",
            basis="The tentative CDLI accession resembles an Akkadian catalogue label. No identity established.",
        )
        comparison_url = louvre.BASE + "cl010155565"
        row["details"].update(
            cdli_accession_no=record["accession_no"], cdli_period="Ur III", cdli_language="Sumerian",
            oracc_subgenre="metro-mathematical",
            comparison=dict(
                source=louvre.SOURCE, url=comparison_url, metadata_url=comparison_url + ".json",
                updated="2025-08-25", sha256="58ed2b61e4112b5f33bae2ed02afb751650b8d730fc3781bf372a2b2b44792c4",
                terms=louvre.TERMS, license="Etalab Open Licence (entry text only)",
                label="AOTb 305", museum_no="AO 31469", period="Akkad", language="Akkadian",
                citation="Eva-Maria Huber, Girsu-Texte der Akkade-Zeit im Louvre, Mainz 2022, no. 155",
                catalogue_url=HUBER + "#page=50", edition_url=HUBER + "#page=310",
                reference="p. 43 and pp. 303–304",
                pdf_sha256="58a1a689b700f5d13d8c6085cf1849be3e7d5a0a3f3d703804f197cb7b0671c7",
                subject="Issue of fodder for draft equids",
            ),
        )
        row["issues"] = [dict(
            kind="unverified_accession_number", value=record["accession_no"],
            detail=("The unqualified Louvre AOTb 305 and Huber no. 155 concern an Akkadian-period "
                    "administrative tablet. CDLI and ORACC supply only a tentative accession for P254402. "
                    "Their period and language disagree with the museum."),
        )]
    else:
        if "TÉL 051" not in titles:
            raise ValueError(f"{pid} ORACC TÉL 051 citation changed")
        if pid == "P127714":
            if (34975, "043 113") not in citations or "RA 19, p. 43 no. 113" not in titles:
                raise ValueError("Check Jean RA 19 no. 113")
            other = "P133559"
        else:
            if (40641, "51") not in citations:
                raise ValueError("Check CDLI TÉL 051")
            other = "P127714"
        row["basis"] = "The ORACC entries share TÉL 051. The CDLI records remain separate."
        row["issues"] = [dict(
            kind="overlapping_publication_locator",
            detail=("BDTNS 006107 and ePSD2 attach TÉL 051 and RA 19 no. 113 to P127714. "
                    "CDLI has TÉL 051 under P133559. The BDTNS record names Istanbul and "
                    "CDLI places P127714 at the Institut Catholique de Paris."),
        )]
        row["relations"] = [dict(kind="shared_publication_locator", target=other, status="candidate",
                                 evidence="TÉL 051", identity_merge=False)]
    return row


def plate_number(record, epsd, biblio):
    pid = p_number(record["id"])
    figure, key, label, outside = PLATE[pid]
    citation = f"pl. 41 no. {figure}"
    if (record.get("collections") or record["museum_no"] != "unknown"
            or record["designation"] != f"DecChaldée pl. 41, no. {figure}"
            or not any(p["publication_id"] == 63601 and p["exact_reference"] == f"pl. 41, no. {figure}"
                       for p in record["publications"])
            or not any(e["external_resource_id"] == 1 and e["external_resource_key"] == key
                       for e in record["external_resources"])
            or epsd["source_id"] != pid
            or epsd["details"]["designation"] != "DC II/2, " + citation + " (photo)"
            or biblio["source_id"] != pid or biblio["object"]["museum_no"] != label
            or biblio["details"]["linked_p_ids"] != [pid, outside]
            or not all(any(i["scheme"] == "bdtns" and i["value"] == key for i in r["identifiers"])
                       for r in (epsd, biblio))
            or not any(p.get("key") == "bdtns:B000002" and p.get("reference") == citation
                       for p in biblio["publications"])
            or not any(outside in r.get("credit", "") for r in biblio["resources"])):
        raise ValueError(f"{pid} Découvertes en Chaldée assignment changed")
    return dict(
        source_id=pid, source="paris_review", url=biblio["url"], status="asserted",
        basis="The BDTNS publication figure agrees with CDLI and ePSD2. Its photo credit names a second P number.",
        details=dict(
            checked="2026-12-26", cdli_designation=record["designation"], oracc_url=epsd["url"],
            bdtns_id=key, bdtns_museum_no=label, bdtns_reference="DC II/2, " + citation,
            attribution="CDLI, BDTNS and ORACC. Derived comparison of publication and photo labels.",
            limit="The second P record is outside the corpus. No measurements or images are transferred.",
        ),
        relations=[dict(
            kind="shared_bdtns_record", target=outside, scheme="cdli", status="candidate",
            url="https://cdli.earth/artifacts/" + outside[1:],
            evidence=f"BDTNS {key} associates {label} with both P labels and credits a photograph to {outside}.",
            identity_merge=False,
        )],
    )


def build(cdli, oracc, bdtns, index):
    epsd = {r["source_id"]: r for r in read(oracc)
            if (r["source_id"] in CHECKED or r["source_id"] in PLATE) and r["source"] == "oracc"}
    labels = {}
    for r in read(index):
        pid = r["source_id"]
        if pid in CHECKED and CHECKED[pid][-1]:
            if pid in labels:
                raise ValueError(f"Additional BDTNS label for {pid}")
            labels[pid] = r
    direct = {}
    for r in read(bdtns):
        pid = r["source_id"]
        if pid in PLATE or pid == "P127714":
            if pid in direct:
                raise ValueError(f"Additional BDTNS record for {pid}")
            direct[pid] = r
    biblio = direct["P127714"]
    if (biblio["status"] != "confirmed" or biblio["details"]["linked_p_ids"] != ["P127714"]
            or biblio["url"] != labels["P127714"]["url"]
            or biblio["object"]["collection"] != "Istanbul Archaeological Museum, Istanbul, Turkey"
            or biblio["object"]["museum_no"] != "L –––"
            or not {"RA 19, p. 43 no. 113", "TÉL 051"}.issubset(
                {p.get("designation") for p in biblio.get("publications", [])})):
        raise ValueError("Check the two BDTNS 006107 references")
    rows = {}
    for record in read(cdli):
        pid = p_number(record["id"])
        if pid in PLATE:
            if pid in rows:
                raise ValueError(f"Duplicate CDLI source {pid}")
            rows[pid] = plate_number(record, epsd[pid], direct[pid])
        elif pid in CHECKED:
            if pid in rows:
                raise ValueError(f"Duplicate CDLI source {pid}")
            row = entry(pid, record, epsd[pid], labels.get(pid))
            if pid in ("P127714", "P133559"):
                row["details"]["bdtns_parallel_url"] = biblio["url"]
                row["details"]["bdtns_parallel_collection"] = biblio["object"]["collection"]
                row["details"]["bdtns_parallel_inventory"] = biblio["object"]["museum_no"]
                if pid == "P127714":
                    row["issues"].append(dict(
                        kind="collection_conflict", value="L –––", url=biblio["url"],
                        detail="CDLI gives ICP — without a number. BDTNS gives Istanbul L –––, "
                               "and ePSD2 gives L ---. The historical ICP campaign supplies no tablet identification.",
                    ))
            rows[pid] = row
    for pid in sorted(CHECKED.keys() | PLATE.keys()):
        yield rows[pid]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--bdtns", type=Path, default=ROOT / "evidence/bdtns.jsonl.gz")
    parser.add_argument("--index", type=Path, default=ROOT / "evidence/bdtns_index.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_review.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc, args.bdtns, args.index)), "inventory checks")
