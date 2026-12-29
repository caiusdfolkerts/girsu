"""Published descriptions of field plans, keyed by reviewed objects and editions.

Run python3 -m enrichment.acquire.istanbul_maps. This is an offline collation.
The scope includes the Harvard example compared by Wheat with the Istanbul
tablet. Dimensions concern the physical object only. The reported land areas
remain in each scholar's own units under the corresponding study.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from ..common import ROOT, p_number, read, write
from .istanbul import ITT_II, RTC_ID, issue, publications
from .istanbul_catalogue import citation, page_url

ITT_III = 18242
QUILLIEN = "https://www.numdam.org/item/RHM_2003__9_1_9_0/"
QUILLIEN_PDF = "https://www.numdam.org/article/RHM_2003__9_1_9_0.pdf#page="
WHEAT = "https://etheses.bham.ac.uk/id/eprint/4350/1/Wheat13PhD.pdf"
CORO_DOI = "10.1515/9783112228760-009"
CORO = ("https://www.degruyterbrill.com/document/doi/10.1515/"
        "9783112228760/pdf?licenseType=open-access#page=182")

# P number -> exact museum string, collection, CDLI edition and reference.
MATCH = {
    "P110907": ("Ist L 01038", 326, ITT_II, "1038"),
    "P111941": ("SM 1899.02.281", 17, 19323, "081 HSM 1659"),
    "P128569": ("Ist O 1107", 326, RTC_ID, "416"),
    "P143155": ("Ist L 06530", 326, ITT_III, "6530"),
    "P143160": ("Ist L 06604", 326, ITT_III, "6604"),
}

# Observations on layout in the copies, made independently of the digital
# transliterations. Locators are explicit, as plates carry several items.
COPIES = {
    "P110907": (
        28, 138, "bottom pair",
        "Three sides of a rectangle. Labels run inside and outside the outline.",
        "Small groups of signs at the upper and right edges.",
    ),
    "P143155": (
        55, 118, "middle pair",
        "Narrow adjacent compartments at the top. Signs extend to the left of the outline.",
        "A divided plan with several parallel horizontal lines. Groups of signs extend "
        "to the right of and below the outline.",
    ),
    "P143160": (
        78, 164, "right pair",
        "A horizontal baseline above two adjoining triangles. The common side extends "
        "past the apex. Several groups of signs run vertically below the diagram.",
        "A ruled block of text, incomplete at left, with an uninscribed space below in the copy.",
    ),
}


def published_layout(pid):
    museum, _, publication, ref = MATCH[pid]
    plate, scan, position, obverse, reverse = COPIES[pid]
    if publication == ITT_II:
        part, year, book = "II/1", "1910", "p1inventairedestab02consuoft"
    else:
        part, year, book = "III/2", "1912", "inventairedestab03consuoft"
    url = f"https://archive.org/details/{book}/page/n{scan}/mode/1up"
    return dict(
        url=url,
        publications=[dict(
            key=f"cdli:{publication}", designation="ITT " + part, type="hand_copy",
            reference=f"pl. {plate}, no. {ref}", authors="H. de Genouillac", year=year, url=url,
        )],
        details=dict(
            scope="layout in hand copy", cdli_museum_no=museum,
            printed_plate=plate, position_on_plate=position,
            obverse=obverse, reverse=reverse, scan_credit="Robarts Library, University of Toronto",
        ),
    )


def wheat(locator):
    return dict(
        key="bham:4350", authors="Elizabeth Ruth Josie Wheat",
        title="Terrestrial Cartography in Ancient Mesopotamia", type="study",
        designation="University of Birmingham PhD thesis", year="2012",
        reference=locator, url=WHEAT,
    )


def harvard():
    return dict(
        url=WHEAT, object=dict(material="clay"),
        publications=[wheat("pp. 51–53, n. 116 and fig. 23")],
        details=dict(
            scope="study of field plan", inventory_in_study="HSM 1659",
            provenance_in_note="Lagash, findspot unknown",
            drawing_credit="Wheat fig. 23 after M. Liverani (1990), p. 150",
            illustration="Scaled drawing and transliteration on p. 52",
            comparison="Wheat p. 53 compares the two smaller plans with Ist. O 1107.",
            field_area_in_study="66½ iku",
        ),
    )


def istanbul():
    copies = [
        ("hand_copy", 7, "F. Thureau-Dangin, both faces in Quillien fig. 1", {}),
        ("drawing", 8, "J. Quillien, scale drawing, fig. 2", {"face": "obverse"}),
        ("transliteration", 14, "J. Quillien, §2.4, lines 1–12", {"face": "reverse", "language": "sux"}),
        ("translation", 14, "J. Quillien, §2.4, lines 1–12, pp. 22–23", {"face": "reverse", "language": "fr"}),
    ]
    resources = [
        dict(kind=kind, url=QUILLIEN_PDF + str(page), credit=credit, work="bdtns:B006348",
             rights="Link only. Revue d’histoire des mathématiques, Société mathématique de France.", **extra)
        for kind, page, credit, extra in copies
    ]
    resources.extend([
        dict(kind="drawing", url=WHEAT, face="obverse", work="bham:4350",
             credit="E. Wheat fig. 25 after F. Thureau-Dangin (1897), p. 13 fig. 1",
             rights="Link only. Consult the University of Birmingham thesis notice."),
        dict(kind="drawing", url=CORO, face="obverse", work="doi:" + CORO_DOI,
             credit="P. Corò and M. Maiocchi, fig. 9.6, annotations on the hand copy",
             rights="Link only. Chapter marked CC BY-NC-ND 4.0."),
    ])
    return dict(
        url=QUILLIEN,
        object=dict(
            material="clay",
            dimensions=dict(
                first_dimension_mm=127, second_dimension_mm=108, reported_unit="m",
                reported_values=["0.127", "0.108"], source="Quillien (2003), p. 14",
                url=QUILLIEN_PDF + "6",
            ),
        ),
        publications=[
            citation("I", "7", 1107),
            dict(citation("I", "1"), reference="p. 1 n. 2"),
            dict(key="bdtns:B006348", authors="Jacques Quillien", year="2003", type="study",
                 title="Deux cadastres de l’époque d’Ur III", designation="RHM 9",
                 reference="pp. 13–23, figs. 1–2, §2.4", url=QUILLIEN),
            wheat("pp. 53–55, nn. 120–123 and fig. 25"),
            dict(key="doi:" + CORO_DOI, authors="Paola Corò and Massimo Maiocchi",
                 type="study", designation="Writing as Visual Experience, ch. 9",
                 title="Multiplying Meanings Through Text and Image in Babylonian Cadastral Maps",
                 reference="pp. 169–170, fig. 9.6 and n. 21", doi=CORO_DOI, url=CORO),
        ],
        resources=resources,
        details=dict(
            scope="published history and studies of RTC 416", cdli_museum_no="Ist O 1107",
            catalogue=dict(
                inventory="1107", concordance="RTC 416", url=page_url("I", 7),
                excluded_excavator="Ernest de Sarzec",
                museum_entry="Entered with the tablets of 1895.",
                entry_source=page_url("I", 1), entry_locator="ITT I p. 1 n. 2",
            ),
            quillien=dict(
                inventory="MIO 1107", cdli_publication_id=1656175,
                find_report=dict(
                    scope="MIO 1107 and Wengler 36 collectively", locator="pp. 9–10",
                    statement="The author attributes both tablets to illicit excavations near Lagaš.",
                ),
                image_source="Quillien p. 14 reports working from copies. No photograph was available to him.",
                reverse=dict(
                    locator="pp. 22–23 §2.4", lines=12,
                    land_areas_by_line={
                        "1": {"periphery": "136 bur 1 eše 1 iku 1 DIŠ"},
                        "2": {"centre": "503 bur 1 eše 3 iku 1 ubu 1 DIŠ"},
                        "3": {"cultivable": "497 bur 1 eše 2 iku"},
                        "4": {"rough": "142 bur 1 eše 3 iku"},
                        "5": {"total": "639 bur 2 eše 5 iku"},
                    },
                    village="Šulgi-sipa-kalam-ma", responsible="Še’ilḫa",
                    surveyors=["Lugal-itida", "Ur-dIgalim"], royal_supervisor="Inim-dŠara₂",
                    year_formula_subject="destruction of Šašru", year_options=["Šulgi 42", "Amar-Sîn 6"],
                ),
            ),
            wheat=dict(
                inventory="Ist. O (MIO) 1107", locator="p. 53 n. 121",
                provenance="Lagash-Girsu region, findspot unknown", material="clay",
                land_areas_on_page_54=dict(
                    centre="136 bur 1 eše 1 iku 1 nindan",
                    periphery="503 bur 1 eše 3 iku 1 ubu 1 nindan", total="639 bur 2 eše 5 iku",
                ),
            ),
            coro_maiocchi=dict(
                reference="RTC 416", chapter_copyright_year="2027", reviewed="2026-12-26",
                observation="Labels have several orientations. The authors propose an orthogonal "
                            "arrangement for exterior labels.",
            ),
        ),
        issues=[
            issue("findspot", "ITT I excludes the Sarzec excavation. Entry with the 1895 tablets "
                  "does not establish an excavation year or a precise findspot."),
            issue("area_labels", "Wheat p. 54 and Quillien p. 22 allocate the smaller and larger areas "
                  "to opposite parts of the plan. Their overall totals agree."),
            issue("year_options", "CDLI gives Šulgi 42. Quillien p. 23 also allows Amar-Sîn 6."),
            issue("publication_locator", "The CDLI reference 13 to publication 1652099 is outside pp. 69–86. "
                  "Wheat n. 120 and BDTNS B000015 cite Un cadastre chaldéen, RA 4, pp. 13–27 "
                  "(1897). Quillien dates the article to 1898."),
        ],
    )


def build(records):
    selected = {}
    for r in records:
        pid = p_number(r["id"])
        if pid not in MATCH:
            continue
        museum, collection, pub, ref = MATCH[pid]
        links = publications(r)
        if (pid in selected or r.get("museum_no") != museum or links.get(pub) != [ref]
                or collection not in {c["collection_id"] for c in r.get("collections", ())}):
            raise ValueError(f"Check plan identity and edition for {pid}")
        if pid == "P128569":
            if (links.get(1652099) != ["13"] or
                    1656175 not in {x["publication_id"] for x in r["publications"]}):
                raise ValueError("Check catalogue references for MIO 1107")
            fields = istanbul()
        elif pid == "P111941":
            fields = harvard()
        else:
            fields = published_layout(pid)
        selected[pid] = dict(
            source="istanbul_maps", source_id=pid, status="confirmed",
            basis="Collection, museum record and edition number checked against the cited plan.",
            **fields,
        )
    yield from (selected[pid] for pid in sorted(selected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_maps.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli))), "field plans")


if __name__ == "__main__":
    main()
