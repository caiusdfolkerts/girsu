"""Reisner, Tempelurkunden aus Telloh (1901). Independent register and caption readings."""
from collections import defaultdict
import csv
from functools import lru_cache
from pathlib import Path
import re

from literature_labels import archive_locator


TUT = 42566
SUPERSCRIPTS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
FACES = {"f": "obverse", "r": "reverse", "l": "left edge", "b": "lower edge", "e": "edge",
         "F": "envelope obverse", "R": "envelope reverse"}
# The corrections appear together on printed p. 58 of the preliminaries, n79.
ERRATA = {
    "001": {"corrected_pages": [3], "field": "column", "printed": "XI", "corrected": "IX"},
    "017": {"corrected_pages": [19, 20, 21, 22], "field": "number", "printed": "15", "corrected": "17"},
    "028": {"corrected_pages": [30, 31], "field": "number", "printed": "25", "corrected": "28"},
    "164-10": {"corrected_pages": [129], "field": "V.A.Th.", "printed": "2487", "corrected": "2486"},
    "164-12": {"corrected_pages": [131], "field": "V.A.Th.", "printed": "2216", "corrected": "2316"},
    "164-14": {"corrected_pages": [132], "field": "V.A.Th.", "printed": "2515", "corrected": "2512"},
    "241": {"corrected_pages": [142], "field": "V.A.Th.", "printed": "2325", "corrected": "2355"},
}
for suffix in range(15, 23):
    page = 133 if suffix <= 16 else 134 if suffix <= 21 else 135
    ERRATA[f"164-{suffix}"] = {"corrected_pages": [page], "field": "number", "printed": str(142 + suffix),
                               "corrected": "164" + str(suffix).translate(SUPERSCRIPTS)}

# Printed observations accompanying the hand copies. The readings of seal
# legends below are Reisner's, including his brackets and uncertain signs.
NOTES = {
    (14, "011"): "Reverse described as uninscribed.",
    (40, "045"): "The lower surface is described as covered with seal impressions.",
    (40, "046"): "Reverse said to bear only seal impressions.",
    (40, "048"): "The outer obverse is marked broken.",
    (42, "057"): "The inscription within the rectangle on the reverse is labelled a seal impression.",
    (42, "065"): "Upper and lower portions of the reverse described as blank.",
    (43, "071"): "Space for six lines noted on the reverse.",
    (43, "074"): "About five reverse lines reported broken off.",
    (54, "094"): "Column IX moved up in the copy to fit the page.",
    (64, "107"): "Reverse described as uninscribed.",
    (78, "119"): "Reverse columns XII and XIII described as blank where preserved.",
    (81, "121"): "Lines in columns X–XIV assigned to the lower edge. A footnote marks writing after the clay had hardened.",
    (95, "139"): "Clay reportedly already quite hard when the last lines were written.",
    (105, "147"): "Reverse described as destroyed.",
    (105, "148"): "Reverse described as uninscribed.",
    (120, "159"): "Footnote supplements the end of column VI line 13.",
    (129, "164-06"): "Tablet described as compressed while still soft.",
    (129, "164-07"): "First copy labelled the flat side.",
    (141, "225"): "Tablet described as covered with a scribe’s seal impressions.",
    (142, "241"): "Case tablet. A surviving piece of the envelope repeats parts of obverse lines 2 and 4.",
    (144, "266"): "Lines 7–10 and the edge described as later writing.",
    (146, "279"): "Tablet described as covered with seal impressions.",
    (146, "282"): "Reverse described as blank.",
    (146, "287"): "Tablet described as covered with seal impressions of GAL-BAU.",
    (147, "290"): "Seal impressions noted.",
    (147, "291"): "Seal impressions compared with reverse line 3.",
    (148, "304"): "Copy labelled inner tablet.",
    (148, "306"): "V.A.Th. 2589 A labelled inner tablet, with the envelope 2589 B below it.",
    (149, "308"): "Reverse columns VII and IX marked blank.",
}
SEALS = {
    "225": "GAL ... ?, DUB-ŠAR",
    "287": "GAL-BAU",
    "291": "GAL-DINGIR RA-IB-BI",
    "293": "LUGAL-GU-GAL / DUB-SAR / DUMU GAL-BAU",
    "302": "I(?)-TA-UD-DU-A / DUB-(SAR) / DUMU GAL-DUG-GA / ... ? DINGIR-NIN-GIR-SU",
    "303": "GAL-KA-NI / US-KU-MAH / DINGIR-BA-U / DUMU AL-LA",
    "306": "UR-DINGIR-DA-MU / NU-BANDA-GUD / DUMU UŠ ...",
    "307": "SU-DINGIR-LIG / NIN-DINGIR-BA-U / DUMU AB(?) ...",
}


