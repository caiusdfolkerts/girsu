"""Link Girsu passages in the two published volumes of Sumerisch (2023)."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

from ..common import ROOT, compact, p_number, read, sha, write
from .istanbul import publications

BASE = "https://epub.ub.uni-muenchen.de/"
PDF = {
    1: BASE + "105074/1/Sallaberger_Sumerisch_Band_1.pdf",
    2: BASE + "105075/1/Colonna_d%27Istria_Sumerisch_Band_2.pdf",
}
DIGEST = {
    1: "f1c87bc1d5b4d1fc149eabeda5b8705e2147991713b9f108663e17984b9214f2",
    2: "3e3d3274728a33007b977942ac0413d398b0c8799430cb0c8f5b5282f9bf0f9f",
}
RIGHTS = ("LMU publisher PDF, CC BY-NC-ND 4.0. "
          "Third-party images retain their own credits and rights.")
LICENSE = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
TITLE = "Sumerisch: Eine Einführung in Sprache, Schrift und Texte"
WORKS = {
    1: dict(title=TITLE + ". Band 1: Die sumerische Sprache", authors="Walther Sallaberger",
            doi="10.5282/ubm/epub.105074", isbn="978-3-935012-56-0"),
    2: dict(title=TITLE + ". Band 2: Sumerische Texte in Keilschrift, Zeichenlisten",
            authors="Laurent Colonna d’Istria", translator="Walther Sallaberger",
            doi="10.5282/ubm/epub.105075", isbn="978-3-935012-57-7"),
}
# CDLI ID, museum label, work and locator, textbook page, printed citation and
# original subject description. The grammar gives excerpts, not full editions.
GRAMMAR = (
    (315656, "BM 012867", 110425, "7", 115, "BPOA 1, 7: 7′–9′",
     "A transfer to a named beneficiary. The example illustrates indirect objects."),
    (110833, "Ist L 00963", 52942, "194", 121, "NG 194: 31",
     "A claim concerning a cow. The grammatical discussion concerns the oblique object."),
    (133620, "Ist L — ?", 52942, "89", 121, "NG 89: 2–4",
     "A legal claim and its parties. The grammar abstracts the names into three roles."),
    (145739, "Ist L 10110", 39028, "240", 121, "TCS 1, 240: 9",
     "A command for the release of several people."),
    (111437, "Ist L 06715", 18567, "6715", 127, "ITT 5 6715: 5′",
     "The application of a seal and assimilation of the anteriority prefix."),
    (145703, "BM 029908", 39028, "185", 130, "TCS 1, 185: 3–7",
     "An intention to measure land at a canal mouth. The author cites the photograph under BDTNS 015142."),
    (132611, "Ist L 03372", 39298, "3372", 133, "TCTI 2, L.3372: 3–5",
     "Release of barley from a named field. A negative form expresses the lifting of a restriction."),
    (133112, "Ist L 03916", 39298, "3916", 133, "TCTI 2, 3916: 10–11",
     "The negative modal prefix in a sworn statement about repayment."),
)
# The second volume cites both P and BDTNS numbers. The dimensions are
# in source order. The book gives no definition of axes on these pages.
COPIES = (
    (145702, "MAH 16268", 39028, "182", 259, "T.33", "TCS 1, 182", "015141",
     "MAH 16268", (40, 35), "Laurent Colonna d’Istria"),
    (145700, "Ist L 00866 & MAH 16278", 39028, "177", 260, "T.34", "TCS 1, 177", "015139",
     "MAH 16278 (Tontafel), L 866 (Hülle)", (40, 35), "Laurent Colonna d’Istria"),
    (145596, "BM 024108", 51936, "p. 222 15", 261, "T.35", "AuOr. 17-18, 222, Nr. 15, BM 24108",
     "047626", "BM 24108", (48, 42, 19), "M. Molina, AuOr. 17–18, p. 222 no. 15"),
    (129868, "BM 014745", 39028, "165", 261, "T.36", "TCS 1, 165", "015130",
     "BM 14745", (44, 38, 16), "Laurent Colonna d’Istria"),
    (128443, "Ist L 00748", 1648732, "290", 269, "T.43", "RTC 290", "000730",
     "L. 748", (), "F. Thureau-Dangin, RTC 290"),
    (110613, "Ist L 00744", 17906, "744", 270, "T.44", "ITT 2, 744", "001879",
     "L 00744", (93,), "H. de Genouillac, ITT 2 744"),
)
CAUTIONS = {
    111437: "The grammar cites line 5′. CDLI has reverse 5 and a broken obverse.",
    133112: "Lines 10–11 in the grammar correspond to CDLI reverse 4–5. The quotation formula continues past the cited words.",
    145703: "The cited lines 3–7 span both faces. CDLI uses obverse 3–6 and reverse 1.",
    145739: "The grammar counts line 9 continuously. CDLI gives reverse 3.",
    145700: "The book reports one pair of dimensions for the entry containing a tablet and envelope. "
            "The 1910 description of L 866 separately gives a height of 54 mm.",
    129868: "The book and BDTNS give 44 × 38 × 16 mm. The British Museum data give length 44 and width 37 mm.",
    145596: "CDLI records 48 and 42 mm. The book gives a third dimension of 19 mm.",
}
BDTNS = {145703: "015142"}


def page_url(volume, page):
    return PDF[volume] + f"#page={page if volume == 1 else page - 178}"


def audit_pdf(volume, path):
    if sha(path) != DIGEST[volume]:
        raise ValueError(f"Check Sumerisch volume {volume}")
    raw = subprocess.check_output(["pdftotext", "-layout", str(path), "-"]).decode()
    pages = raw.split("\f")
    if volume == 1:
        for pid, museum, pub, ref, page, cited, topic in GRAMMAR:
            text = " ".join(pages[page - 1].split())
            if cited not in text:
                raise ValueError(f"Check grammar reference for {pid}")
    else:
        for pid, museum, pub, ref, page, label, cited, bdt, inventory, dims, credit in COPIES:
            text = " ".join(pages[page - 179].split())
            if not all(token in text for token in (label, cited, f"BDTNS {bdt}", p_number(pid))):
                raise ValueError(f"Check illustration reference for {pid}")


def verify(record, museum, pub, ref, bdt=None):
    pid = record["id"]
    if record["museum_no"] != museum or ref not in publications(record).get(pub, ()):
        raise ValueError(f"Check CDLI inventory and publication at {pid}")
    if bdt and bdt not in {x["external_resource_key"] for x in record["external_resources"]
                           if x["external_resource_id"] == 1}:
        raise ValueError(f"Check BDTNS number at {pid}")


def citation(volume, page, reference, cited, kind):
    work = WORKS[volume]
    return dict(
        **work, key="doi:" + work["doi"], year="2023", publisher="PeWe-Verlag",
        rights=RIGHTS, rights_url=LICENSE, designation=f"Sumerisch {volume}",
        type=kind, page=page, reference=reference, cited=cited, url=page_url(volume, page),
    )


def study_link(item, kind, credit, **extras):
    return dict(kind=kind, credit=credit, work=item["key"], url=item["url"],
                rights=RIGHTS, rights_url=LICENSE, **extras)


def grammar(record, museum, pub, ref, page, cited, topic):
    pid = record["id"]
    verify(record, museum, pub, ref, BDTNS.get(pid))
    item = citation(1, page, f"p. {page} ({cited})", cited, "citation")
    item["annotation"] = topic
    resources = [
        study_link(item, "transliteration", item["authors"], coverage="passage"),
        study_link(item, "translation", item["authors"], language="German", coverage="passage"),
    ]
    return dict(
        status="asserted", basis="Grammar example linked by exact CDLI edition and reference.",
        url=item["url"], publications=[item], resources=resources,
        details=compact(dict(
            scope="grammar_example", cdli_museum_no=museum, cdli_publication_id=pub,
            cdli_reference=ref, cited_bdtns=BDTNS.get(pid),
        )),
    )


def illustration(record, museum, pub, ref, page, label, cited, bdt, inventory, dims, credit):
    pid = record["id"]
    verify(record, museum, pub, ref, bdt)
    item = citation(2, page, f"p. {page}, {label}", cited, "edition")
    details = dict(
        scope="illustrated_text", cdli_museum_no=museum, cdli_publication_id=pub,
        cdli_reference=ref, cited_bdtns=bdt, printed_inventory=inventory,
    )
    resources = [study_link(item, "hand_copy", credit, face="obverse and reverse")]
    obj = {}
    if dims:
        measurement = dict(values_mm=list(dims), reported_unit="cm", axes="unspecified")
        if pid == 145700:
            details["entry_dimensions"] = measurement
            resources.extend((
                study_link(item, "photo", "CDLI P145700", component="tablet"),
                study_link(item, "photo", "H. de Genouillac, ITT 2 866, pl. II", component="envelope"),
                study_link(item, "hand_copy", credit, component="seal impression"),
            ))
            resources[0]["component"] = "tablet"
            for resource in resources:
                resource["scope"] = "component"
        else:
            obj["dimensions"] = measurement
    else:
        details["measurements_reported"] = "unknown"
    return compact(dict(
        status="confirmed", basis="Printed P number, BDTNS number, inventory and cited edition.",
        url=item["url"], publications=[item], resources=resources, object=obj, details=details,
    ))


def build(records):
    selected = {row[0]: (grammar, row[1:]) for row in GRAMMAR}
    selected.update({row[0]: (illustration, row[1:]) for row in COPIES})
    checked = {}
    for record in records:
        pid = record["id"]
        if pid not in selected:
            continue
        if pid in checked:
            raise ValueError(f"Duplicate CDLI record {pid}")
        make, fields = selected[pid]
        item = make(record, *fields)
        if pid in CAUTIONS:
            kind = "measurement_scope" if pid in (145700, 129868, 145596) else "passage_numbering"
            item["issues"] = [dict(kind=kind, detail=CAUTIONS[pid])]
        checked[pid] = dict(source="istanbul_sumerisch", source_id=p_number(pid), **item)
    if set(checked) != set(selected):
        raise ValueError("Missing Girsu examples")
    for pid in sorted(checked):
        yield checked[pid]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_sumerisch.jsonl.gz")
    parser.add_argument("--volume1", type=Path)
    parser.add_argument("--volume2", type=Path)
    args = parser.parse_args()
    for volume, path in enumerate((args.volume1, args.volume2), start=1):
        if path:
            audit_pdf(volume, path)
    print(write(args.output, build(read(args.cdli))), "records")


if __name__ == "__main__":
    main()
