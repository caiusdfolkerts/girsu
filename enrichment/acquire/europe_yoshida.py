"""Amherst and Yoshida concordances, with edition checks for Al-Rāfidān IX."""
import argparse
from pathlib import Path
from typing import NamedTuple

from ..common import ROOT, p_number, read, sha, write
from .europe_checks import matches
from .europe_molina import AMHERST, URL as SURVEY, article, check

SOURCE = "europe_yoshida"
PDF = "https://www.kokushikan.ac.jp/research/ICSAI/publication/pdf/0285_4406_009.pdf"
ARCHIVE = "https://www.kokushikan.ac.jp/research/ICSAI/publication/"
DIGEST = "3cb9619bda8056c155aedb86b3c0e4921473cad7de88d0054012564438039ff7"
MANDER = ("https://www.academia.edu/9805816/An_Archive_of_Kennelmen_and_Other_Workers_in_Ur_III_"
          "Lagash_Supplemento_80_Annali_dellIstituto_Universitario_Orientale_di_Napoli_54_1994_")
RIGHTS = "Copyright retained by author and publisher. Link only."
OWNER = "Keiryoh Yoshida, Hiroshima"
CREDIT = "Mamoru Yoshikawa, Al-Rāfidān IX (1988), via Kokushikan University"


class Entry(NamedTuple):
    number: int
    amherst: str
    dimensions: str
    date: str
    text_page: int
    translation_page: int
    copy_page: int
    faces: tuple[str, ...]


BOTH = ("obverse", "reverse")
# The catalogue on p. 195 gives the two dimensions in cm and the date.
# The numbered drawings on pp. 198–200 show the indicated faces.
RAFIDAN = {
    100936: Entry(1, "097", "3.0 × 2.5", "Šulgi 29", 195, 195, 198, BOTH + ("left",)),
    100881: Entry(2, "043", "3.0 × 2.6", "Šulgi 46", 196, 196, 198, BOTH),
    100889: Entry(3, "051", "3.0 × 2.7", "Šulgi 48 ?", 196, 196, 198, ("obverse",)),
    100906: Entry(4, "068", "2.8 × 2.3", "Amar-Sin 3", 196, 196, 199, BOTH),
    100916: Entry(5, "078", "2.8 × 2.6", "Amar-Sin 4", 196, 197, 199, BOTH),
    100919: Entry(6, "080b", "2.7 × 2.0", "Amar-Sin 5", 197, 197, 199, BOTH),
    100952: Entry(7, "113", "2.7 × 2.4", "No date", 197, 197, 200, ("obverse",)),
}
ASJ = {
    102410: (259, 7), 102412: (260, 9), 102413: (260, 10),
    114507: (260, 11), 114508: (261, 12), 102417: (261, 14),
    102418: (262, 15), 102419: (262, 16), 102420: (262, 17),
    102421: (263, 18), 102422: (263, 19), 102423: (263, 20),
}
TARGETS = RAFIDAN.keys() | ASJ.keys() | {100918}


def page(printed):
    return f"{PDF}#page={printed + 55}"


def conflict(pid):
    other = 100919 if pid == 100918 else 100918
    return dict(
        kind="publication_locator_conflict", target=p_number(other), url=page(197),
        detail=("CDLI and Molina 2008 n. 94 associate Al-Rāfidān IX no. 6 with Amherst 80a. "
                "Yoshikawa’s catalogue names Amherst 80 Right, and his reading gives day 10. "
                "Mander 1994 nos. 33 and 34 distinguish day 8 (80a) from day 10 (80b). "
                "The edition and BDTNS support 80b, P100919."),
    )


def mander(pid):
    number = 33 if pid == 100918 else 34
    return dict(key="bdtns:B000787", type="edition", authors="P. Mander", year="1994",
                title="An Archive of Kennelmen and Other Workers in Ur III Lagash",
                designation="Annali dell’Istituto Universitario Orientale di Napoli 54, Supplemento 80",
                reference=f"no. {number}", url=MANDER)


