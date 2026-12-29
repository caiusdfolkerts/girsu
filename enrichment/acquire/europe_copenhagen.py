"""Copenhagen's museum bibliography, RA 98 no. 13 and its comparisons."""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, compact, p_number, read, write

OBSERVED = "2026-12-26"
CATALOGUE = "https://www.mtp.dk/details.asp?eln=203944"
DISTRIBUTOR = "https://press.uchicago.edu/ucp/books/book/distributed/C/bo249114844.html"
ARTICLE = "https://doi.org/10.3917/assy.098.0001"
PDF = "https://www.cairn.info/load_pdf.php?ID_ARTICLE=ASSY_098_0001&download=1"
AUTHORS = "Christian Halvgaard and Christina Johansen"
RIGHTS = "Presses Universitaires de France, distributed by Cairn.info. Link only."
PUB = dict(key="cdli:117709", title="Ur III Texts in the Danish National Museum",
           authors=AUTHORS, designation="RA 98", year="2004", doi="10.3917/assy.098.0001", url=ARTICLE)

# Numbered references from the local CDLI input. These are independent of
# the numbering in the 2026 catalogue, which was not available for comparison.
NMC = {
    108776: ("NMC 05407", 16206, "45"),
    108778: ("NMC 05408", 16206, "47"),
    108779: ("NMC 05409", 16206, "48"),
    108785: ("NMC 05406", 16206, "53"),
    108786: ("NMC 05705", 16206, "54"),
    332568: ("NMC 15355", 117709, "009, 13"),
}


class Parallel(NamedTuple):
    work: int
    number: str
    citation: str
    role: str = "primary"


# The p. 10 commentary makes one seal comparison. All the others concern
# the expression on the envelope at obverse line 2.
PARALLELS = {
    133371: Parallel(39298, "4209", "TCTI II 4209"),
    111093: Parallel(18242, "5044", "ITT III 5044 obv. 2"),
    132395: Parallel(39298, "2801", "TCTI II 2801 obv. 11"),
    110984: Parallel(39298, "3959", "TCTI II 3959 obv. 2", "history"),
    110997: Parallel(39298, "4113", "TCTI II 4113 rev. 2", "history"),
    133468: Parallel(39298, "4307", "TCTI II 4307 obv. 2"),
    113356: Parallel(20625, "57", "MVN II 57 obv. 5"),
    135849: Parallel(42566, "255", "TuT 255 obv. 2"),
}


def check_publication(row, work, number, role="primary"):
    refs = [p for p in row["publications"] if p["publication_id"] == work]
    if (len(refs) != 1 or refs[0]["publication"]["id"] != work or refs[0]["entity_id"] != row["id"]
            or refs[0]["publication_type"] != role or refs[0].get("exact_reference") != number):
        raise ValueError(f"Check Danish citation for {p_number(row['id'])}")
    if row["id"] in (133371, 332568) and "S005009" not in {s["seal_no"] for s in row.get("seals", [])}:
        raise ValueError("Check seal correspondence in RA 98, p. 10")


def catalogue_row(pid):
    inventory, work, number = NMC[pid]
    pub = dict(
        key="isbn:9788763547376", title="Cuneiform Texts in the National Museum of Denmark",
        designation="Carsten Niebuhr Institute Publications 51", isbn="978-87-635-4737-6",
        authors="Troels Pank Arbøll, Nicole Brisch, Christian Halvgaard, Anne Haslund Hansen, "
                "Ulla Koch, Seraina Nett and Rasmus Johan Aarslev",
        type="collection_catalogue", scope="collection", year="2026", url=CATALOGUE,
    )
    details = dict(retrieved=OBSERVED, scope="collection", applies_to=inventory,
                   earlier_primary_edition=dict(key=f"cdli:{work}", reference=number),
                   distributor=DISTRIBUTOR, distributor_copyright_year="2025",
                   limit="The publisher describes a complete catalogue. No individual 2026 page, "
                         "drawing or entry number has been verified.")
    if work == 16206:
        details.update(historical_holding="Jacobsen's 1939 edition of the holdings then at Copenhagen",
                       historical_source=ARTICLE, historical_locator="p. 1 and n. 2")
    return dict(
        source="europe_copenhagen_catalogue", source_id=p_number(pid), status="asserted",
        basis="Collection-level bibliography for the National Museum of Denmark",
        url=CATALOGUE, details=details, publications=[pub],
    )


