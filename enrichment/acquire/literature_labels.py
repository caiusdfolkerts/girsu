"""Printed labels transcribed from the scans. See literature.md for scope and checks."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
from typing import NamedTuple

from american_catalogues import COLUMBIA
from literature_review import ITT_II_FIRST, SCANS, scan_credit


BASE = Path(__file__).parent
ITT2, ITT3, TCTI1, TCTI2, RTC = 17906, 18242, 1648545, 39298, 1648732
VIROLLEAUD = 1649743
REVIEWED = {ITT2, ITT3, RTC, VIROLLEAUD, 17696, 30383, 37507, 43123, 57991}
PLATES = {"hand_copy", "seal_photo", "appendix_plate", "photo"}
ILLUSTRATIONS = PLATES | {"hand_copy_page", "frontispiece"}
ROMAN = ("I", "II", "III", "IV")
FACE_LABELS = {"f": "obverse", "r": "reverse"}
TCTI2_URL = ("https://isdistribution.com/work/tablettes-cuneiformes-de-tello-au-musee-distanbul-"
             "datant-de-lepoque-de-la-iiie-dynastie-dur-ii-itt-ii-1-2544-2819-3158-4342-4708-4713/")
RTC_CONCORDANCE = {"731": "401", "733": "295", "734": "307", "748": "290", "751": "291", "759": "289"}

# Chiera, Translation of Specimen Texts, pp. 3–13. A translation can be partial.
# Each tuple lists pages with translation only, both, and annotations only.
CHIERA = {
    "30": ((3,), (4,), (5,)),
    "21": ((), (6,), (7,)),
    "12": ((8,), (), (9,)),
    "17": ((9, 10), (11,), ()),
    "28": ((11,), (12,), ()),
    "29": ((12,), (13,), ()),
}

# Chiera, notes to no. 30. Each value records the actual wording of the
# reference in abbreviated form and the lines of Chiera's text annotated.
# The list on p. 4 includes an unnumbered paragraph. On p. 5 the note
# to line 15 actually prints 3593, so we do not assign that line to 3503.
CHIERA_COMPARISONS = {
    (42566, "173"): ("VA Th 2422 = Tempelurkunden 173", {4: [], 5: [16, 23, 27]}),
    (ITT2, "970"): ("In II 970", {4: [11], 5: [11, 15, 18, 20]}),
    (ITT2, "3503"): ("In II 3503", {4: [11], 5: [18]}),
    (17304, "HLC 096 (pl. 092)"): ("HLC pl. 92 no. 96", {4: [], 5: [12]}),
    (17304, "HLC 175 (pl. 104)"): ("HLC pl. 104 no. 175", {4: [], 5: [11, 15, 18, 22]}),
    (17304, "HLC 268 (pl. 124)"): ("HLC pl. 124 no. 268", {4: [], 5: [14, 15]}),
    (43123, "041"): ("Nies, Ur Dynasty Tablets 41", {4: [], 5: [11]}),
    (15969, "pl. 47, BM 017775"): ("CT VII 47, 17775", {4: []}),
    (ITT2, "790"): ("In II 790", {5: [11]}),
    (ITT3, "5338"): ("In III 5338", {5: [21]}),
    (42566, "146"): ("Tempelurkunden 146 II 15", {5: [11]}),
    (42566, "002"): ("Tempelurkunden 2 III 7", {5: [11]}),
    (42566, "149"): ("Tempelurkunden 149 rev.", {5: [11]}),
    (42566, "121"): ("Tempelurkunden 121 III 17, VI 13", {5: [22]}),
}

# The concordances in these BDTNS records cite the same two editions
# explicitly. Other CDLI records also cite the number in the linked scan.
# This permits checking the printed page, without combining P-numbers.
SECONDARY = {
    124753: (167287, "p. 99 152", 8213, "096", "001631", "P100935"),
    133727: (40641, "213b", VIROLLEAUD, "37", "015581", "P107537"),
    133763: (40641, "247", ITT3, "6549", "002879", "P111357"),
}


def secondary_reference(artifact):
    pair = SECONDARY.get(artifact["id"])
    if pair:
        via, ref, number, item, bdtns, other = pair
        refs = {(r["publication_id"], r.get("exact_reference")) for r in artifact["publications"]}
        if (via, ref) in refs and (number, item) not in refs:
            return number, item, {
                "via_publication_id": via, "via_reference": ref, "bdtns_number": bdtns,
                "concordance_url": f"https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS={bdtns}",
                "also_cited_by": other,
            }


def secondary_issue(via):
    return {"kind": "shared_reference",
            "detail": f"{via['also_cited_by']} also cites this printed item. The records remain separate."}


class Label(NamedTuple):
    part: str
    index: int
    section: str
    printed: str
    label: str
    heading: str = ""
    faces: tuple = ()
    note: str = ""
    candidate: bool = False
    printed_inventory: str = ""


def inventory_page(number):
    if 617 <= number <= 1038:
        return next(index for first, index in reversed(ITT_II_FIRST) if first <= number)
    raise ValueError(f"Outside the ITT II/1 catalogue: {number}")


def itt_tokens(raw):
    """Distinguish indexed subentries and explicit ranges. Keep all punctuation."""
    label, _, sides = raw.partition("=")
    if sides not in ("", "f", "r", "fr"):
        raise ValueError(raw)
    faces = tuple(FACE_LABELS[c] for c in sides)
    if interval := re.fullmatch(r"(\d+)-(\d+)", label):
        first, last = map(int, interval.groups())
        if not first < last <= first + 110:
            raise ValueError(raw)
        numbers = range(first, last + 1)
    else:
        item = re.fullmatch(r"(\d+)(?:[abB]|-[IV]+)?", label.strip("()[]"))
        if not item:
            raise ValueError(raw)
        numbers = [int(item[1])]
    for n in numbers:
        yield str(n), label, faces


def itt_labels():
    for n in range(617, 1039):
        idx = inventory_page(n)
        yield ITT2, str(n), Label("II/1", idx, "entry", str(idx - 9), str(n))
    with (BASE / "literature_itt.tsv").open(encoding="utf-8") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            part, section = row["part"], row["section"]
            pub = ITT3 if part == "III/2" else ITT2
            idx, printed = int(row["scan_index"]), row["printed"]
            if section == "hand_copy":
                expected = (8 if pub == ITT3 else 82) + 2 * int(printed)
            elif section == "seal_photo":
                expected = (174 if pub == ITT3 else 78) + 2 * ROMAN.index(printed)
            elif section == "appendix_plate":
                expected = 80
            elif section == "appendix":
                expected = 64
            else:
                expected = int(printed) + 9
            if idx != expected:
                raise ValueError(row)
            for raw in row["labels"].split():
                for n, label, faces in itt_tokens(raw):
                    # 3912 denotes different records in ITT and TCTI. Only the
                    # directly labelled ITT photograph is useful here.
                    if n == "3912" and section == "preface":
                        continue
                    yield pub, n, Label(part, idx, section, printed, label, row["heading"], faces)


def normalized(value):
    match = re.fullmatch(r"(\d+)([a-zA-Z]?)", value)
    if match:
        return str(int(match[1])) + match[2].lower()
    return None


def virolleaud_labels():
    # This scan repeats some gatherings. The table preserves a separately
    # checked sequence of facing pages for each item. Indices are PDF pages.
    with (BASE / "literature_virolleaud.tsv").open(encoding="utf-8") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            ref, label = row["number"], row["label"]
            first, last, pdf = map(int, (row["printed_first"], row["printed_last"], row["pdf_first"]))
            if first % 2 or not last % 2 or last <= first or not 20 <= pdf <= 264:
                raise ValueError(row)
            for page in range(first, last + 1):
                section = "translation" if page % 2 else "transcription"
                yield ref, Label("", pdf + page - first, section, str(page), label)
            if ref in ("32", "39", "41", "49"):
                yield ref, Label("", 12, "frontispiece", "", label)


def reviewed_labels():
    found = defaultdict(list)
    found[57991, "1426"].append(Label("I", 36, "entry", "27", "1426"))
    for ref, groups in CHIERA.items():
        for section, pages in zip(("translation", "translation_and_notes", "notes"), groups):
            for page in pages:
                found[37507, ref].append(Label("", page + 9, section, str(page), ref))
    for ref, mark in virolleaud_labels():
        found[VIROLLEAUD, ref].append(mark)
    for pub, n, mark in itt_labels():
        found[pub, n].append(mark)
    with (BASE / "literature_rtc.tsv").open(encoding="utf-8") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            index, section, label = int(row["scan_index"]), row["section"], row["label"]
            if section == "hand_copy_page" and index != 2 * int(row["printed"]) + 22:
                raise ValueError(row)
            # The index has two [273] entries. Only the AO 3336 entry agrees
            # with no. 273. AO 3738 appears at no. 293 in the hand copies.
            if row["reference"] != label and section == "inventory_index" and row["inventory"] != "AO 3738":
                raise ValueError(row)
            faces = tuple(FACE_LABELS[c] for c in row["faces"])
            found[RTC, row["reference"]].append(Label(
                "", index, section, row["printed"], label, faces=faces,
                note=row["historical_context"], printed_inventory=row["inventory"]))
    for no, (page, *_) in COLUMBIA.items():
        found[30383, str(no)].append(Label("", page + 15, "entry", str(page), str(no)))
    with (BASE / "literature_plates.tsv").open(encoding="utf-8") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            pub, label, part = int(row["publication_id"]), row["reference"], row["part"]
            key = normalized(label)
            if pub == 17696 and label in ("155A", "156A", "157A"):
                # Separate labels for inner tablets. The base label denotes the case.
                key = label[:-1]
            if pub == 37507 and int(row["scan_index"]) != int(row["plate"]) + 51:
                raise ValueError(row)
            faces = tuple(filter(None, row["faces"].split("|")))
            if (not key or row["kind"] not in PLATES or row["status"] not in ("asserted", "candidate")
                    or any(f not in ("obverse", "reverse", "edge", "left edge", "right edge",
                                     "upper edge", "lower edge") for f in faces)):
                raise ValueError(row)
            found[pub, key].append(Label(part, int(row["scan_index"]), row["kind"], row["plate"],
                                         label, faces=faces, note=row["note"],
                                         candidate=row["status"] == "candidate"))
    return found


def references(artifact):
    """Yield the actual scan's publication, its reference and any intermediary."""
    links = {(p["publication_id"], p.get("exact_reference") or "") for p in artifact["publications"]}
    museum = artifact.get("museum_no")
    direct_itt2 = any(num == ITT2 and ref[:1].isdigit() for num, ref in links)
    for num, ref in sorted(links):
        if num in REVIEWED and ref:
            yield num, ref, {}
        elif num == TCTI2 and not direct_itt2 and ref.isdigit():
            n = int(ref)
            if ((2544 <= n <= 2819 or 3158 <= n <= 4342 or 4708 <= n <= 4713)
                    and n != 3912 and museum == f"Ist L {n:05d}"):
                yield ITT2, str(n), {"via_publication_id": num, "via_reference": ref,
                                     "museum_no": museum, "concordance_url": TCTI2_URL}
    if not direct_itt2 and (TCTI1, "733") in links and (RTC, "295") in links and museum == "Ist L 00733":
        yield ITT2, "733", {"via_publication_id": TCTI1, "via_reference": "733", "museum_no": museum,
                            "concordance_url": "https://archive.org/details/p1inventairedestab02consuoft/page/n10/mode/1up"}
    if (ITT3, "6518") in links and (ITT3, "6543") not in links and museum == "Ist L 06518 + Ist L 06543":
        yield ITT3, "6543", {"via_publication_id": ITT3, "via_reference": "6518", "museum_no": museum}
    if (pair := secondary_reference(artifact)) and pair[0] in REVIEWED:
        yield pair