def edition(pid, entry):
    number = entry.number
    text = entry.text_page
    drawing = entry.copy_page
    details = dict(retrieved="2026-12-27", source_sha256=DIGEST, catalogue_url=page(195),
                   journal_archive=ARCHIVE, catalogue_entry=f"p. 195, text {number}",
                   historical_collection=AMHERST, reported_collection_1988=OWNER,
                   date_as_printed=entry.date, source_credit=CREDIT, rights=RIGHTS)
    row = dict(
        source=SOURCE, source_id=p_number(pid), url=page(text), status="confirmed", details=details,
        basis="Yoshikawa’s catalogue, Amherst number and numbered edition checked against CDLI and BDTNS",
        identifiers=[dict(scheme="amherst", value=entry.amherst, url=page(195))],
        object=dict(dimensions=f"{entry.dimensions} cm", provenience="Girsu"),
        publications=[dict(
            key="cdli:1643751", designation="Al-Rāfidān 9", type="edition", year="1988",
            title="Sumerian Tablets in Japanese Private Collections (III)", authors="Mamoru Yoshikawa",
            reference=f"p. {text}, text {number}, copy p. {drawing}", url=page(text),
        )],
    )
    if entry.translation_page != text:
        row["publications"][0]["reference"] = f"pp. {text}–{entry.translation_page}, text {number}, copy p. {drawing}"
    resources = []
    for kind, printed in (("transliteration", text), ("translation", entry.translation_page)):
        item = dict(kind=kind, url=page(printed), locator=f"p. {printed}, text {number}",
                    credit=CREDIT, rights=RIGHTS)
        if kind == "translation":
            item["language"] = "en"
        resources.append(item)
    for face in entry.faces:
        resources.append(dict(kind="hand_copy", face=face, url=page(drawing),
                              locator=f"p. {drawing}, text {number}", credit=CREDIT, rights=RIGHTS))
    row["resources"] = resources
    if pid == 100919:
        details.update(printed_identifier="Amherst 80, Right", day=10, day_source="p. 197, text 6, line 7")
        row["basis"] = "Amherst 80 Right, day 10 in Yoshikawa and Mander no. 34, and BDTNS concordance"
        row["publications"].extend([mander(pid), article("p. 40 n. 94")])
        row["issues"] = [conflict(pid)]
    else:
        row["publications"].append(article("p. 40 n. 94"))
        row["issues"] = [postal_issue()]
    if pid == 100906:
        row["issues"].append(dict(kind="reading_review", detail=(
            "Yoshikawa’s first line gives a tentative quantity of two and discusses the lost unit. "
            "The CDLI reading gives three and a different unit. Check against the earlier Pinches copy.")))
    if pid == 100916:
        details["editorial_note"] = "The comments on p. 197 discuss the commodity and the building name."
    return row


def postal_issue():
    return dict(kind="collection_review", detail=(
        "CDLI collection 852 is labeled National Postal Museum, Ottawa. The inventory reads Yoshida. "
        "The Japanese collection attribution is consistent with BDTNS and the historical survey."))


def record(pid):
    if pid in RAFIDAN:
        return edition(pid, RAFIDAN[pid])
    if pid == 100918:
        return dict(
            source=SOURCE, source_id=p_number(pid), url=MANDER, status="confirmed",
            basis="Amherst 80a and day 8 in Mander no. 33 agree with CDLI and BDTNS",
            publications=[mander(pid), article("p. 40 n. 94")],
            resources=[dict(kind=kind, url=MANDER, locator="no. 33", credit="P. Mander", rights=RIGHTS,
                            **extra) for kind, extra in (("transliteration", {}), ("translation", {"language": "en"}))],
            details=dict(retrieved="2026-12-27", historical_collection=AMHERST, day=8,
                         disputed_collection=dict(status="candidate", reported="K. Yoshida", source=SURVEY),
                         comparison_url=page(197), source_sha256=DIGEST),
            issues=[conflict(pid), dict(kind="collection_review", detail=(
                "CDLI’s Yoshida label and collection 852 disagree. The edition cited for the Yoshida "
                "attribution concerns Amherst 80b. The holding of 80a remains unresolved."))],
        )
    printed, number = ASJ[pid]
    named = pid in (114507, 114508)
    locator = "p. 28, Japan, private collections"
    if named:
        locator += " and p. 40 n. 94"
    details = dict(retrieved="2026-12-27", source_credit="Manuel Molina", rights=RIGHTS,
                   scope="item" if named else "collection", reported_collection_2008="K. Yoshida, Hiroshima",
                   survey_collection_size=20, cdli_reference=f"p. {printed} {number}",
                   bdtns_reference=f"p. 257 no. {number}")
    if named:
        details["historical_collection"] = AMHERST
        details["survey_reference"] = f"MVN 5, {287 if pid == 114507 else 288} = ASJ 10, 257 no. {number}"
    row = dict(
        source=SOURCE, source_id=p_number(pid), url=SURVEY, status="confirmed" if named else "asserted",
        basis=("Molina’s MVN 5 and ASJ 10 concordance agrees on both item numbers" if named else
               "Molina’s collection listing, CDLI Yoshida inventory and BDTNS collection match"),
        publications=[article(locator)], details=details,
    )
    if pid == 114508:
        row["issues"] = [dict(kind="collection_review", detail=(
            "CDLI records the dispersed Amherst collection. Molina and BDTNS also name Yoshida."))]
    else:
        row["issues"] = [postal_issue()]
    if pid == 102422:
        details["additional_locator"] = dict(
            reference="ASJ 10, pp. 254–255, text 19", source="Yoshikawa 1988, p. 197, text 6, comment on line 2",
            url=page(197), source_sha256=DIGEST,
        )
        row["issues"].append(dict(kind="publication_locator_review", detail=(
            "Yoshikawa’s later cross-reference gives pp. 254–255. CDLI gives p. 263 and BDTNS p. 257. "
            "The original ASJ 10 edition should be checked for separate text and copy locations.")))
    return row