def label(reference):
    if reference.startswith("164-"):
        return "164" + str(int(reference[4:])).translate(SUPERSCRIPTS)
    return reference.lstrip("0")


@lru_cache(maxsize=1)
def edition():
    with Path(__file__).with_suffix(".tsv").open(encoding="utf-8") as file:
        catalogue = {r["reference"]: r for r in csv.DictReader(file, delimiter="\t")}
    copies = defaultdict(list)
    with Path(__file__).with_name("literature_tut_copies.tsv").open(encoding="utf-8") as file:
        for record in csv.DictReader(file, delimiter="\t"):
            copies[record["reference"]].append(record)
    if catalogue.keys() != copies.keys():
        raise ValueError("TUT register and copies cover different items")
    return catalogue, dict(copies)


def matches(artifact, vath):
    # TUT 120 records the Berlin identifier in CDLI accession_no. The
    # compound inventory for 306 adds a-b for tablet and case.
    inventories = (artifact.get("museum_no") or "", artifact.get("accession_no") or "")
    return any(re.search(rf"\bVAT 0*{vath}(?:a-b)?(?=$|[; ])", v) for v in inventories)


def catalogue_row(artifact, ref, item, plates):
    inventory = item["vath"]
    details = {"section": "entry", "scope": "catalogue_entry", "printed_page": item["printed_page"],
               "printed_item": label(ref), "printed_inventory": "V.A.Th. " + inventory,
               "description": item["description"], "hand_copy_pages": [int(r["printed_page"]) for r in plates]}
    for field in ("listed_pages", "dating_column"):
        if item[field]:
            details[field] = item[field]
    issues = []
    basis = "Reisner’s numbered entry and corresponding V.A.Th. inventory"
    if not matches(artifact, inventory):
        basis = "Numbered register entry with a conflicting inventory"
        issues.append({"kind": "inventory_conflict",
                       "detail": f"The contents give V.A.Th. {inventory}. The hand copy gives {plates[0]['vath']}."})
    if ref in ("032", "193"):
        issues.append({"kind": "page_conflict",
                       "detail": "The page given in the contents differs from the numbered hand copy."})
    if ref == "124":
        details["printed_dimensions"] = "88 × 14,2 cm"
        issues.append({"kind": "unexpected_dimensions",
                       "detail": "Possible misprint. The register prints 88 with no decimal comma, unlike 8,8 "
                                 "for no. 122 on the same page. Both faces of V.A.Th. 2270 on p. 84 are drawn "
                                 "wider than tall, consistent with an omitted comma. No measurement is inferred."})
    if ref == "263":
        issues.append({"kind": "unexpected_date",
                       "detail": "The date column reads Bur-Sin 52. This anomalous year is retained as printed."})
    status = "candidate" if issues else "asserted"
    row = archive_locator(artifact, TUT, ref, "", int(item["scan_index"]), details, basis, status, issues)
    row["object"] = {k: item[k] for k in ("colour", "dimensions") if item[k]}
    return row


def copy_row(artifact, ref, plate):
    page = int(plate["printed_page"])
    inventory = plate["vath"]
    caption = {"label": label(plate["printed_number"]), "printed_inventory": "V.A.Th. " + inventory}
    if faces := [FACES[c] for c in plate["views"] if c in FACES]:
        caption["faces"] = faces
    if "s" in plate["views"]:
        caption["seal_copy"] = True
    if ref == "306":
        caption["components"] = ["2589 A", "2589 B"]
    details = {"section": "hand_copy_page", "illustration": "hand_copy", "scope": "historical",
               "printed_page": page, "captions": [caption]}
    if note := NOTES.get((page, ref)):
        details["historical_note"] = note
    if ref in SEALS:
        details["seal_reading"] = SEALS[ref]
    correction = ERRATA.get(ref)
    basis = "Numbered hand copy and corresponding V.A.Th. inventory"
    if correction and page in correction["corrected_pages"]:
        details["erratum"] = {"scan_index": 79, **correction}
        if correction["field"] == "V.A.Th.":
            inventory = correction["corrected"]
        basis = "Numbered hand copy with the correction printed in the preliminary errata"
    issues = []
    if not matches(artifact, inventory):
        basis = "Numbered hand copy with a conflicting inventory"
        issues.append({"kind": "inventory_conflict",
                       "detail": f"The hand copy gives V.A.Th. {inventory}, which differs from the CDLI inventory."})
    status = "candidate" if issues else "asserted"
    return archive_locator(artifact, TUT, ref, "", int(plate["scan_index"]), details, basis, status, issues)


