"""Printed captions and page-level pointers to Barton's three Haverford volumes."""
import csv
import re
from collections import defaultdict
from pathlib import Path

from literature_labels import archive_locator
from literature_review import CT

HLC = 17304
FACES = {"f": "obverse", "r": "reverse", "l": "left edge", "e": "edge",
         "F": "envelope obverse", "R": "envelope reverse", "s": "seal"}
# On plate 102 a second "56" appears between 155 and 157. Register III p. 54
# assigns that plate to 156. The first 56 has its own illustration on plate 74.
REGISTER = {"183": (18, 1, 23), "276": (36, 1, 25), "125": (97, 2, 35)}
NOTES = {
    ("8", 55): "The copy notes an erasure before firing.",
    ("8", 56): "The copyist questions whether the wedge traces are intentional.",
    ("54", 24): "Fragments a–f. Both faces are labelled on fragment f.",
    ("65", 23): "The plate describes the seal as illegible on both faces.",
    ("311", 19): "Separate drawing of the seal rolled over the tablet.",
    ("320", 131): "A fragment of the case is illustrated separately.",
}
# Part III, unnumbered sheet n176, listed as plate 155 in the contents at n13.
# Each line gives corrected plate, HLC number and cited loci in printed order.
CORRECTIONS = """2 379 I.12 II.6 II.8 IV.5
5 37 III.9
6 257 I.11 II.14
8 396 II.1
12 52 II.10
14 36 I.3
15 45 seal
21 11 I.2
22 26 II.6 VII.8
23 29 II.2 II.4 II.15 III.16
24 29 V.22 VI.3 VII.17 VIII.13
25 66 IV.24
26 74 II.2 III.5
29 30 II.12 IV.11 V.2 V.2
30 246 I.4
30 345 II.7
31 91 VI.5
34 80 I.22 III.13
35 80 IX.13
40 20 III.6
41 60 IV.3
42 63 IV.1
46 253 III.15 III.16
53 6 I.4
53 10 II.18
55 8 III.13
66 28 IV.4 IV.3
67 32 IV.4
68 33 II.3
74 56 II.10
85 87 II.19
88 92 IV.15 V.4
89 92 VII.14 VII.19 X.2 XI.5 XI.6 X.19
92 98 II.3
93 99 I.3
94 105 II.1
95 112 I.2"""
ERRATA = {"220": (10, "reverse line 3"), "144": (10, "reverse line 3"),
          "193": (11, "reverse line 7"), "18": (16, "IV.9")}
EARLIER_CORRECTIONS = """9 18 I.1 II.12 III.19 IV.7 IV.3 IV.10 IV.16 IV.18 V.10 V.14 VI.12 VI.18 VI.18 VI.18 VI.22 VI.23
10 309 reverse.3
10 171 7
10 158 reverse.4
11 152 reverse.2
13 184 1
15 41 8
16 24 I.7 I.13 II.2 II.8 II.12 III.7 III.13 IV.15 V.3 V.16 III.2 VI.3 VI.3 VI.5 VI.13
17 100 reverse.1 reverse.3 reverse.9 reverse.11
18 183 2
19 305 3
19 311 5
20 380 reverse.15
49 188 3"""


def _notes(found):
    with Path(__file__).with_name("literature_hlc_notes.tsv").open(encoding="utf-8") as file:
        for record in csv.DictReader(file, delimiter="\t"):
            part = record["part"]
            pub = int(record["via_publication_id"] or HLC)
            page = int(record["page"]) if record["page"].isdigit() else None
            index = page + {"1": 9, "2": 3, "3": 5}[part] if page else 10
            section = record["section"]
            for number in record["numbers"].split():
                key = number if pub == HLC else (pub, number)
                details = found[key].setdefault((part, index), {"section": section, "scope": "historical",
                                                               "annotations": []})
                if page:
                    details["printed_page"] = page
                if section == "translation":
                    details.update(translation_language="English", contents=["transliteration", "translation"])
                details["annotations"].append(record["note"])


