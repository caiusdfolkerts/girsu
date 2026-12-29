"""Reconcile the early ITT catalogues with CDLI, retaining historical scope.

Run from the repository root with python3 -m enrichment.acquire.istanbul.
No network calls or third-party packages are needed for a rebuild.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import re
from pathlib import Path

from ..common import ROOT, compact, p_number, read, write
from .istanbul_catalogue import (
    APPENDIX, COMPARISONS, MISSING, PARALLEL, RTC, SAME_SEAL, SEALS, VOLUMES,
    citation, entries, page_url,
)

ISTANBUL = {326, 443}
ITT_I, ITT_II = 57991, 17906
TCTI_1, TCTI_2 = 1648545, 39298
RTC_ID = 1648732
# No inventory supplied. TCTI 2 normally follows the inventory, but a
# catalogue reference alone cannot supply an independently verified number.
TCTI_GAPS = {200642: 3304, 200643: 3332, 200644: 3777, 200645: 4037}

EARLY_LOTS = (
    (1, 87, "assembled by the Ottoman delegate"),
    (88, 257, "assembled by Rifat Effendi"),
    (258, 302, "sent by Youssouf, governor of Baghdad"),
    (303, 381, "sent by the kaïmakan of Haï"),
    (382, 616, "second consignment from the governor of Baghdad"),
)
# Checked against the archived CDLI inscriptions on 2026-12-26. These are
# editorial comparisons, never substitutes for the original witness.
NUMBER_CONFLICTS = {
    761: ("Genouillac describes offerings. The CDLI reading records barley for brickmakers. "
          "Sallaberger, ZA 82 (1992), p. 138 assigns ITT II/1 761 to TCTI 1 791."),
    791: ("ITT II/1 791 compares 761. Both entries describe related offerings, with heights "
          "35 and 38 mm. Sallaberger, ZA 82 (1992), p. 138 cites 761 for TCTI 1 791."),
    792: ("The barley, seal, month and year in ITT II/1 792 fit the CDLI reading under L 761. "
          "TCTI 1 p. 96 is cited as reporting 792 missing. No reassignment is made."),
    885: ("ITT II/1 describes weights of garments. The CDLI reading is about journeys. "
          "See also Sallaberger, ZA 82 (1992), p. 140 on TCTI 1 885 line 8."),
    899: ("ITT II/1 has small livestock and four surviving columns. CDLI reads cattle and "
          "equids across five columns. The listed individuals also differ."),
    981: ("ITT II/1 names A-a-kal-la, son of Ur-Numušda, as sealer. CDLI reads Ur-Enlil, "
          "son of Ka-sa₆. The CDLI designation refers to a different L number."),
    1003: "The CDLI reverse ends with a formula like the appendix. The obverse is broken.",
    1004: "The donkey in II/1 fits the CDLI account better than the fish in II/2.",
    1005: "II/1 describes temples and raw wool. CDLI instead records flour and bird feed.",
    1006: "II/1 describes fruit and cucumbers. The CDLI reading only presents a seal.",
    1023: "Oil and dates in II/1 also occur in CDLI. The appendix names other offerings.",
    1024: "Travel provisions occur in CDLI, but the month differs from II/1.",
    1025: "II/1 p. 1 n. 4 lists this number as missing. Page 57 describes and measures it.",
    3912: "CDLI P499938 distinguishes the ITT illustration from museum L 3912. Do not equate the two.",
}
SEAL_DIFFERENCES = {
    840: ("The published comparison with 839 is historical. CDLI reads a scribe on 840 "
          "and a two-column Gudea legend on 839 and 858."),
    954: ("The 1910 seal index reads Ur-Adad. The CDLI seal transcription names Ur-Baba."),
    991: ("The 1910 seal index reads Ur-Ba-ú. The CDLI transcription reads Lu-Baba."),
}


def l_numbers(museum_no):
    """Preserve each written L number. Never inherit a prefix across another series."""
    parts = re.split(r"\s*([+&])\s*", museum_no or "")
    inherited = False
    for i in range(0, len(parts), 2):
        part = parts[i]
        m = re.fullmatch(r"Ist L ([0-9]+)", part)
        if not m and inherited and parts[i - 1] == "+":
            m = re.fullmatch(r"(?:L ?)?([0-9]+)", part)
        inherited = bool(m)
        if m and int(m[1]) > 0:
            yield m[1]


def publications(record):
    found = {}
    for link in record.get("publications", ()):
        key = link["publication_id"]
        if link.get("publication", {}).get("id", key) != key:
            raise ValueError(f"Inconsistent publication ID for {record['id']}")
        if ref := link.get("exact_reference"):
            found.setdefault(key, []).append(ref)
    return found


def references_number(refs, n):
    for ref in refs:
        if re.fullmatch(r"[0-9]+(?:\s*\+\s*[0-9]+)*", ref):
            if n in map(int, ref.split("+")):
                return True
    return False


def inventory_history(n):
    """Printed ITT groupings, deliberately restricted to the documented runs."""
    if 1 <= n <= 616:
        lo, hi, note = next(lot for lot in EARLY_LOTS if lot[0] <= n <= lot[1])
        return {
            "part": "II/1", "pages": "1", "inventory_range": f"{lo}-{hi}",
            "consignment": note, "inventory_context": "registered before arrival of the French mission cases",
        }
    if 617 <= n <= 1038:
        return {
            "part": "II/1", "pages": "1", "inventory_range": "617-1038",
            "excavator": "Ernest de Sarzec", "campaign_year": "1894",
            "inventory_context": "examined summarily and displayed by Scheil",
        }
    if 1040 <= n <= 1476 and n != 1107:
        # ITT I explicitly excludes 1107 and questions 1039 in p. 1 n. 2.
        return {
            "part": "I", "pages": "1", "inventory_range": "1039-1476",
            "excavator": "Ernest de Sarzec", "campaign_year": "1895",
            "exceptions": "1107 excluded, 1039 uncertain (n. 2)",
        }
    if 1477 <= n <= 1577:
        return {
            "part": "II/1", "pages": "2", "inventory_range": "1477-1577",
            "attribution": "outside the French excavations, Tello origin very doubtful",
            "period_in_range": "First Dynasty of Babylon",
        }
    if 1673 <= n <= 2543:
        # p. 2 names 1900 for the entire range, 1901 for its last subset.
        # p. 3 defers 870 items under 1901, without giving their numbers.
        return {
            "part": "II/1", "pages": "2-3", "inventory_range": "1673-2543",
            "excavator": "Ernest de Sarzec", "heading_year": "1900",
            "year_discrepancy": "2450–2543 specifically called 1901 on p. 2. Page 3 defers 870 numbers under 1901.",
        }
    for lo, hi, pages in ((2544, 2819, "2"), (2820, 3162, "2"),
                          (3163, 4342, "2"), (4708, 4713, "2-3")):
        if lo <= n <= hi:
            return {
                "part": "II/1", "pages": pages, "inventory_range": f"{lo}-{hi}",
                "excavator": "Ernest de Sarzec", "campaign_year": "1894",
                "year_basis": "explicit" if lo == 2544 else "idem following 2544–2819",
            }
    return None


def group_classification(n):
    """Apply II/1 p. 2 without converting group descriptions into observations."""
    for lo, hi in ((2544, 2590), (3448, 3477), (3922, 3994), (4268, 4340)):
        if lo <= n <= hi:
            return {"form": "case-tablet", "range": f"{lo}-{hi}"}
    if 2591 <= n <= 2819:
        return {"form": "simple tablet", "range": "2591-2819"}
    if n == 3447:
        return {"form": "envelope fragment", "number": "3447"}
    if 3478 <= n <= 3481:
        return {"form": "triangular bulla", "range": "3478-3481"}
    if 3163 <= n <= 4342:
        return {
            "form": "simple tablet", "range": "3163-4342", "status": "candidate",
            "basis": "residual class after subtracting enumerated exceptions",
        }
    return None


def issue(kind, detail, n=None):
    return compact(dict(kind=kind, detail=detail, inventory_number=str(n) if n else None))


def component(record, refs, token, items, *, inferred=False, shared=False):
    """One historical inventory number. Dimensions always refer to this component."""
    n = int(token)
    history = inventory_history(n)
    if not history:
        return None
    cites = [citation(history["part"], history["pages"], kind="inventory_history")]
    context = {
        "number": str(n), "inventory_history": history, "status": "asserted",
        "scope": "inventory_range",
    }
    problems = []
    if not inferred:
        context["cdli_inventory_digits"] = token
    if n in items:
        item = items[n].copy()
        context.update(entry=item, scope="catalogue_entry")
        cites.insert(0, citation(item["part"], item["pages"], n))
        expected = VOLUMES[item["part"]][3]
        if references_number(refs.get(expected, ()), n):
            context["status"] = "confirmed"
            context["corroborating_reference"] = f"ITT {item['part'].split('/')[0]} {n}"
        elif n in RTC and references_number(refs.get(RTC_ID, ()), RTC[n]):
            context["status"] = "confirmed"
            context["corroborating_reference"] = f"RTC {RTC[n]}"
        if n in RTC:
            cites.append({
                "key": f"cdli:{RTC_ID}", "designation": "RTC", "reference": str(RTC[n]),
                "type": "cited_edition", "url": cites[0]["url"],
                "basis": "Genouillac, ITT II/1 p. 1 n. 2 and numbered entry",
            })
        if n in APPENDIX:
            supplement = citation("II/2", "Appendix", n)
            supplement["status"] = "candidate"
            cites.append(supplement)
            context["appendix"] = {
                "part": "II/2", "url": supplement["url"], "status": "candidate",
                "campaign_year": "1895", "subject_gloss": APPENDIX[n],
            }
            problems.append(issue("repeated_inventory",
                                  "The II/2 appendix repeats the II/1 number under a different campaign year.", n))
        if 617 <= n <= 1038:
            missing = "missing at inventory" in item.get("reported_condition", ())
            if missing and n not in MISSING:
                problems.append(issue("missing_list",
                                      "Entry says missing. Number omitted from II/1 p. 1 n. 4.", n))
            if n == 958:
                problems.append(issue("historical_availability",
                                      "Missing in the inventory, but CDLI preserves an inscription reading.", n))
            later = [s for s in refs.get(TCTI_1, ()) if re.search(r"\b(missing|destroyed)\b", s)]
            if later:
                context["later_cdli_citation"] = {"work": "TCTI 1", "references": later}
                if "dimensions" in item:
                    problems.append(issue("historical_availability",
                                          "ITT measured the piece. A later TCTI 1 citation in CDLI records loss.", n))
        if n == 1426:
            problems.append(issue("period_difference",
                                  "Thureau-Dangin groups this with Agadé texts. CDLI assigns Ur III.", n))
        if n == 3160:
            problems.append(issue("period_difference",
                                  "II/1 p. 2 groups 3160 with Agadé texts. II/2 p. 18 explicitly assigns Ur.", n))
        if n == 734:
            problems.append(issue("regnal_year_difference",
                                  "II/1 p. 19 gives G. S. 6 tentatively, p. 39 gives G. S. 7.", n))
    if n in SEALS:
        context["seal_report"] = {
            "presence": "impression", "source": "ITT II/1 p. 2" +
            (" n. 4" if 2591 <= n <= 2819 else " n. 5" if n >= 3163 else ""),
            "basis": "listed interval" if 3820 <= n <= 3921 or 4198 <= n <= 4267
            or 2732 <= n <= 2739 or 2741 <= n <= 2746 else "listed number",
        }
    if n == 2814:
        context["script_report"] = "Akkadian script (ITT II/1 p. 2 n. 4)"
    if form := group_classification(n):
        context["group_classification"] = form
        current = (record.get("artifact_type") or {}).get("artifact_type")
        if current and not re.search(r"[+&]", record.get("museum_no", "")):
            expected = {"simple tablet": "tablet", "case-tablet": "tablet & envelope",
                        "envelope fragment": "envelope", "triangular bulla": "bulla"}
            if current != expected.get(form["form"]):
                form["status"] = "candidate"
                problems.append(issue("form_difference",
                                      f"Historic group class {form['form']!r} differs from CDLI class {current!r}.", n))
    if n in NUMBER_CONFLICTS:
        problems.append(issue("number_discrepancy", NUMBER_CONFLICTS[n], n))
    if n in SEAL_DIFFERENCES:
        problems.append(issue("seal_reading", SEAL_DIFFERENCES[n], n))
    if 1477 <= n <= 1577:
        problems.append(issue("period_difference",
                              "II/1 places this group outside the French excavations and the Ur III period.", n))
    if 1673 <= n <= 2543:
        problems.append(issue("campaign_year",
                              "Conflicting summary dates. No individual campaign assigned.", n))
    if inferred:
        problems.append(issue("absent_inventory",
                              "Only a TCTI 2 entry supports this number. CDLI supplies no L inventory.", n))
    if shared:
        problems.append(issue("shared_inventory",
                              "This L number occurs on more than one CDLI record.", n))
    if (shared or inferred or n in NUMBER_CONFLICTS or n in APPENDIX
            or 1477 <= n <= 1577 or 1673 <= n <= 2543):
        context["status"] = "candidate"
    return context, cites, problems


def bibliography_only(record, refs, items):
    """RTC 289 has an AO placeholder, so the cross-reference supplies no L inventory."""
    if (record["id"] != 128442 or not references_number(refs.get(ITT_II, ()), 759)
            or not references_number(refs.get(RTC_ID, ()), 289)):
        return None
    source = citation("II/1", "23", 759)
    return {
        "source": "istanbul_itt", "source_id": p_number(record["id"]),
        "status": "asserted", "basis": "ITT 759 explicitly cites RTC 289, both recorded by CDLI",
        "url": source["url"], "publications": [source],
        "details": {"scope": "bibliographic_cross_reference", "entry": items[759]},
        "issues": [issue("absent_inventory", "No Istanbul inventory assigned to the AO placeholder.")],
    }


def match(record, items, occurrence):
    refs = publications(record)
    if not any(c["collection_id"] in ISTANBUL for c in record.get("collections", ())):
        return bibliography_only(record, refs, items)
    mn = record.get("museum_no") or ""
    numbers = list(l_numbers(mn))
    inferred = False
    if not numbers and mn == "Ist —" and (gap := TCTI_GAPS.get(record["id"])):
        if references_number(refs.get(TCTI_2, ()), gap) and not occurrence.get(gap):
            numbers = [str(gap)]
            inferred = True
    parts, citations, problems = [], [], []
    for token in numbers:
        hit = component(record, refs, token, items, inferred=inferred, shared=occurrence.get(int(token), 0) > 1)
        if hit:
            part, sources, warnings = hit
            parts.append(part)
            citations.extend(s for s in sources if s not in citations)
            problems.extend(warnings)
    if not parts:
        return None
    joined_in_edition = (record["id"] == 110694 and mn == "Ist L 00824"
                         and "824 (+ L. 27774)" in refs.get(TCTI_1, ()))
    joined = bool(re.search(r"[+&]", mn)) or joined_in_edition
    first = parts[0]
    details = {
        "scope": "component" if joined else first["scope"],
        "components": parts, "cdli_museum_no": mn,
    }
    basis = "Istanbul collection and numeric L inventory in the printed range"
    if inferred:
        basis = "TCTI 2 entry number only"
    elif joined:
        basis = "L component of a composite museum number, scoped separately"
        if joined_in_edition:
            basis = "L inventory cited with an additional component in the CDLI publication reference"
            details["tcti_1_reference"] = "824 (+ L. 27774)"
            problems.append(issue("component_reference",
                                  "TCTI 1 includes a second L number absent from the CDLI inventory. "
                                  "The 1910 measurement concerns fragment 824."))
    elif first["scope"] == "catalogue_entry":
        basis = "Istanbul L inventory and historical catalogue entry"
        if first.get("corroborating_reference"):
            basis += " cross-checked against CDLI publication reference"
    if record["id"] == 110780 and "28665" in mn and any("28865" in ref for ref in refs.get(TCTI_1, ())):
        problems.append(issue("component_reference",
                              "The final component reads 28665 in the inventory and 28865 in the TCTI 1 reference."))
    status = first["status"]
    if joined:
        status = "candidate" if any(p["status"] == "candidate" for p in parts) else "asserted"
    # Never promote a joined component, group description or candidate to a
    # measurement or condition of the full object. Preserve date on promotion.
    obj = {}
    if not joined and status != "candidate" and "entry" in first:
        item = first["entry"]
        if "dimensions" in item:
            obj["dimensions"] = item.pop("dimensions")
        if "reported_condition" in item:
            obj["preservation"] = {
                "catalogue_year": VOLUMES[item["part"]][2],
                "reported": item.pop("reported_condition"),
            }
        if "material" in item:
            obj["material"] = item["material"]
    return compact(dict(
        source="istanbul_itt", source_id=p_number(record["id"]), status=status,
        url=citations[0]["url"], basis=basis, object=obj,
        publications=citations, issues=problems, details=details,
    ))


def link_relations(rows, items, rtc):
    """Resolve explicit comparisons to unique, separately anchored witnesses."""
    inventory = defaultdict(set)
    for pid, row in rows.items():
        for component in row["details"].get("components", ()):
            if component["status"] == "confirmed":
                inventory[int(component["number"])].add(pid)

    def link(n, page, work, target_no, kind, note):
        source = inventory[n]
        target = (rtc if work == "RTC" else inventory)[target_no]
        if len(source) != 1 or len(target) != 1 or source == target:
            return
        pid, = source
        target_id, = target
        ref = f"{'RTC' if work == 'RTC' else 'ITT II/1'} {target_no}"
        rows[pid].setdefault("relations", []).append({
            "kind": kind, "target": target_id, "target_scheme": "cdli",
            "target_in_corpus": True, "identity_merge": False, "status": "asserted",
            "scope": "historical catalogue entries", "source_reference": f"ITT II/1 {n}",
            "target_reference": ref, "url": page_url("II/1", page),
            "evidence": f"Genouillac, ITT II/1, p. {page}, no. {n} compares {ref} ({note}).",
        })

    for n, other in SAME_SEAL.items():
        link(n, items[n]["pages"], "ITT", other, "itt_same_seal", "same seal reported")
    for n, other in PARALLEL.items():
        link(n, items[n]["pages"].split("-")[0], "ITT", other,
             "itt_textual_parallel", "similar text reported")
    for n, page, work, other, note in COMPARISONS:
        link(n, page, work, other, "itt_comparison", note)


def build(records):
    items = entries()
    selected, occurrence = {}, Counter()
    rtc = defaultdict(set)
    rtc_numbers = {ref for _, _, work, ref, _ in COMPARISONS if work == "RTC"}
    for r in records:
        for link in r.get("publications", ()):
            if link.get("publication_id") == RTC_ID:
                ref = link.get("exact_reference") or ""
                if ref.isdecimal() and int(ref) in rtc_numbers:
                    rtc[int(ref)].add(p_number(r["id"]))
        if r["id"] != 128442 and not any(c["collection_id"] in ISTANBUL for c in r.get("collections", ())):
            continue
        if r["id"] in selected:
            raise ValueError(f"Duplicate CDLI ID {r['id']}")
        selected[r["id"]] = {k: r[k] for k in ("id", "collections", "museum_no", "artifact_type") if k in r}
        selected[r["id"]]["publications"] = [
            {"publication_id": key, "exact_reference": ref}
            for key, refs in publications(r).items() for ref in refs
        ]
        occurrence.update(set(map(int, l_numbers(r.get("museum_no")))))
    rows = {}
    for n in sorted(selected, key=p_number):
        if row := match(selected[n], items, occurrence):
            rows[row["source_id"]] = row
    link_relations(rows, items, rtc)
    yield from rows.values()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/istanbul_itt.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, build(read(args.cdli))), "historical Istanbul catalogue rows")


if __name__ == "__main__":
    main()