def reference_parts(number, reference):
    if number in (ITT2, ITT3):
        if re.fullmatch(r"\d+(?: \+ (?:\d+|\?))?", reference):
            return [str(int(s)) for s in re.findall(r"\d+", reference)]
    elif number == 30383 and re.fullmatch(r"\d+(?: & \d+)?", reference):
        return [str(int(s)) for s in reference.split(" & ")]
    elif number == RTC and reference == "418-419":
        return ["418", "419"]
    elif number == VIROLLEAUD and reference == "18 (col. 2)":
        return ["18"]
    elif key := normalized(reference):
        return [key]
    return []


def preface(label):
    """Historical context of the explicit lists and limited ranges, as printed."""
    ref = label.label
    if label.printed == "1":
        if ref in RTC_CONCORDANCE:
            return {"cross_reference": {"publication_id": RTC, "reference": RTC_CONCORDANCE[ref]}}
        if ref == "793":
            return {"cross_reference": {"publication_id": 1648843, "reference": "p. 186"}}
        if label.heading.endswith("n. 3"):
            return {"historical_note": "Reported destroyed by humidity."}
        if label.heading.endswith("n. 4"):
            return {"historical_note": "Reported missing at inventory."}
        return {"historical_note": "Reported handed to Heuzey for the Louvre under an order dated 21 July 1896."}
    if ref == "3447":
        return {"historical_note": "Envelope fragment."}
    if ref == "3478-3481":
        return {"historical_note": "Triangular bullae."}
    if label.heading == "Avant-propos":
        return {"historical_note": "Double tablets."}
    if ref == "2814":
        return {"historical_note": "Described as written in Akkadian script."}
    return {"historical_note": "Listed in connection with seal impressions."}


