"""British Museum Cuneiform Texts. Plate captions and preface concordances."""
from collections import defaultdict
import csv
from functools import lru_cache
from pathlib import Path
import re

from literature_review import CT, ETANA_TERMS, ct_url


CT_I, CT_III, CT_V, CT_VII, CT_IX, CT_X = 15873, 15906, 15952, 15969, 16045, 16084
PREFACE_DATES = {CT_I: "1896-09-30", CT_III: "1898-01-05", CT_V: "1898-01-05",
                 CT_VII: "1899-03-29", CT_IX: "1900-10-10", CT_X: "1900-10-10"}
FACES = {"f": "obverse", "r": "reverse", "l": "left edge", "e": "edge", "s": "side", "L": "left side"}
REFERENCE = re.compile(r"(?:pl\. )?(\d+)(?:-(\d+))?, (BM \d+|1896-03-30, 25)")


def read_table(suffix):
    with Path(__file__).with_name("literature_ct" + suffix + ".tsv").open(encoding="utf-8") as file:
        yield from csv.DictReader(file, delimiter="\t")


@lru_cache(maxsize=1)
def concordance():
    copies = defaultdict(list)
    starts = {}
    prefaces = {}
    for row in read_table(""):
        number = int(row["publication_id"])
        key = (number, row["printed_identifier"])
        plate = int(row["printed_plate"])
        if not 1 <= plate <= 50 or set(row["views"]) - FACES.keys():
            raise ValueError(f"Unrecognized CT caption {row}")
        if not copies[key] and number == CT_I:
            # Part I has one registration per plate and no museum numbers.
            if plate in starts:
                raise ValueError(f"Repeated CT I start plate {plate}")
            starts[plate] = key[1]
        if copies[key] and int(copies[key][-1]["printed_plate"]) + 1 != plate:
            raise ValueError(f"Check sequence of CT plates {key}")
        copies[key].append(row)
    for row in read_table("_prefaces"):
        key = (int(row["publication_id"]), row["printed_identifier"])
        if key in prefaces:
            raise ValueError(f"Double preface association {key}")
        prefaces[key] = row
    if set(copies) - set(prefaces) != {(CT_X, "14335")} or set(prefaces) - set(copies) != {(CT_X, "14355")}:
        raise ValueError("Check differences between CT plates and prefatory lists")
    return dict(copies), starts, prefaces


def ct_plate(number, reference):
    """Raw opening-page pointer for inspection. Use ct_rows for cross-checks."""
    match = REFERENCE.fullmatch(reference)
    if number not in CT or not match:
        return None
    start, end = int(match[1]), int(match[2] or match[1])
    if not 1 <= start <= end <= 50:
        return None
    pdf, part, offset = CT[number]
    url = f"{ct_url(number)}#page={start + offset}"
    details = {"scan_id": pdf, "part": part, "printed_plate": start, "pdf_page": start + offset}
    if start != end:
        details["last_printed_plate"] = end
    return url, details


def registration(accession):
    match = re.fullmatch(r"18(\d\d)-(\d\d)-(\d\d),\s*(\d+)", (accession or "").strip())
    if match:
        return f"{match[1]}-{int(match[2])}-{int(match[3])},{int(match[4])}"


def identify(artifact, number, reference):
    copies, starts, _ = concordance()
    match = REFERENCE.fullmatch(reference)
    if not match:
        return
    first, last = int(match[1]), int(match[2] or match[1])
    actual = (artifact.get("museum_no") or "").strip()
    issues = []
    if number == CT_I:
        key = starts.get(first)
        if not key:
            return
        if key == "96-3-30,25" and actual == "BM 021350" and registration(match[3]) == key:
            if key != registration(artifact.get("accession_no")):
                issues.append({"kind": "accession_conflict",
                               "detail": "Plate 44 and the preface give 96-3-30,25. CDLI gives 1896-03-30,0016. "
                                         "The two drawings agree in layout and damage with BM 21350 on CT X plate 9."})
        elif match[3] != actual or key != registration(artifact.get("accession_no")):
            return
    elif match[3] == actual and actual.startswith("BM "):
        key = str(int(actual[3:]))
    else:
        return
    plates = copies.get((number, key))
    if not plates or int(plates[0]["printed_plate"]) != first or not first <= last <= int(plates[-1]["printed_plate"]):
        return
    return key, plates, last, issues