def anchors(pid):
    if pid == 100918:
        return {8213: "080a", 1643751: "199 6"}
    if pid in RAFIDAN:
        entry = RAFIDAN[pid]
        refs = {8213: entry.amherst}
        if pid != 100919:
            refs[1643751] = f"{entry.copy_page} {entry.number}"
        return refs
    printed, number = ASJ[pid]
    refs = {9951: f"p. {printed} {number}"}
    if pid in (114507, 114508):
        refs[21545] = "287" if pid == 114507 else "288"
    return refs


def build(records):
    found = set()
    for row in records:
        pid = row["id"]
        if pid not in TARGETS:
            continue
        if pid in (100919, 114508):
            check(row, 969, f"Anonymous {pid}", anchors(pid))
        else:
            check(row, 852, "Yoshida —", anchors(pid))
        if pid in (100918, 100919):
            day = "8(disz)" if pid == 100918 else "1(u)"
            if not matches(row, f"u4 {day}-kam"):
                raise ValueError(f"Check day in {p_number(pid)}")
        if pid in found:
            raise ValueError(f"Repeated P{pid}")
        found.add(pid)
    if found != TARGETS:
        raise ValueError(f"Missing Yoshida targets {TARGETS - found}")
    return [record(pid) for pid in sorted(found)]


def verify_bdtns(records):
    found = set()
    for row in records:
        pid = int(row["source_id"][1:])
        if pid not in TARGETS:
            continue
        publications = {(p["abbreviation"], p["reference"]) for p in row["publications"]}
        if pid in RAFIDAN:
            entry = RAFIDAN[pid]
            key = ("Al-Rafidan 9", f"p. {entry.copy_page} no. {entry.number}")
        elif pid == 100918:
            key = ("Amherst", "080a")
        else:
            key = ("ASJ 10", f"p. 257 no. {ASJ[pid][1]}")
        if (key not in publications or pid in found
                or ("K. Yoshida" in row["object"]["collection"]) != (pid != 100918)):
            raise ValueError(f"Check BDTNS cross-reference for {p_number(pid)}")
        found.add(pid)
    if found != TARGETS:
        raise ValueError(f"Missing BDTNS cross-references {TARGETS - found}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    parser.add_argument("--bdtns", type=Path, default=ROOT / "evidence/bdtns.jsonl.gz")
    parser.add_argument("--verify-cache", type=Path)
    args = parser.parse_args()
    if args.verify_cache and sha(args.verify_cache / "raf_ix.pdf") != DIGEST:
        raise ValueError("Check Al-Rāfidān IX scan version")
    verify_bdtns(read(args.bdtns))
    print(write(args.output_dir / f"{SOURCE}.jsonl.gz", build(read(args.cdli))), SOURCE)


if __name__ == "__main__":
    main()