def qualifications(artifact, number, reference, marks, details):
    """Only make an uncertainty local to the relevant page or illustration."""
    section = marks[0].section
    issues = []
    uncertain = any(mark.candidate for mark in marks)
    if number == ITT2:
        if section == "entry" and reference in {"814", "816", "818", "906"}:
            plate = "pl. 16" if reference == "906" else "pl. 29"
            if any(ref["publication_id"] == number and ref.get("exact_reference") == plate
                   for ref in artifact["publications"]):
                details["conflicting_reference"] = plate
                issues.append({"kind": "plate_reference_conflict",
                               "detail": f"CDLI also cites {plate}. That plate does not illustrate no. {reference}."})
        if reference == "761":
            uncertain = True
            issues.append({"kind": "identity_conflict",
                           "detail": "CDLI quotes TCTI 1 p. 90 on a tablet found in place of ITT II/1 no. 761."})
        if section.startswith("appendix"):
            uncertain = True
            issues.append({"kind": "number_reuse", "detail": (
                "The II/2 appendix for 1895 reuses numbers from II/1 for 1894. "
                "The two entries may refer to different objects.")})
        if reference == "3912":
            uncertain = True
            issues.append({"kind": "number_reuse",
                           "detail": "CDLI distinguishes the object illustrated as 3912 (Ist L 03912bis) from Ist L 03912."})
        if section == "seal_photo" and reference in ("3936", "4339"):
            uncertain = True
            issues.append({"kind": "caption_conflict", "detail": (
                "Photographs labelled 3936 and 4339. The caption below the plate instead lists 4331 and 3939.")})
        if section == "preface":
            details.update(preface(marks[0]))
            if "-" in marks[0].label:
                details["scope"] = "group_reference"
                uncertain = True
    if number == ITT3 and reference == "5630":
        issues.append({"kind": "caption_conflict",
                       "detail": "Plate 32 labels the obverse 5630 and the adjacent reverse 5530. Only the obverse is linked."})
    if number == ITT3 and reference in ("5656", "6431"):
        details["historical_note"] = "Plate reports the reverse destroyed."
    if number in (ITT2, ITT3) and section == "hand_copy":
        if all(not mark.label.isdigit() for mark in marks):
            details["scope"] = "lettered_subentries"
            uncertain = True
        if reference.endswith(" + ?"):
            details["scope"] = "numbered_component"
            uncertain = True
    if number == 17696 and uncertain:
        issues.append({"kind": "accession_conflict", "detail": marks[0].note})
    if number == 30383 and uncertain:
        issues.append({"kind": "unlabelled_illustration", "detail": marks[0].note})
    if number == VIROLLEAUD:
        if reference == "09":
            uncertain = True
            issues.append({"kind": "number_reuse", "detail": (
                "Three CDLI records cite no. IX. The wording on p. 10 agrees with P133651. "
                "The other references to 09 remain uncertain.")})
        if reference == "18 (col. 2)":
            details["scope"] = "whole_entry"
        page = details.get("printed_page", 0)
        if page - page % 2 in (4, 6, 8, 12, 28, 50, 54, 56, 66):
            name = SCANS[VIROLLEAUD][0][0]
            details["erratum_url"] = f"https://archive.org/download/{name}/{name}.pdf#page=154"
            issues.append({"kind": "translation_alignment", "detail": (
                "Virolleaud’s erratum warns of misalignment between the transcription "
                "and French translation on these facing pages.")})
    if number == RTC and section == "introduction":
        details["scope"] = "historical_context"
        if marks[0].index == 16 and all(mark.label in ("322-377", "417-424", "415") for mark in marks):
            details["scope"] = "group_reference"
            uncertain = True
    if number == RTC and section in ("inventory_index", "hand_copy_page"):
        if reference in ("289", "326"):
            uncertain = True
            problem = ("RTC gives MIO 759. CDLI lists AO without a number and cites ITT 2 no. 759."
                       if reference == "289" else "RTC gives AO 3463 on both faces and in its index. CDLI lists AO 03163.")
            issues.append({"kind": "inventory_conflict", "detail": problem})
        if reference == "323" and section == "hand_copy_page":
            uncertain = True
            issues.append({"kind": "caption_conflict",
                           "detail": "The reverse appears to read AO 3160. The obverse and index give AO 3460."})
        if reference == "347" and section == "inventory_index":
            uncertain = True
            issues.append({"kind": "inventory_conflict",
                           "detail": "The index prints AO 2484. Both faces on p. 127 are labelled AO 3484."})
        if reference == "293" and section == "inventory_index":
            uncertain = True
            issues.append({"kind": "index_conflict",
                           "detail": "The index gives [273] for AO 3738. The hand copies on p. 112 give [293]."})
    return uncertain, issues