def ct_record(artifact, number, reference, details, basis, issues, obj):
    pdf, part, _ = CT[number]
    details.update(scan_id=pdf, part=part, scope="historical")
    url = f"{ct_url(number)}#page={details['pdf_page']}"
    status = "candidate" if issues else "asserted"
    authors = "E. A. Wallis Budge" if details["section"] == "preface" else "L. W. King"
    resource = {"kind": "publication_scan", "url": url, "publication_id": number,
                "reference": reference, "status": status, "credit": "ETANA Core Texts",
                "authors": authors, "part": part, "pdf_page": details["pdf_page"],
                "year": PREFACE_DATES[number][:4], "rights_url": ETANA_TERMS}
    if "printed_plate" in details:
        resource["printed_plate"] = details["printed_plate"]
    row = {"source_id": f"P{artifact['id']:06d}", "source": "literature_pages",
           "publication_id": number, "reference": reference, "status": status, "basis": basis,
           "url": url, "resources": [resource], "details": details}
    if obj:
        row["object"] = obj
    if issues:
        row["issues"] = issues
    return row


def preface(artifact, number, reference, key, first, issues):
    preface_key = key
    basis = "Registration in the preface and on the plate" if number == CT_I else "BM number in the preface and on the plate"
    if (number, key) == (CT_X, "14335"):
        preface_key = "14355"
        issues = [*issues, {"kind": "inventory_conflict",
                            "detail": "The preface prints 14355, absent from the plates. Plate 43 gives 14335, "
                                      "absent from the preface. The date association is tentative."}]
        basis = "Possible misprint in the list of 49 baked clay tablets"
    entry = concordance()[2][number, preface_key]
    details = {"section": "preface", "pdf_page": int(entry["pdf_page"]), "preface_date": PREFACE_DATES[number],
               "printed_registration" if number == CT_I else "printed_inventory": preface_key}
    if entry["historical_dating"]:
        details["historical_dating"] = entry["historical_dating"]
    obj = {}
    if number == CT_III:
        if 11 <= first <= 20:
            details["paragraph"] = 6
            obj["size_class"] = "small tablet"
        elif key == "18958":
            details["paragraph"] = 7
        else:
            details["paragraph"] = 8
            obj["size_class"] = "large tablet"
    elif number == CT_V:
        obj["material"] = "clay"
    elif number == CT_X and first <= 12:
        details["paragraph"] = 7
        details["group_subject"] = "Fields or estates with measurements and statistics"
        obj.update(material="clay", shape="circular")
    elif number in (CT_VII, CT_IX, CT_X):
        details["paragraph"] = {CT_VII: 6, CT_IX: 7, CT_X: 8}[number]
        obj["material"] = "baked clay"
        if details["pdf_page"] == 4:
            details["group_description_url"] = ct_url(number) + "#page=3"
    return ct_record(artifact, number, reference, details, basis, issues, obj)


def ct_rows(artifact):
    for ref in artifact["publications"]:
        number = ref["publication_id"]
        reference = ref.get("exact_reference") or ""
        if number not in CT or not (hit := identify(artifact, number, reference)):
            continue
        key, copies, last, issues = hit
        first = int(copies[0]["printed_plate"])
        yield preface(artifact, number, reference, key, first, issues)
        for copy in copies:
            plate = int(copy["printed_plate"])
            caption = {"printed_registration" if number == CT_I else "printed_inventory": key}
            if copy["views"]:
                caption["faces"] = [FACES[c] for c in copy["views"]]
            if copy["columns"]:
                caption["columns"] = copy["columns"]
            details = {"section": "hand_copy_plate", "illustration": "hand_copy",
                       "printed_plate": plate, "pdf_page": plate + CT[number][2], "captions": [caption]}
            if number == CT_I:
                details["plate_basis"] = "Plate sequence in the scan, cross-checked against the registration"
            if copy["note"]:
                details["historical_note"] = copy["note"]
            basis = "Plate number and British Museum registration" if number == CT_I else "Plate and British Museum number"
            if plate > last:
                details["beyond_cited_range"] = True
                basis = "Continuation bearing the same British Museum number as the cited plate"
            obj = {}
            if number == CT_I and plate == first and plate >= 8:
                obj["shape"] = "circular as drawn"
            yield ct_record(artifact, number, reference, details, basis, issues, obj)
