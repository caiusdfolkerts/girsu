"""Verify the Tello citations in Scheil and Thureau-Dangin, RT 19 (1897)."""
from __future__ import annotations

import argparse
from pathlib import Path
import re

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications

SCAN = "https://archive.org/download/recueildetravaux00mas/recueildetravaux00mas.pdf"
OCR = SCAN.replace(".pdf", "_djvu.txt")
OCR_SHA = "13612df5c2bac9aa85d2c7e4f9afdb1621209eadfbf3aa4141ca55b4d7473f82"
PAGES = {49: 61, 50: 62, 51: 63, 62: 74, 63: 75, 186: 206}
INDEX_SHA = "06c9393cd03b6ba6cb2a46c0d6ea63e8f5dbc76169e748e42b4277da4f2fdb96"
IMAGES = {
    49: "5fd6222870ee5223e57df8c4be232915258196bd63bc6162c747a8dce18009e3",
    50: "65de1c18c6073a538514c92a677c99474a435cb58e5db5db76f138d883ba2e77",
    51: "25d39b0e7ac930dbc2db5096c1da364a9606a375e6a4b2e45686802f24719205",
    62: "1e84abd0f1dbafba7600ec3addb08a7888664b38d57d24799d0bcf8608d8f80c",
    63: "c082973fae2f1b6845557e898ba9fe56ee9fca0826ccbfb261abc37db35fe540",
    185: "f9645495111c7bf57ded46d88ca2b30e0ba5e1a8a643bd73c563fc8486914d72",
    186: "e3379f42468e0b570bf5393f86153258fc5d46319bbcab0bbe939023a59c0755",
}
KEYS = {35561, 1648843}
# CDLI museum and citation, BDTNS locator, printed page, note, citation scope.
ITEMS = {
    110633: ("Ist L 00763", 35561, "049 6", "p. 49 no. 6", 49,
             "Seal impression. Discussion continues on p. 50 with the bearer’s title in the tablet text."),
    110824: ("Ist L 00954", 35561, "049 5", "p. 49 no. 5", 49,
             "Seal impression. Scheil reads Bur-Sin and Ur-Bau. CDLI gives Amar-Suen and Ur-Baba."),
    110871: ("Ist L 01001", 35561, "049 9", "p. 50 no. 9", 50,
             "Seal impression of Alla-mu. The printed text abbreviates the royal titles and stops at the office. "
             "Scheil questions the contemporaneity of the official and Šulgi."),
    128381: ("unknown", 35561, "050 7", "p. 50 no. 7", 50,
             "Seal of Mu-kalla, a boatman. Scheil reports a Tello tablet in Constantinople without a number."),
    128382: ("unknown", 35561, "049 8", "p. 50 no. 8", 50,
             "Seal impression of a scribe, son of Zi-mu. The provenance is given by reference to the preceding item."),
    128383: ("unknown", 35561, "062 1", "p. 62 no. 1", 62,
             "Closing formula on a legal tablet. Scheil reports Djokha as the source of the documents."),
    128384: ("unknown", 35561, "062 2", "p. 63 no. 2", 63,
             "Closing formula with the year of the defeat of Anšan. Scheil reports Djokha as the source."),
    110663: ("Ist L 00793", 1648843, None, "p. 186", 186,
             "Offering record. The author describes the tablet and display case on pp. 185–186."),
    110606: ("Ist L 00737", 17906, "737", None, 186,
             "Month sequence in a manuscript then described as unpublished. Museum number 737, p. 186 n. 2."),
    128569: ("Ist O 1107", 1648732, "416", None, 51,
             "Cadastral record numbered 1107, cited in the comment on seal no. 10."),
    132345: ("Ist L 02742", 39298, "2742", None, 50,
             "Proposed carrier for the seal published on p. 50 no. 8."),
}
WORKS = {
    35561: ("Vincent Scheil", "Notes d’épigraphie et d’archéologie assyriennes", "44–64"),
    1648843: ("François Thureau-Dangin", "Le culte des rois dans la période prébabylonienne", "185–187"),
}


def verify_ocr(path):
    if sha(path) != OCR_SHA:
        raise ValueError("Check Internet Archive OCR")
    text = " ".join(path.read_text().split()).replace("Constan- tinople", "Constantinople")
    for anchor in ("A Kurub-Samas", "Légende d'un cylindre empreint sur une tablette de Telloh",
                   "Empreinte d'un cachet. Même provenance.", "Au temps où Ur (an) NE KU",
                   "où (le roi d'Ur) dévasta Ansan", "d'où j'ai rapporté ces documents, en avril 1894",
                   "offert au musée de Constantinople (n° 1107) par M. Calawassi",
                   "d'environ cinq à six centimètres de hauteur", "Musée de Constantinople (n\" 737)"):
        if anchor not in text:
            raise ValueError(f"Check OCR anchor {anchor}")