def archive_locator(artifact, number, reference, part, index, details, basis, status, issues=()):
    name = next(name for name, label in SCANS[number] if label == part)
    if number == VIROLLEAUD:
        url = f"https://archive.org/download/{name}/{name}.pdf#page={index}"
        details.update(pdf_page=index, scan_id=name)
    else:
        url = f"https://archive.org/details/{name}/page/n{index}/mode/1up"
        details.update(scan_index=index, scan_id=name)
    if part:
        details["part"] = part
    credit = {37507: "University of California Libraries", 1649743: "Harvard University, digitized by Google"}.get(
        number, "Robarts Library, University of Toronto")
    resource = {"kind": "publication_scan", "url": url, "publication_id": number,
                "reference": reference, "status": status, "credit": credit, **scan_credit(number, part)}
    for key in ("part", "printed_plate", "printed_page", "illustration"):
        if key in details:
            resource[key] = details[key]
    if len(details.get("captions", [])) == 1 and (faces := details["captions"][0].get("faces")):
        if len(faces) == 1:
            resource["face"] = faces[0]
        else:
            resource["faces"] = faces
    result = {"source_id": f"P{artifact['id']:06d}", "source": "literature_pages",
              "publication_id": number, "reference": reference, "status": status,
              "basis": basis, "url": url, "resources": [resource], "details": details}
    if issues:
        result["issues"] = issues
    return result


