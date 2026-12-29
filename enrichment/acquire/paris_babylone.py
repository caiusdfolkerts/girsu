"""Published Louvre concordances and explicit P citations from the 2025 André-Salvini volume."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write

BOOK = "De Babylone aux routes d’Arabie, portrait d’une orientaliste. Hommage à Béatrice André-Salvini"
DOI = "10.32028/9781805830245"
PDF = "https://www.archaeopress.com/Archaeopress/download/9781805830245"
SHA = "ba30909c6b485cb56d010791f0558ea7e3e00c35ea839826543f18a4e22a3079"
RANGE_LABEL = "AO ––– [AO 32469-AO 32492] (= AF –––)"
SALE = {
    # BDTNS ID, inventory in its Girsu index, ePSD2 auction lot, MVN 10 locator, AO number.
    "P115963": ("023291", "AO 32471 (= AF –––)", "03", "196", "AO 32471"),
    "P115965": ("023293", "AO 32486 (= AF –––)", "19a", "198", "AO 32486"),
    "P472718": ("193917", RANGE_LABEL, "18", None, None),
    "P472721": ("193919", RANGE_LABEL, "20", None, None),
}
# Reviewed against the remarks on the two BDTNS record pages. Digests are of
# the HTTP responses, before the acquisition cache strips excluded content.
REMARKS = {
    "023291": "242521e7a00cb4eef505028ab846d3d698c999342bdbc7e9e0463fb0df7f39f4",
    "023293": "a06038c562be54585ec1417a74bd98f444dbbc2e4310e022ffc0983e875ce4f9",
}
# The authors cite search results. The coordinates here give string occurrences
# checked against the exact CDLI ATF. No personal identity is inferred.
COMPARISONS = {
    "P108531": (
        "BM 018387", "CT 07, pl. 30, BM 018387",
        "4f6ede378e0d4b438f96e21058771b85d68614722cbc0eafd98b7c28ec6a65fc",
        {"Ab-ba-sa6-ga": ["obv. 5"], "Lu2-dUtu": ["obv. 10"], "Ma-an-šum2": ["rev. 5"]},
    ),
    "P135734": (
        "VAT 02416", "TUT 161",
        "05463b9a44c9ae83bd601395d2d88d9c3b9a61d480a35483187cf58a245bc0aa",
        {"Ab-ba-sa6-ga": ["obv. iii 4′", "obv. iv 11′", "obv. v 35′"],
         "Lu2-dUtu": ["obv. iii 13′", "obv. v 15′"], "Ma-an-šum2": ["obv. iii 9′", "obv. v 17′"]},
    ),
    "P453060": (
        "NMS A.1907.690.65 + NMS A.1907.690.75", "FS Cathcart 165-166",
        "7a8a64ca757ebeb73274c9f6a774b6728fb18a1ed8883052b013529ba7ef64b2",
        {"Lu2-dUtu": ["obv. vii 7′"]},
    ),
}


def article(pid, title, author, reference, page, basis, status="confirmed"):
    url = f"{PDF}#page={page}"
    return dict(
        source_id=pid, source="paris_babylone", url=url, status=status, basis=basis,
        publications=[dict(type="discussion", designation=BOOK, title=title, authors=author,
                           reference=reference, year="2025", url=url)],
        details=dict(
            checked="2026-12-26", publisher="Archaeopress", volume_doi=DOI,
            publisher_url="https://doi.org/" + DOI, pdf_sha256=SHA,
            rights="CC BY-NC-ND 4.0 for the volume. Bibliographic links and factual observations only.",
            rights_url="https://creativecommons.org/licenses/by-nc-nd/4.0/",
        ),
    )


def sale(item, epsd, index):
    pid = p_number(item["id"])
    key, label, lot, mvn, museum = SALE[pid]
    fragment = f"www.artcurial.com 20140512 S. 2365 Lot {lot}"
    if (item["museum_no"] != f"Anonymous {pid[1:]}"
            or {c["collection_id"] for c in item["collections"]} != {1246}
            or not any(e["external_resource_id"] == 1 and e["external_resource_key"] == key
                       for e in item["external_resources"])
            or epsd["source_id"] != pid or index["source_id"] != pid
            or not all(any(i["scheme"] == "bdtns" and i["value"] == key for i in r["identifiers"])
                       for r in (index, epsd))
            or index["details"]["p_labels"] != [pid] or index["object"]["museum_no"] != label
            or index["status"] not in {"asserted", "confirmed"}
            or fragment + " (Auction, photo)" not in " ".join(epsd["details"]["designation"].split())):
        raise ValueError(f"{pid} sale citations changed")
    if mvn:
        if (item["designation"] != f"MVN 10, {mvn}" or not any(
                p["publication_id"] == 23176 and p["exact_reference"] == mvn for p in item["publications"])
                or f"MVN 10 {mvn}" not in epsd["details"]["designation"].split(" = ")):
            raise ValueError(f"{pid} MVN citation changed")
        basis = "Maniaczyk’s MVN 10 concordance agrees with CDLI, ePSD2 and the BDTNS P label."
    else:
        basis = "The BDTNS P label supplies an AO range. ePSD2 reports an Artcurial lot."
    row = article(
        pid, "Un document inédit du bureau d’Enlila dans les collections du Louvre (AO 32469)",
        "Jaroslaw Maniaczyk", "pp. 169–172, esp. p. 169 and n. 1", 207, basis,
        "confirmed" if mvn else "candidate" if lot == "18" else "asserted",
    )
    row["details"].update(compact(dict(
        cdli_museum_no=item["museum_no"], cdli_mvn10_reference=mvn,
        bdtns_id=key, bdtns_url=index["url"], bdtns_museum_no=label,
        oracc_url=epsd["url"], oracc_auction_citation=fragment, oracc_lot=lot,
        acquisition_group=dict(
            prior_collection="François-Maurice Allotte de la Fuÿe", year=2014,
            museum="Musée du Louvre", count=24, inventory_range="AO 32469–AO 32492",
            artcurial_sale="2365", lot_numbers_cited=["1–17", "19–21", "23–25"],
        ),
        scope="group" if not mvn else "component" if mvn == "198" else None,
        limit=("The paper’s photograph, copy, measurements and date concern AO 32469. "
               "Only the published lot list is used here."),
    )))
    if mvn == "196":
        row["object"] = dict(museum_no=museum, collection="Musée du Louvre")
        row["details"]["bdtns_remarks"] = dict(
            source_sha256=REMARKS[key], attribution="Manuel Molina and Artcurial as cited by BDTNS",
            sale_reference="Artcurial 2365, lot 3", sale_dimensions="11.8 × 7.7 cm",
            auction_place_label="Drehem", scope="Lot description reported by BDTNS.",
        )
        row["issues"] = [dict(
            kind="findspot_review",
            detail="BDTNS quotes the auction catalogue’s Drehem attribution. CDLI gives Girsu.",
        )]
    elif mvn == "198":
        row["object"] = dict(museum_no=museum, museum_no_status="candidate")
        row["details"]["bdtns_remarks"] = dict(
            source_sha256=REMARKS[key], attribution="Manuel Molina, BDTNS 023293, Remarks",
            other_text=dict(designation="MVN 10, 199", bdtns_id="023294"),
        )
        row["issues"] = [dict(
            kind="disputed_tablet_envelope_pair",
            detail=("Manuel Molina, BDTNS 023293, disputes the association of the tablet MVN 10, 198 "
                    "with the envelope MVN 10, 199. They were published as separate texts."),
        )]
        row["details"]["component_note"] = (
            "The paper pairs AO 32486 a and b with MVN 10, 198–199 as a group. "
            "P115965 cites 198 alone. The lot suffix in ePSD2 cannot identify the museum suffix."
        )
    elif lot == "18":
        row["issues"] = [dict(
            kind="source_inventory_conflict", value=label,
            detail=("ePSD2 identifies lot 18. The list in Maniaczyk p. 169 n. 1 omits 18. "
                    "The 23 listed lots and 24 acquired pieces need not correspond one to one. "
                    "Membership in the BDTNS inventory range remains unverified."),
        )]
    else:
        row["details"]["group_note"] = (
            "Lot 20 occurs in note 1. No individual AO number follows from the lot order."
        )
    return row


def comparison(item):
    pid = p_number(item["id"])
    museum_no, title, digest, positions = COMPARISONS[pid]
    text = item["inscription"]
    actual = text["profile"]["sha256"] if text.get("profile") else hashlib.sha256(text["atf"].encode()).hexdigest()
    if item["museum_no"] != museum_no or item["designation"] != title or actual != digest:
        raise ValueError(f"Check cited record and name occurrences for {pid}")
    row = article(
        pid, ("Sur les traces de Gudea : recherches de provenance d’antiquités néo-sumériennes dans la "
              "base de données des objets d’art du Jeu de Paume"),
        "Nicolas Benoit and Anne Dunn-Vaturi", "pp. 26–34, p. 32 n. 55", 70,
        "The authors cite the CDLI P number explicitly as a comparison.",
    )
    row["publications"][0]["type"] = "comparison"
    row["details"].update(
        cdli_museum_no=museum_no, cdli_designation=title, cdli_atf_sha256=digest,
        names_as_queried=["Lu2-ka-ni", "Lu2-dUtu"] if pid == "P453060" else
                         ["Lu2-dUtu", "Ma-an-šum2", "Ab-ba-sa6-ga"],
        string_occurrences=positions,
        limit=("The authors report a name search. These are string matches in the CDLI snapshot, "
               "without an identification of the persons or a claim about ownership of the objects."),
    )
    if pid == "P453060":
        row["issues"] = [dict(
            kind="name_search_difference",
            detail=("Note 55 reports a hit on both Lu2-ka-ni and Lu2-dUtu. The exact string lu2-ka-ni "
                    "was not found in this CDLI ATF version. The cited search result needs review."),
        )]
    return row


def build(cdli, oracc, bdtns_index):
    epsd = {r["source_id"]: r for r in read(oracc)
            if r["source_id"] in SALE and r["source"] == "oracc"}
    index = {}
    for r in read(bdtns_index):
        pid = r["source_id"]
        if pid in SALE:
            if pid in index:
                raise ValueError(f"Additional BDTNS assignment for {pid}")
            index[pid] = r
    result = {}
    for item in read(cdli):
        pid = p_number(item["id"])
        if pid in result:
            raise ValueError(f"Duplicate CDLI entry {pid}")
        if pid in SALE:
            result[pid] = sale(item, epsd[pid], index[pid])
        elif pid in COMPARISONS:
            result[pid] = comparison(item)
    if set(result) != SALE.keys() | COMPARISONS.keys():
        raise ValueError("Check coverage of the André-Salvini volume")
    return [result[pid] for pid in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--oracc", type=Path, default=ROOT / "evidence/oracc.jsonl.gz")
    parser.add_argument("--index", type=Path, default=ROOT / "evidence/bdtns_index.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/paris_babylone.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(args.cdli, args.oracc, args.index)), "2025 publication concordances")