def verify_index(path):
    import json
    if sha(path) != INDEX_SHA:
        raise ValueError("Check Internet Archive page index")
    index = {x["leafNum"]: x["pageNumber"] for x in json.loads(path.read_bytes())["pages"]}
    if any(index[leaf] != str(page) for page, leaf in PAGES.items()):
        raise ValueError("Check page offset")


def select(records):
    chosen = {}
    for record in records:
        pid = record["id"]
        keys = {x["publication_id"] for x in record.get("publications", ())}
        if pid not in ITEMS and not KEYS.intersection(keys):
            continue
        museum, key, ref, _, _, _ = ITEMS[pid]
        if (pid in chosen or record["museum_no"] != museum or key not in keys or
                publications(record).get(key) != ([ref] if ref else None)):
            raise ValueError(f"Check RT 19 crosswalk for {pid}")
        chosen[pid] = record
    if set(chosen) != set(ITEMS):
        raise ValueError("Missing cited item")
    return chosen


def seals(records, remarks):
    impression = records[128382]["inscription"]["atf"].split("@obverse")[1].splitlines()
    carrier = records[132345]["inscription"]["atf"].split("@seal 1")[1].splitlines()
    lines = [x.strip() for x in impression if x.strip()]
    if lines != [x.strip() for x in carrier if x.strip()] or len(lines) != 3:
        raise ValueError("Check the two seal texts")
    note = remarks[128382]
    link, = [x for x in note["relations"] if x["kind"] == "seal_impression_on"]
    if (link["target"], link["status"]) != ("bdtns:043522", "candidate"):
        raise ValueError("Check the seal proposal")
    if not any(x["external_resource_id"] == 1 and x["external_resource_key"] == "043522"
               for x in records[132345]["external_resources"]):
        raise ValueError("Check the proposed seal carrier")
    return note["url"]