def comparisons(artifact):
    """Comparative references locate remarks only, never editions of the cited object."""
    links = {(p["publication_id"], p.get("exact_reference")) for p in artifact["publications"]}
    for (number, reference), (citation, notes) in CHIERA_COMPARISONS.items():
        if (number, reference) not in links:
            continue
        for page, lines in notes.items():
            details = {"section": "annotations", "scope": "comparative_reference",
                       "printed_page": page, "cited_as": citation, "via_publication_id": number,
                       "via_reference": reference, "annotated_item": "30"}
            if lines:
                details["annotated_lines"] = lines
            yield archive_locator(artifact, 37507, f"p. {page}, annotations to no. 30", "", page + 9,
                                  details, "Explicit comparison in Chiera’s annotations to no. 30", "candidate")
    if (RTC, "399") in links:
        details = {"section": "annotations", "scope": "comparative_reference", "printed_page": 2,
                   "cited_as": "RTC 399, rev. III 33", "via_publication_id": RTC, "via_reference": "399"}
        yield archive_locator(artifact, ITT2, "p. 2 n. 2 (RTC 399, rev. III 33)", "II/1", 11, details,
                              "Explicit reference to the name in RTC 399 in Genouillac’s note", "candidate")


def reviewed_rows(artifact, found):
    yield from comparisons(artifact)
    for number, reference, via in references(artifact):
        hits = defaultdict(list)
        for key in reference_parts(number, reference):
            for mark in found.get((number, key), []):
                hits[mark.part, mark.index, mark.section, mark.printed].append(mark)
        for (part, idx, section, printed), marks in hits.items():
            details = {"section": section, **via}
            if printed:
                field = "printed_plate" if section in PLATES else "printed_page"
                details[field] = int(printed) if printed.isdigit() else printed
            if section in ILLUSTRATIONS:
                details["illustration"] = {"seal_photo": "seal_impression", "appendix_plate": "hand_copy",
                                           "hand_copy_page": "hand_copy", "frontispiece": "hand_copy"}.get(
                                               section, section)
                basis = "Manually checked illustration and item label"
                if number == 30383 and reference == "161":
                    basis = "Unnumbered illustration between 160 and 162, consistent with Lau p. 67"
            elif section == "continuation":
                basis = "Continuation of the ITT II/1 entry on the preceding page"
            elif section == "preface":
                basis = "Number or range explicitly cited in the ITT II/1 preface"
            elif section == "introduction":
                basis = "Number or range in Thureau-Dangin’s historical discussion"
            elif section == "inventory_index":
                basis = "Inventory number in Thureau-Dangin’s printed concordance"
            elif section.endswith("_index"):
                basis = "Reference in the printed ITT II/1 index"
            elif section == "appendix":
                basis = "Same number in the unpaginated ITT II/2 appendix"
            elif number == VIROLLEAUD:
                basis = "Virolleaud’s numbered transcription and facing French translation"
            elif section in ("translation", "translation_and_notes", "notes"):
                basis = "Manually checked text or annotation in Chiera’s Translation of Specimen Texts"
            else:
                basis = "Printed catalogue entry checked against the scan"
            if "bdtns_number" in via:
                basis += ". BDTNS gives this reference alongside the CDLI citation to TÉL."
            elif via:
                basis += {TCTI1: ". ITT II/1 p. 1 n. 2 equates 733 with RTC 295, also cited by CDLI",
                          TCTI2: ". TCTI 2 and the Istanbul inventory give the same number within the volume’s stated ITT range",
                          ITT3: ". The joined Istanbul inventory includes 6543 alongside 6518"}[via["via_publication_id"]]
            labels = []
            for mark, count in Counter(marks).items():
                item = {"label": mark.label}
                if number == 30383 and mark.candidate:
                    item = {"inferred_label": mark.label}
                if mark.heading:
                    item["heading"] = mark.heading
                if mark.printed_inventory:
                    item["printed_inventory"] = mark.printed_inventory
                if mark.faces:
                    item["faces"] = list(mark.faces)
                if mark.note:
                    item["note"] = mark.note
                if count > 1:
                    item["count"] = count
                labels.append(item)
            details["captions" if section in ILLUSTRATIONS else "entries"] = labels
            uncertain, issues = qualifications(artifact, number, reference, marks, details)
            if "bdtns_number" in via:
                issues.append(secondary_issue(via))
            status = "candidate" if via or uncertain else "asserted"
            yield archive_locator(artifact, number, reference, part, idx, details, basis, status, issues)