def preface(artifact, ref):
    details = {"section": "preface", "scope": "historical", "attribution_scope": "volume",
               "signed_by": "Friedrich Delitzsch", "signed": "Berlin, April 1901",
               "historical_note": "The texts were copied from the originals and printed in 1897. The word and name indexes were completed in manuscript in 1898."}
    issue = {"kind": "group_attribution",
             "detail": "The preface addresses the collection together and gives no individual acquisition date."}
    row = archive_locator(artifact, TUT, ref, "", 8, details,
                          "The preface records the gift of the published collection", "candidate", [issue])
    row["object"] = {"acquisition": "Gift of James Simon to the Royal Museums in Berlin, according to Delitzsch."}
    return row


# The printed number or column is on the previous page, the locus continues
# at the head of the new one. Other continuing entries repeat the number.
SPLIT_LOCI = {
    (17, "111.xii12+21"), (19, "124.x1"), (21, "140.iii20"),
    (22, "132.r14+19"), (27, "123.ii6"), (28, "128.vi24+vii13+viii2"),
    (34, "102.r2+14"), (40, "016.vii26"), (42, "132.f13"),
}


def index_items(number):
    """Resolve bounded integral ranges without interpolating alphabetic suffixes."""
    if "–" not in number:
        return (number,)
    if number == "164-01–164-06":
        return tuple(f"164-{suffix:02}" for suffix in range(1, 7))
    if re.fullmatch(r"[0-9]{3}–[0-9]{3}", number):
        first, last = map(int, number.split("–"))
        if 1 <= first < last <= 310 and not first <= 164 <= last:
            return tuple(f"{item:03}" for item in range(first, last + 1))
    raise ValueError(f"Unexpected Reisner item range {number}")


@lru_cache(maxsize=1)
def indexes():
    """Keep the historical classification and loci. Skip unnumbered references."""
    valid = edition()[0]
    grouped = defaultdict(dict)
    with Path(__file__).with_name("literature_tut_index.tsv").open(encoding="utf-8") as file:
        for record in csv.DictReader(file, delimiter="\t"):
            page = int(record["page"])
            for token in record["citations"].split():
                numbers, locus = token.split(".", 1)
                entry = {"heading": record["heading"], "index": record["index"], "locus": locus}
                if record["heading_begins_page"]:
                    entry["heading_begins_page"] = int(record["heading_begins_page"])
                    if (page, token) in SPLIT_LOCI:
                        entry["reference_begins_page"] = page - 1
                refs = index_items(numbers)
                if len(refs) > 1:
                    entry["printed_item_range"] = label(refs[0]) + "–" + label(refs[-1])
                    entry["status"] = "candidate"
                for ref in refs:
                    if ref not in valid:
                        # Unqualified 164, 179 and other unmatched references stay in the table.
                        continue
                    entries = grouped[ref].setdefault(page, [])
                    if entry not in entries:
                        entries.append(entry)
    return dict(grouped)


def index_row(artifact, ref, page, entries):
    sections = {"place_names": "place_name_index", "male_names": "personal_name_index",
                "female_names": "personal_name_index", "words": "word_index"}
    kinds = {sections[entry["index"]] for entry in entries}
    details = {"section": kinds.pop() if len(kinds) == 1 else "index", "scope": "historical",
               "printed_page": page, "printed_item": label(ref), "entries": entries}
    issues = []
    if any(re.search(r"[?!]", entry["locus"]) or "?" in entry["heading"] for entry in entries):
        issues.append({"kind": "index_uncertainty",
                       "detail": "At least one historical headword or cited locus is doubtful."})
    basis = "Explicit item number in Reisner’s historical index"
    if all("printed_item_range" in entry for entry in entries):
        issues.append({"kind": "group_attribution",
                       "detail": "The historical word index cites a range of items together."})
        basis = "Number within a printed range in Reisner’s word index"
    status = "candidate" if issues else "asserted"
    return archive_locator(artifact, TUT, ref, "", page + 21, details, basis, status, issues)


def tut_rows(artifact):
    catalogue, copies = edition()
    for citation in artifact["publications"]:
        if citation["publication_id"] != TUT:
            continue
        ref = citation.get("exact_reference")
        if ref not in catalogue:
            continue
        yield catalogue_row(artifact, ref, catalogue[ref], copies[ref])
        for plate in copies[ref]:
            yield copy_row(artifact, ref, plate)
        if ref in ERRATA:
            details = {"section": "errata", "scope": "historical", "printed_page": 58, **ERRATA[ref]}
            yield archive_locator(artifact, TUT, ref, "", 79, details,
                                  "Printed correction to the indicated hand copy", "asserted")
        yield preface(artifact, ref)
        for page, entries in indexes().get(ref, {}).items():
            yield index_row(artifact, ref, page, entries)
