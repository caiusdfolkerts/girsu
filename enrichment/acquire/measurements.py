"""Compare explicitly measured sides without merging source or component identities.

The output keeps the original measured strings and their provenance accessible
through per-row source references. Sorting the axes is a diagnostic only.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import re
import unicodedata

from ..common import ROOT, compact, normalize, read, write
from ..reconcile import Cautions

FACTORS = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "inch": 25.4, "см": 10, "мм": 1}
NUMBER = r"(?:[0-9]+ +[0-9]+/[0-9]+|[0-9]+/[0-9]+|[0-9]+(?:[.,][0-9]+)?)"
LENGTH = re.compile(rf"({NUMBER})\s*(mm|cm|m|in\.?|inch|см|мм)?", re.I)
BOUNDS = {"height", "width", "length", "thickness", "depth"}
FRENCH = {"Hauteur":"height", "Largeur":"width", "Epaisseur":"thickness",
          "Épaisseur":"thickness", "Longueur":"length", "Profondeur":"depth"}
UNCERTAIN = {"scan_uncertain", "unusual_dimension", "unexpected_dimensions", "indistinct_measurement"}
ISAC_ROUND = re.compile(r"(\d+) \(diameter\) x (\d+) \(thickness\) mm", re.I)


def register_axes(data, details):
    """The HLC register explicitly identifies diameter and measurement positions."""
    for entry in details.get("register", ()):
        note = entry.get("physical_notes", "")
        if entry.get("dimensions") == data and note.startswith("circular, diameter"):
            axes = ["diameter", "centre thickness" if "center thickness" in note else "thickness"]
            if "edge thickness" in note:
                axes.append("edge thickness")
            if len(axes) == len(data.split("×")):
                return axes


def cased_report(data, details):
    """Recognise only named cases or the qualified Berens 29 description."""
    if isinstance(data, str) and data.startswith("cased ") and (sides := lengths(data[6:])):
        return "cased object", sides
    if (details.get("scan_id") == "babyloniantablet00pinc" and details.get("printed_item") == "29"
            and details.get("physical_notes", "").startswith("Possibly cased.")
            and data == "45 × 41.6 mm, maximum thickness 24 mm, average edge thickness 13 mm"):
        # The mean at the edge is a fourth observation, outside this triple.
        return "probably cased object", [45, 41.6, 24]


def distance(s, unit=None):
    """Return mm only for unqualified, positive, single-valued lengths."""
    if isinstance(s, list):
        if len(s) != 1:
            return
        s = s[0]
    if isinstance(s, dict):
        unit = s.get("unit")
        s = s.get("value")
    if s is None:
        return
    value = re.sub(r"(?<=\d)(?=[¼½¾⅛⅜⅝⅞])", " ", str(s).strip())
    value = unicodedata.normalize("NFKC", value).replace("⁄", "/")
    match = LENGTH.fullmatch(value)
    if not match:
        return
    suffix = (match[2] or "").lower().rstrip(".")
    if suffix and unit and unit != suffix:
        return
    scale = FACTORS.get(suffix or unit)
    if not scale:
        return
    try:
        n = sum(Fraction(token.replace(",", ".")) for token in match[1].split())
    except (ValueError, ZeroDivisionError):
        return
    if n > 0:
        return round(float(n) * scale, 4)


def lengths(data):
    """Keep supplied dimension order. Exclude named parts, diameters and estimates."""
    if isinstance(data, str):
        sides = re.split("[×xXх]", data)
        if len(sides) not in (2, 3):
            return
        last = re.search(r"(mm|cm|m|inch|in\.?|см|мм)\s*$", sides[-1], re.I)
        # One trailing unit applies to the whole sequence. With multiple
        # explicit units do not extrapolate to any unlabelled intermediate.
        all_unit = last and all(not re.search("[a-zа-я]", side, re.I) for side in sides[:-1])
        unit = last[1].lower().rstrip(".") if all_unit else None
        values = [distance(s, unit) for s in sides]
    else:
        if isinstance(data, list):
            converted = {}
            for entry in data:
                if not isinstance(entry, dict):
                    return
                axis = FRENCH.get(entry.get("type"))
                if not axis or axis in converted or any(entry.get(k) for k in (
                        "note", "anteriorPrecision", "posteriorPrecision")):
                    return
                converted[axis] = entry
            data = converted
        if not isinstance(data, dict) or data.get("measured_part"):
            return
        axes = {}
        for label, amount in data.items():
            name, _, suffix = label.partition("_")
            if name in BOUNDS and (not suffix or suffix in FACTORS):
                if name in axes:
                    return
                axes[name] = distance(amount, suffix or data.get("unit"))
        values = [axes[k] for k in ("height","length","width","thickness","depth") if k in axes]
        if "width" not in axes or not {"height", "length"} & axes.keys():
            return
    if len(values) in (2, 3) and all(values):
        return values


def compare(first, second):
    """A rounding difference, a change of orientation and a gross discrepancy differ."""
    count = min(len(first), len(second))
    x, y = sorted(first, reverse=True)[:count], sorted(second, reverse=True)[:count]
    delta = [round(abs(a-b), 4) for a,b in zip(x,y)]
    if not any(delta):
        return "equal" if first == second else "equal_sorted"
    if max(delta) <= 2:
        return "within_2_mm"
    if any(d >= 5 and d >= max(a,b) * .2 for a,b,d in zip(x,y,delta)):
        return "large_difference"
    return "different"


def comparison(a, b):
    """Compare like axes on round objects. Never sort edge thickness as a side."""
    x, y = a["mm"], b["mm"]
    if a.get("axes") or b.get("axes"):
        def circular(v):
            if axes := v.get("axes"):
                return {axis.removeprefix("centre "): value for axis, value in zip(axes, v["mm"])}
            # A rectangular bounding box supplies no explicit diameter.
            raw = v["original"]
            if isinstance(raw, dict) and "thickness" in raw and len(v["mm"]) == 3:
                return {"thickness": v["mm"][2]}
            return {}
        first, second = circular(a), circular(b)
        labels = [k for k in ("diameter", "thickness") if k in first and k in second]
        if not labels:
            return
        x, y = [first[k] for k in labels], [second[k] for k in labels]
        codes = [compare([u], [v]) for u, v in zip(x, y)]
        code = max(codes, key=("equal", "within_2_mm", "different", "large_difference").index)
        return compact(dict(result=code, axes=labels,
                            differing_axes=[k for k, s in zip(labels, codes) if s == "large_difference"]))
    code = compare(x, y)
    if code != "large_difference":
        return dict(result=code)
    # Keep sorting as an orientation diagnostic. Assign axis names only
    # when both triples actually end with their shortest side.
    ordered = all(len(s) == 2 or s[2] < min(s[:2]) for s in (x, y))
    labels = (("longer face side", "shorter face side", "thickness") if ordered
              else ("largest measurement", "second largest measurement", "smallest measurement"))
    axes = [label for label, u, v in zip(labels, sorted(x, reverse=True), sorted(y, reverse=True))
            if compare([u], [v]) == "large_difference"]
    return dict(result=code, differing_axes=axes)


def collect(directory, stats):
    side_sets = defaultdict(list)
    bare = defaultdict(list)
    checks = Cautions.from_sources(directory)
    for path in sorted(directory.glob("*.jsonl.gz")):
        if path.name == "measurement_audit.jsonl.gz":
            continue
        for line, row in enumerate(read(path), 1):
            obj = row.get("object") or {}
            data = obj.get("dimensions")
            if not data or checks.association(row) not in {"confirmed","asserted"}:
                continue
            pid = row["source_id"]
            source = row["source"]
            details = row.get("details", {})
            issues = {i["kind"] for i in row.get("issues", ())}
            # The glyptic register gives the tablet inventory separately
            # from the dimensions of seal impressions.
            scope = checks.scope(row)
            if ((scope not in ("record", "inventory", "object", "catalogue_entry", "item")
                 and not (source == "glyptic_marks" and scope == "tablet"))
                    or any(details.get(k) for k in ("measurement_scope", "dimensions_scope", "printed_dimensions_scope"))
                    or issues & (UNCERTAIN | {"component_scope"})):
                continue
            if source == "ebl":
                keys = [checks.identifier(row, i) for i in row.get("identifiers", ()) if i["scheme"] == "ebl"]
                if keys and (len(keys) != 1 or keys[0][1] not in ("asserted", "confirmed")
                             or keys[0][2] != "record"):
                    continue
            if obj.get("dimensions_status") in ("unresolved","candidate") and not (
                    source == "cdli" and "cdli_dimension_outlier" in issues):
                continue
            stats[source]["reported"] += 1
            base = compact(dict(dataset=path.name.removesuffix(".jsonl.gz"), row=line, source=source,
                                url=row.get("url"), museum_no=obj.get("museum_no"), original=data))
            if "cdli_dimension_outlier" in issues:
                # Retain this only for detecting a corresponding scale
                # problem in the other catalogue, never as a reference size.
                base["status"] = "candidate"
            if source == "yale_messenger" and "cdli_inventory_conflict" in issues:
                base["disputed_mark"] = next(i["value"] for i in row["issues"] if i["kind"] == "cdli_inventory_conflict")
            if (source == "ebl" and (mark := obj.get("museum_no"))
                    and (pid, source, "museum_no", normalize(mark)) in checks.mark_warnings):
                base["disputed_mark"] = mark
            if source == "bdtns" and isinstance(data, str) and re.fullmatch(r"\d+(?:×\d+){1,2}", data):
                # The public BDTNS record shows a bare string. Record only
                # numerical co-occurrence, without supplying a unit.
                bare[pid].append((base, list(map(int, data.split("×")))))
                continue
            if source == "american_haverford" and isinstance(data, str) and data.startswith("tablet "):
                side_sets[pid].append(dict(base, measured_part="tablet and case"))
                continue
            if source == "american_isac" and isinstance(data, str) and (pair := ISAC_ROUND.fullmatch(data)):
                base["axes"] = ["diameter", "thickness"]
                measured = list(map(int, pair.groups()))
            elif source == "literature_pages" and (case := cased_report(data, details)):
                base["measured_part"], measured = case
            else:
                measured = lengths(data)
                if source == "american_haverford" and (axes := register_axes(data, details)):
                    base["axes"] = axes
            if measured:
                stats[source]["parsed"] += 1
                side_sets[pid].append(dict(base, mm=measured))
    return side_sets, bare


def reviewed(pid, values):
    """Keep these notes only when the observations checked are still present."""
    numbers = {v["source"]:v["mm"] for v in values if "mm" in v}
    if pid == "P109880" and numbers.get("american_haverford") == [155.575,88.9,14.2875] and (
            numbers.get("cdli") == numbers.get("american_isac") == [158,86,29]):
        return ("HLC II p. 29 no. 1 prints 9/16 inch and specifies the thickest portion in n. 1. "
                "The entry and footnote were checked on the scan. ISAC and CDLI both give 29 mm.")
    if pid == "P109944" and numbers.get("american_haverford") == [120.65,69.85,25.4] and (
            numbers.get("cdli") == [122,71,28] and numbers.get("american_isac") == [170,70,27]):
        return ("HLC I p. 21 no. 66 gives 4 3/4 inches. This supports a first dimension near the "
                "CDLI figure of 122 mm. ISAC gives 170 mm. A change of orientation cannot explain it.")
    if pid == "P102665" and numbers.get("bm") == [95.25,165.1] and numbers.get("cdli") == [9,160,26]:
        return ("BM 93833 has a 3.75-inch side in the museum data. Check the single-digit height in "
                "CDLI against the original. The index supplies no inferred replacement.")
    if pid == "P209925" and numbers.get("american_isac") == numbers.get("ebl") == [70,105,32] and (
            numbers.get("cdli") == [74,84,29]):
        return "ISAC and eBL agree on all three sides. Their 105 mm side differs from CDLI's 84 mm."
    if pid == "P100890" and numbers.get("carmentis") == [18,245,45] and numbers.get("cdli") == [180,245,45]:
        return ("Possible decimal error. Carmentis gives 1.8 cm where CDLI gives 180 mm. "
                "Pinches, Amherst 52, describes a height of about 178 mm. Other two sides agree.")


def qualify(pid, readings, bare):
    """Localise reviewed objections. Never use a repeated size as an identity key."""
    counts = Counter(v["source"] for v in readings)
    rows = {v["source"]: v for v in readings if counts[v["source"]] == 1}
    sizes = {k: v["mm"] for k, v in rows.items() if "mm" in v}
    cdli, ebl, isac = (sizes.get(k) for k in ("cdli", "ebl", "american_isac"))
    hlc, bm = sizes.get("american_haverford"), sizes.get("bm")

    def question(*providers, axis=None):
        for provider in providers:
            row = rows[provider]
            row["status"] = "candidate"
            if axis:
                row["disputed_axis"] = axis
            if provider == "cdli":
                for other, digits in bare.get(pid, ()):
                    same_mark = row.get("museum_no") and normalize(row["museum_no"]) == normalize(
                        other.get("museum_no", ""))
                    if digits == cdli and (same_mark or pid == "P109949"):
                        other.update(status="candidate")
                        if axis:
                            other["disputed_axis"] = axis

    printed = rows.get("literature_pages", {})
    if (part := printed.get("measured_part")) and ebl == printed["mm"] and cdli and cdli != ebl:
        rows["cdli"]["part_note"] = "measured part unspecified"
        rows["ebl"]["part_note"] = "matches printed dimensions, part unspecified"
        return (f"The printed measurements concern a {part}. The eBL figures agree numerically. "
                "The CDLI and eBL dimensions do not independently identify the measured part.")
    if rows.get("american_isac", {}).get("axes") and isac == ebl:
        rows["ebl"]["part_note"] = "axis labels differ from ISAC"
        return ("ISAC names diameter and thickness. The same figures appear as length and width "
                "in eBL. Only corresponding named axes enter the comparison.")
    if (cdli and (mark := rows.get("yale_messenger", {}).get("disputed_mark"))
            and mark == rows["cdli"].get("museum_no")):
        question("cdli")
        return ("The Yale Messenger correction in NABU 2011/3, pp. 51, 53 reports exchanged lids. "
                "The CDLI dimensions accompany the disputed inventory. Keep the published sizes separate.")
    if pid == "P337671" and isac == [27,25,13] and cdli == [89,73,27]:
        question("american_isac")
        return ("The dimensions on ISAC A4633A coincide with those of unlettered A4633 in the "
                "historical CDLI record P124300. The eBL description distinguishes the two objects "
                "but its catalogue links point to P124300 and BDTNS 047286.")
    if pid in ("P109949", "P109950"):
        pair = {p: [v for v, digits in bare.get(p, ()) if digits == [123,91,30]]
                for p in ("P109949", "P109950")}
        if ([v.get("museum_no") for v in pair["P109949"]] == ["OIM A 31741"]
                and [v.get("museum_no") for v in pair["P109950"]] == ["OIM A 31742A"]):
            if pid == "P109950":
                pair[pid][0].update(status="candidate", part_note="combined report, measured part uncertain")
                return ("BDTNS 000948 repeats the figures in 000947. A combined measurement is possible. "
                        "The report cannot be assigned to either ISAC component.")
            if (cdli == [123,91,30] and isac == [43,33,16] and rows.get("american_haverford", {}).get(
                    "original") == "tablet 1 3/4 × 1 1/2 × 1/2 in, case 2 1/4 in"):
                question("cdli")
                return ("BDTNS 000947 and 000948 repeat the same figures on different marks. "
                        "HLC II p. 31 no. 71 gives a case length of 2 1/4 inches, much shorter than "
                        "the 123 mm side in CDLI. ISAC A31740A gives 43 × 33 × 16 mm.")
    if pid == "P109969" and isac == ebl == [154,109,136] and hlc == [152.4,101.6,28.575] and cdli == [159,106,29]:
        question("american_isac", "ebl", axis="thickness")
        return ("The ISAC third side of 136 mm recurs in eBL as a thickness of 13.6 cm. "
                "HLC I p. 22 no. 91 gives 1 1/8 in and CDLI gives 29 mm. The face sizes agree closely.")
    if pid == "P109898" and isac == ebl == cdli == [107,24,24] and hlc == [104.775,69.85,19.05]:
        question("american_isac", "ebl", "cdli", axis="width")
        return ("The modern width repeats the thickness. HLC I p. 19 no. 20 gives a width of "
                "2 3/4 in, with a similar first side. Check the second figure.")
    if pid == "P209930" and isac == ebl == [15,98,31] and cdli == [79,148,24]:
        question("american_isac", "ebl")
        return ("Check the 15 mm first side at ISAC and its equivalent in eBL. The face axes may "
                "differ in orientation, but exchanging them leaves a substantial discrepancy with CDLI.")
    if pid == "P368705" and ebl == [155,12.8,32] and cdli == sizes.get("europe_melcom") == [156,128]:
        note = ("The 1.28 cm width under eBL LB.2779 differs tenfold from the LB 3511 caption "
                "on MELCOM slide 11 and the CDLI width.")
        if rows["ebl"].get("disputed_mark") == "LB.2779":
            # Splitting out the width alone would endorse the other two
            # measurements for LB 3511 despite the disputed attribution.
            question("ebl")
            return (note + " The entire eBL measurement belongs to a disputed inventory. "
                    "CDLI assigns LB 2779 to P543413. The eBL link to P368705 remains explicit.")
        question("ebl", axis="width")
        return note
    if pid == "P543708" and ebl == [22.3416,36.2,55.143] and cdli == [223416,362,55143]:
        question("ebl")
        return ("The eBL thickness exceeds both face dimensions. Digits recur across the two "
                "catalogues with inconsistent scale factors. No separator can be restored securely.")
    if pid == "P135247" and sizes.get("carmentis") == [140,43,30] and cdli == ebl == [43,30,14]:
        question("carmentis", axis="first")
        return ("Carmentis gives 14 × 4.3 × 3 cm. CDLI and eBL agree on 43 × 30 × 14 mm. "
                "Check the first figure and its unit in the museum report.")
    if pid == "P355993" and sizes.get("factgrid") == cdli == [43,90,15] and bm == [34.925,34.925]:
        question("cdli", "factgrid", axis="width")
        return ("BM WCT130991 reports two sides of 1.375 in. The width of 90 mm in CDLI and "
                "9 cm in FactGrid merits checking. FactGrid cites CDLI for its reading.")
    if pid == "P142875" and bm == [101.6,142.875] and cdli == [124,60,30]:
        return ("BM WCT97054 gives 4 × 5.625 in. The CDLI triple recurs on several other tablets. "
                "Check the ASJ 20 entries before assigning the discrepancy to a particular source.")
    if pid == "P283824" and cdli == [60,41,73] and any(d == [41,60,73] for _, d in bare.get(pid, ())):
        return ("CDLI gives a thickness of 73 mm, greater than both face dimensions. BDTNS "
                "reverses the first two figures and repeats 73 without a unit. Check the third reading.")
    note = reviewed(pid, readings)
    if note and pid == "P102665":
        question("cdli", axis="height")
    if note and pid == "P100890":
        question("carmentis", axis="first")
    if note and pid == "P109944" and ebl == isac:
        question("american_isac", "ebl", axis="first")
    return note


def audit(directory, stats):
    side_sets, bare = collect(directory, stats)
    for pid in sorted(side_sets.keys() | bare.keys()):
        values = side_sets[pid]
        review = qualify(pid, values, bare)
        values = [v for v in values if review or (not v.get("status") and not v.get("measured_part"))]
        results = []
        problems = []
        for (i, a), (j, b) in combinations(enumerate(values), 2):
            if a["source"] == b["source"] or any(
                    v.get("status") or v.get("part_note") or v.get("measured_part") for v in (a, b)):
                continue
            if not (result := comparison(a, b)):
                continue
            results.append(dict(readings=[i,j], **result))
            if result["result"] == "large_difference":
                axes = result["differing_axes"]
                note = ("Check the position of the thickness measurement. For unnamed sides, "
                        "compare the smallest figure." if axes == ["thickness"] else
                        "Check object, part, orientation and units against the sources.")
                problems.append(dict(kind="measurement_disagreement", readings=[i,j],
                                     differing_axes=axes,
                                     measurements_mm=[{v["source"]:v["mm"]} for v in (a,b)],
                                     detail="Difference in " + " and ".join(axes) + ". " + note))
        for base, digits in bare.get(pid, ()):
            if base.get("status"):
                values.append(dict(base, unit_unstated=digits))
                continue
            hits = [i for i, v in enumerate(values) if "mm" in v and not (
                    v.get("axes") or v.get("part_note") or v.get("status") or v.get("measured_part")) and
                    sorted(digits) == sorted(v["mm"])]
            if hits:
                values.append(dict(base, unit_unstated=digits, same_digits_as=hits))
                stats["bdtns"]["same_digits"] += 1
        if review and (targets := [i for i, v in enumerate(values) if v.get("status") == "candidate"]):
            problems.append(dict(kind="measurement_qualification", readings=targets, detail=review))
        if results or review or any("same_digits_as" in v for v in values):
            yield compact(dict(source="measurement_audit", source_id=pid,
                               status="asserted", scope="cross_check",
                               basis="Comparison of reported dimensions. No preferred size assigned.",
                               details=compact(dict(readings=values, comparisons=results,
                                                    review=review)), issues=problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    path = parser.parse_args().evidence
    stats = defaultdict(Counter)
    count = write(path / "measurement_audit.jsonl.gz", audit(path, stats))
    print(count, json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