def _comparative(artifact, ref, found):
    pub = ref["publication_id"]
    reference = ref.get("exact_reference") or ""
    if pub in CT and (match := re.search(r", BM (\d+)$", reference)):
        number = match[1].lstrip("0")
    elif pub in (1648732, 30383, 42566) and reference.isdigit():
        number = reference.lstrip("0")
    else:
        return
    title = {1648732: "RTC", 30383: "Lau", 42566: "Reisner"}.get(pub)
    cited = f"{title} {number}" if title else f"CT {CT[pub][1]} {number}"
    for (part, index), raw in found.get((pub, number), {}).items():
        details = dict(raw, scope="comparative_reference", via_publication_id=pub, via_reference=reference,
                       cited_as=cited)
        locator = f"Part {part}, p. {details['printed_page']} ({cited})"
        yield archive_locator(artifact, HLC, locator, part, index, details,
                              "Barton cites the same publication and item in a comparison or note", "candidate")


def _name_index(found):
    """Part III index entries are pointers, not independent readings or identities."""
    captions = {}
    for number, rows in found.items():
        for (part, index), details in rows.items():
            if details.get("illustration") != "hand_copy":
                continue
            plate = details["printed_plate"]
            captions[part, plate, number] = number
            for entry in details["captions"]:
                if "component" in entry:
                    captions[part, plate, entry["label"]] = number
    for label in ("299", "299+", "357"):
        captions["3", 135, label] = "299+357"
    with Path(__file__).with_name("literature_hlc_index.tsv").open(encoding="utf-8") as file:
        for record in csv.DictReader(file, delimiter="\t"):
            page = int(record["page"])
            section = "place_name_index" if page == 53 else "personal_name_index"
            for token in record["citations"].split():
                part, plate, item, locus = token.split(".")
                key = part.rstrip("?"), int(plate), item
                if key not in captions:
                    # Preserve printed disagreements in the input table only.
                    continue
                number = captions[key]
                details = found[number].setdefault(("3", page + 5), {
                    "section": section, "printed_page": page, "scope": "historical", "entries": []})
                entry = {"heading": record["heading"], "part": key[0], "plate": key[1],
                         "item": item, "locus": locus}
                if part.endswith("?"):
                    entry["part_from_plate"] = True
                if entry not in details["entries"]:
                    details["entries"].append(entry)


def hlc_entries():
    """Group caption components and multiple references to one scan page."""
    found = defaultdict(dict)
    with Path(__file__).with_suffix(".tsv").open(encoding="utf-8") as file:
        for record in csv.DictReader(file, delimiter="\t"):
            part = record["part"]
            key = part, int(record["scan_index"])
            value = record["printed_plate"]
            plate = int(value) if value.isdigit() else value
            kind = "hand_copy" if isinstance(plate, int) else "photo"
            for token in record["labels"].split():
                match = re.fullmatch(r"(\d+\+\d+|\d+|Gould)([ab]?)([frleFRs]*)", token)
                label, component, codes = match.groups()
                number = "156" if (plate, label) == (102, "56") else label
                caption = {"label": "Tablet of Dr. Gould" if label == "Gould" else label + component}
                if number != label:
                    caption["inferred_label"] = number
                if codes:
                    caption["faces"] = [FACES[c] for c in codes]
                if note := NOTES.get((number, plate)):
                    caption["note"] = note
                if component:
                    caption["component"] = {"a": "tablet", "b": "case"}[component]
                details = found[number].setdefault(key, {"section": "plate", "printed_plate": plate,
                                                         "illustration": kind, "captions": []})
                details["captions"].append(caption)
    for key, text, page in [(("2", 31), EARLIER_CORRECTIONS, {"printed_page": 28}),
                            (("3", 176), CORRECTIONS, {"plate_from_contents": 155})]:
        for line in text.splitlines():
            p, number, *loci = line.split()
            details = found[number].setdefault(key, {"section": "corrections", "corrections": [], **page})
            details["corrections"].append({"number": number, "corrected_plate": int(p), "loci": loci})
    for number, (page, locus) in ERRATA.items():
        found[number]["1", 12] = {"section": "errata", "number": number, "corrected_page": page,
                                  "locus": locus}
    _name_index(found)
    _notes(found)
    return found