def build(records, folder):
    chosen = select(records)
    evidence = {name: {int(x["source_id"][1:]): x for x in read(folder / f"{name}.jsonl.gz")
                       if int(x["source_id"][1:]) in chosen}
                for name in ("bdtns", "bdtns_remarks", "istanbul_itt", "oracc")}
    seal_note = seals(chosen, evidence["bdtns_remarks"])
    for pid, row in sorted(ITEMS.items()):
        museum, key, ref, bdt_ref, page, note = row
        bdt = evidence["bdtns"].get(pid, {})
        ora = evidence["oracc"][pid]
        work = key if key in WORKS else 1648843 if pid == 110606 else 35561
        authors, title, pages = WORKS[work]
        url = SCAN + f"#page={PAGES[page]}"
        publication = dict(
            key=f"cdli:{work}", designation="RT 19", authors=authors,
            year="1897", title=title, volume="19", pages=pages,
            journal="Recueil de travaux relatifs à la philologie et à l’archéologie égyptiennes et assyriennes",
            reference=bdt_ref or f"p. {page}", page=page, url=url, type="citation",
        )
        details = dict(
            cdli_museum_no=museum, cdli_publication_id=key, cdli_reference=ref,
            bdtns_url=bdt.get("url"), bdtns_reference=bdt_ref, oracc_url=ora["url"],
            oracc_designation=ora["details"].get("designation"), scope=note, ocr_url=OCR,
            credit="Harold B. Lee Library, Brigham Young University",
            archive_leaf=PAGES[page], archive_index=SCAN.replace(".pdf", "_page_numbers.json"),
            archive_scan_sha256=IMAGES[page],
            archive_reader=f"https://archive.org/details/recueildetravaux00mas/page/n{PAGES[page]-1}/mode/1up",
            rights="Public-domain historical edition. Archive.org scan and OCR.",
        )
        issues = []
        relations = []
        resources = []
        status = "asserted"
        if pid in (110633, 110824, 110871, 128381, 128382, 128383, 128384, 110663):
            scope = "seal" if pid not in (128383, 128384, 110663) else "closing formula" if pid != 110663 else "tablet"
            kinds = ["hand_copy" if pid == 110663 else "cuneiform_type", "translation"]
            for kind in kinds:
                target = SCAN + "#page=75" if pid == 128383 and kind == "translation" else url
                resources.append(compact(dict(kind=kind, url=target, scope=scope, credit=authors,
                                              language="fr" if kind == "translation" else None,
                                              rights="Historical print edition, 1897.")))
        if bdt_ref:
            link, = [x for x in bdt["publications"] if x.get("key") ==
                     ("bdtns:B000017" if key == 1648843 else "bdtns:B000013")]
            if link["reference"] != bdt_ref or bdt["status"] != "confirmed":
                raise ValueError(f"Check BDTNS crosswalk for {pid}")
            publication["type"] = link["type"]
            if pid in (110633, 110824, 110871, 128381, 128382):
                details["historical_collection"] = "Musée de Constantinople"
                details["historical_provenience"] = "Telloh"
                details["historical_inventory"] = ("Reported without a number." if pid in (110633, 110824, 128381)
                                                   else "No number given in the printed entry.")
        if pid == 110824:
            issues.append(dict(
                kind="seal_reading",
                detail="Scheil gives Ur-Bau. The ITT II/1 seal index gives Ur-Adad. CDLI reads Ur-Baba.",
            ))
        if pid in (110871, 128382, 128384):
            issues.append(dict(
                kind="page_difference",
                detail=f"The CDLI locator gives p. {int(ref.split()[0])}. The cited passage is on p. {page}.",
            ))
        if pid == 128381:
            details["cdli_atf_header"] = chosen[pid]["inscription"]["atf"].splitlines()[0]
            issues.append(dict(kind="atf_header_difference", detail="The ATF heading gives p. 49, the catalogue p. 50."))
        if pid in (128382, 132345):
            details["seal_note"] = seal_note
            details["seal_comparison"] = "The three numbered lines agree in the CDLI texts."
            if pid == 128382:
                target, kind = "P132345", "seal_impression_on"
            else:
                target, kind = "P128382", "possible_published_seal"
                status = "candidate"
                publication["reference"] = "p. 50 no. 8 (seal)"
            relations.append(dict(
                target=target, kind=kind, status="candidate",
                evidence="BDTNS 000097 proposes TCTI 2 2742. CDLI links that carrier to BDTNS 043522.",
                url=seal_note,
            ))
        if pid in (128383, 128384):
            if bdt["object"]["provenience"] != "Umma":
                raise ValueError("Check Djokha provenance")
            details["historical_origin"] = "Djokha"
            details["print_scope"] = "Section XXVIII. Each formula is printed over three lines, without a number."
            details["translation_page"] = 63
            details["translation_url"] = SCAN + "#page=75"
            details["historical_acquisition"] = "Scheil reports bringing the documents from Djokha in April 1894."
            details["bdtns_museum_no"] = bdt["object"]["museum_no"]
            details["bdtns_provenience"] = "Umma"
            issues.append(dict(
                kind="provenience_difference",
                detail="Scheil assigns the tablets to Djokha. BDTNS gives Umma. CDLI places them in Girsu.",
            ))
        if pid == 110663:
            entry = evidence["istanbul_itt"][pid]
            if entry["object"]["dimensions"]["height_mm"] != 40:
                raise ValueError("Check ITT height")
            details["height_mm"] = dict(remembered_range=[50, 60], itt_1910=40)
            details["historical_display"] = "Constantinople, in a case of tablets from the penultimate Tello campaign."
            details["height_source_url"] = SCAN + "#page=205"
            issues.append(dict(
                kind="dimension_difference",
                detail="Thureau-Dangin recalled a height of roughly 5–6 cm. ITT II/1 p. 27 gives 40 mm.",
            ))
        if pid == 110606:
            status = "candidate"
            publication["reference"] = "p. 186 n. 2 (museum no. 737)"
            details["historical_inventory"] = "737"
            details["comparison"] = ("The museum number and a sequence ending in the Dumuzi festival support "
                                     "the proposed reference. Several month names are read differently.")
            details["checked_cdli_lines"] = "obv. i 21, ii 4, 16, 23 and iii 4"
        if pid == 128569:
            if ora["object"]["museum_no"] != "L. 01107" or bdt["object"]["museum_no"] != "L 01107":
                raise ValueError("Check historical number 1107")
            publication["reference"] = "p. 51, comment on no. 10 (museum no. 1107)"
            details["historical_inventory"] = "1107"
            details["historical_acquisition"] = "Gift of M. Calawassi of Chatra to the Constantinople museum."
            details["historical_provenience"] = "Telloh"
            details["historical_collection"] = "Musée de Constantinople"
            details["checked_cdli_lines"] = "rev. ii 1–2, officer and year formula"
            details["bdtns_museum_no"] = bdt["object"]["museum_no"]
            issues.append(dict(
                kind="inventory_difference",
                detail="The printed report gives 1107 without a prefix. CDLI has Ist O 1107 and BDTNS has L 01107.",
            ))
        yield compact(dict(
            source_id=p_number(pid), source="istanbul_rt19", status=status,
            basis="Historical publication checked against the catalogue and linked references.",
            url=url, publications=[publication], resources=resources, details=compact(details),
            issues=issues, relations=relations,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--ocr", type=Path)
    parser.add_argument("--index", type=Path)
    parser.add_argument("--folios", type=Path, help="Local archive page images named rt19-<printed page>.jpg")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_rt19.jsonl.gz")
    args = parser.parse_args()
    if args.ocr:
        verify_ocr(args.ocr)
    if args.index:
        verify_index(args.index)
    if args.folios:
        for page, digest in IMAGES.items():
            if sha(args.folios / f"rt19-{page}.jpg") != digest:
                raise ValueError(f"Check folio for page {page}")
    print(write(args.output, build(read(args.cdli), args.evidence_dir)), "records")


if __name__ == "__main__":
    main()