def edition_row():
    locator = "p. 10, text 13 (15355)"
    resource = dict(url=ARTICLE, credit=AUTHORS, locator=locator, rights=RIGHTS)
    return dict(
        source="europe_copenhagen", source_id="P332568", status="confirmed", url=ARTICLE,
        basis="Exact museum number and numbered text, checked against the article concordance",
        object=dict(
            museum_no="NMC 15355", dimensions="35 × 31 × 23 mm", artifact_type="tablet in unopened envelope",
            preservation="Partly legible", provenience="Lagash (?)",
            acquisition="Gift of Alfred Haldar to the National Museum of Denmark in 1981",
        ),
        details=dict(
            retrieved=OBSERVED, source_copy=PDF, locator=locator,
            field_basis={"acquisition": "listed_edition_and_inventory_range"},
            inventory_range="15351–15375", acquisition_locator="p. 2, Ur III texts 2, 3, 6, 8–10, 12–14",
            acquisition_extent_note="The authors report 24 tablets. No assumption of continuous "
                                    "membership in the 25-number span is required for text 13.",
            dimensions_order=["height", "width", "thickness"], dimensions_key="pp. 2–3",
            date_as_printed="Šulgi 48", document_description="Possible receipt of barley",
            seal_impression="envelope reverse", reported_seal_owner="Ur-Lamma, scribe, son of Ur-kunun",
            matching_cdli_seal="S005009", place_basis="Comparison of the seal and barley terminology",
        ),
        resources=[dict(resource, kind="hand_copy"),
                   dict(resource, kind="transliteration", scope="tablet, envelope and seal"),
                   dict(resource, kind="translation", language="en", scope="tablet, envelope and seal")],
        publications=[dict(PUB, type="edition", reference=f"p. 2 and {locator}")],
        relations=[dict(kind="same_seal", target="P133371",
                        evidence="Halvgaard and Johansen, p. 10, text 13 and TCTI II 4209. "
                                 "Both CDLI records list S005009.")],
        issues=[
            dict(kind="bibliography_review", detail="CDLI gives p. 9. The publication places text 13 on p. 10."),
            dict(kind="object_type_review", detail="The edition includes an unopened envelope. "
                 "CDLI describes a tablet."),
        ],
    )


def citation_row(pid):
    ref = PARALLELS[pid]
    seal = pid == 133371
    locator = "p. 10, text 13, seal comparison" if seal else "p. 10, text 13, note on envelope obverse 2"
    return dict(
        source="europe_copenhagen_citations", source_id=p_number(pid), status="confirmed", url=ARTICLE,
        basis="Exact cited edition number and CDLI publication reference",
        details=compact(dict(
            retrieved=OBSERVED, source_copy=PDF, cited_publication_id=ref.work, cited_number=ref.number,
            cdli_publication_role=ref.role, comparison="seal" if seal else "barley terminology",
            matching_cdli_seal="S005009" if seal else None,
        )),
        publications=[dict(PUB, type="discussion", reference=locator, cited_as=ref.citation)],
    )


def build(records):
    catalogue, edition, citations = [], [], []
    for row in records:
        pid = row["id"]
        if pid in NMC:
            inventory, work, number = NMC[pid]
            if (row["museum_no"] != inventory
                    or {x["collection_id"] for x in row["collections"]} != {83}):
                raise ValueError(f"Check Copenhagen inventory {inventory}")
            check_publication(row, work, number)
            catalogue.append(catalogue_row(pid))
            if pid == 332568:
                edition.append(edition_row())
        if pid in PARALLELS:
            ref = PARALLELS[pid]
            check_publication(row, ref.work, ref.number, ref.role)
            citations.append(citation_row(pid))
    for group, expected in ((catalogue, NMC), (edition, (332568,)), (citations, PARALLELS)):
        group.sort(key=lambda r: r["source_id"])
        if [r["source_id"] for r in group] != sorted(map(p_number, expected)):
            raise ValueError("Missing or repeated Copenhagen evidence")
    return catalogue, edition, citations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    for group in build(read(args.cdli)):
        name = group[0]["source"]
        print(write(args.output_dir / f"{name}.jsonl.gz", group), name)


if __name__ == "__main__":
    main()