def hlc_rows(artifact, found):
    for ref in artifact["publications"]:
        if ref["publication_id"] != HLC:
            yield from _comparative(artifact, ref, found)
            continue
        reference = ref.get("exact_reference") or ""
        m = re.fullmatch(r"HLC\s+(.+?) \(pl\.\s*(\d{1,3}(?: [&+] \d{1,3})?)\)", reference)
        if not m:
            continue
        cited = set(map(int, re.findall(r"\d+", m[2])))
        numbers = {"054 frags.": ("54",), "072 + 054 frags": ("72", "54")}.get(m[1], (m[1].lstrip("0"),))
        for number in numbers:
            for (part, index), raw in found.get(number, {}).items():
                details = dict(raw)
                plate = details.get("printed_plate")
                issues = []
                obj = None
                if details["section"] == "corrections":
                    basis = "Corrections identify the plate or tablet in part I or II"
                elif details["section"] == "errata":
                    basis = "Printed erratum for the indicated tablet or its translation on the cited page"
                elif number == "54":
                    basis = "Shared HLC fragment number"
                    issues.append({"kind": "component_scope",
                                   "detail": "Both P109932 and P109950 cite no. 54. Individual fragments remain unassigned."})
                elif details["section"].endswith("_name_index"):
                    basis = "Historical index references to a matching HLC item and plate"
                    if number in REGISTER or number == "156":
                        issues.append({"kind": "plate_reference_conflict",
                                       "detail": "The plate caption or the CDLI plate differs from the HLC register."})
                    if number == "299+357":
                        issues.append({"kind": "component_scope",
                                       "detail": "The plate shows 299+357 together. The index may name only a component."})
                    if any(re.search(r"[?,]|fe", e["locus"]) for e in details["entries"]):
                        issues.append({"kind": "index_uncertainty",
                                       "detail": "The index marks a reference as doubtful or prints an unclear line number."})
                    if any(e.get("part_from_plate") for e in details["entries"]):
                        issues.append({"kind": "index_omission",
                                       "detail": "At least one citation omits the part. The printed plate and item match."})
                elif details["section"] in {"annotation", "preface", "translation"}:
                    basis = "Printed HLC reference or continuation of the identified translation"
                    details["number"] = number
                    if number in ("78", "79") and (part, index) == ("2", 12):
                        obj = {"material": "clay", "dimensions": "3/8 inch thick",
                               "description": "Bag-shaped, with two longitudinal perforations and a rolled seal over the text."}
                        details["paired_measurements"] = {"numbers": ["78", "79"], "unit": "inch",
                                                          "lengths": ["1 5/8", "1 3/4"], "widths": ["1 1/4", "1 3/8"]}
                        issues.append({"kind": "measurement_order",
                                       "detail": "The length and width pairs in the joint description differ from the individual entries on p. 32. Only the common thickness is assigned here."})
                elif number == "156" and plate == 102:
                    basis = "Register III p. 54 and adjacent captions on plate 102"
                    issues.append({"kind": "caption_conflict",
                                   "detail": "Plate 102 reads 56 between 155 and 157. No. 56 also appears on plate 74."})
                elif number in REGISTER and plate not in cited:
                    expected, volume, page = REGISTER[number]
                    if plate != expected:
                        continue
                    basis = f"Caption and register in part {volume} p. {page}"
                    issues.append({"kind": "plate_reference_conflict",
                                   "detail": f"Both caption and register give plate {plate}, unlike the CDLI reference."})
                elif details["illustration"] == "photo":
                    basis = "Numbered photograph and cross-reference to the hand copy in the same part"
                elif plate in cited:
                    basis = "Matching HLC number and plate caption"
                else:
                    basis = "Continuation plate with the same HLC number"
                status = "candidate" if any(i["kind"] != "measurement_order" for i in issues) else "asserted"
                row = archive_locator(artifact, HLC, reference, part, index, details, basis, status, issues)
                if obj:
                    row["object"] = obj
                yield row
