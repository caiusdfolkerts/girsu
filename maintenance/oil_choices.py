"""One physical interpretation for a reviewed series of oil provisions.

The dispatcher checks the exact predecessor digest. The pins identify a
complete series, not a rule for every use of a denomination on a tablet.
"""
import re

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("oil_choices", key="first")


def _span(index, refs, line, position):
    return any(s["line"] == line and s["token_start"] <= position < s["token_end"]
               and not any(k.startswith("character_") for k in s)
               for ref in refs for s in index[ref]["spans"])


def _check_choice(index, q, unit, material, lines, position, dimensions, damaged_food):
    target, = q["targets"]
    key = target["record_id"]
    measure = index[key]
    item = index[measure["subject_ref"]]
    expression = measure["expression"]
    term, = expression["terms"]
    number = term["number"]
    require(target["field"] == "/adopted/dimension"
            and q["support"] in {"ambiguous", "unresolved"}
            and q["null_reason"] == "unresolved" and not q.get("reading_marks")
            and q["alternatives"]["exhaustive"] is False
            and measure["function"] == "amount" and not measure.get("derivation")
            and measure["adopted"] == dict(components={"atf:" + unit: number},
                                           dimension=None, standard_ref=None)
            and expression["rule"] == "native_vector"
            and term["unit"] == "atf:" + unit and term["op"] == "add"
            and not term.get("deleted") and item["type_id"] == "oil"
            and item.get("native_term_id") == "atf:" + material,
            f"{key}: changed oil amount or hold")
    axes = []
    for option in q["alternatives"]["options"]:
        assignment, = option["assignments"]
        require(set(option) == {"id", "assignments"} and assignment["target"] == target,
                f"{key}: coupled or separately justified option")
        axes.append(assignment["value"])
    require(sorted(axes) == dimensions, f"{key}: different physical alternatives")

    line, token, food = position
    words = lines[line - 1]
    require(words[token] == unit and _span(index, term["unit_evidence"], line, token),
            f"{key}: changed denominator")
    # Oil can precede the unit in the id-gur2 and a2-GAM series.
    oil = token - 1 if words[token - 1] == material else token + 1
    coefficient = min(token, oil) - 1
    require(coefficient >= 0 and words[oil] == material
            and _span(index, item["designation"], line, oil)
            and _span(index, term["evidence"], line, coefficient)
            and re.fullmatch(r"[0-9]+\((?:disz|u)\)", words[coefficient]),
            f"{key}: changed or damaged oil phrase")
    context = [word.rstrip("#") for row in lines[food-1:line] for word in row]
    require(food <= line and line - food <= 2 and "kasz" in context
            and (any(word in {"ninda", "zi3", "<zi3>"} for word in context)
                 or (damaged_food and any(word in {"x", "x]"} for word in context)))
            and (food != line or context.index("kasz") < coefficient),
            f"{key}: different provision setting")
    reason = index[q["reasoning_ref"]]
    require(not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
            and _span(index, reason["evidence_refs"], line, token),
            f"{key}: changed metrological evidence")
    return reason


def _check(record, index, lines, step):
    unit, material = step["unit"], step["material"]
    dimensions = step["dimensions"]
    require(material in {"i3", "i3-gesz"} and
            ((unit == "gin2" and dimensions == ["capacity", "mass"])
             or (unit in {"id-gur2", "a2-GAM"} and dimensions in (["capacity"], ["count"]))),
            "unsupported oil comparison")
    keys = [step["first"], *step["peers"]]
    positions = step["positions"]
    require(len(keys) > 1 and len(set(keys)) == len(keys)
            and len(positions) == len(keys) and step["basis"].strip(),
            "missing or repeated choice")
    occurrences = [(n, k) for n, words in enumerate(lines, 1)
                   for k, token in enumerate(words) if token == unit]
    require([(p[0], p[1]) for p in positions] == occurrences
            and len({p[0] for p in positions}) == len(positions),
            "changed or incomplete denomination series")
    claims = [index[k] for k in keys]
    reasons = [_check_choice(index, q, unit, material, lines, position, dimensions,
                             position[2] in step.get("damaged_food", []))
               for q, position in zip(claims, positions, strict=True)]
    targets = [q["targets"][0]["record_id"] for q in claims]
    require(len(set(targets)) == len(targets)
            and all(q in record["qualifications"] for q in claims)
            and len({r["text"] for r in reasons}) == 1
            and all(q["support"] == claims[0]["support"] and q["impact"] == claims[0]["impact"]
                    for q in claims), "different or repeated assessments")
    for q in record["qualifications"]:
        # A separate positive assessment of the written native quantity
        # stays independent of the unresolved physical dimension.
        if q in claims:
            continue
        for target in q["targets"]:
            if target["record_id"] not in targets:
                continue
            whole = target["field"] == "/adopted"
            require(target["field"] != "/adopted/dimension"
                    and (not whole or (q["support"] == "well_supported"
                                       and not q.get("alternatives"))),
                    "another claim on this physical interpretation")
    removed = set(keys[1:]) | {o["id"] for q in claims[1:] for o in q["alternatives"]["options"]}
    require(not any(removed.intersection(r["premise_refs"]) for r in record["reasoning"]),
            "dependent claim would lose a premise")
    require("shared_oil_" + keys[0] not in index, "already joined")
    return claims, reasons


def repair(record, plan, original):
    _witness(record["document"], original)
    index = local_index(record)
    lines = [line_tokens(line) for line in original.decode().splitlines()]
    require(len(plan) == 1, "one complete oil series per source")
    step, = plan
    claims, reasons = _check(record, index, lines, step)
    first, *peers = claims
    joint = "shared_oil_" + first["id"]
    record["reasoning"].append(dict(
        id=joint, premise_refs=list(dict.fromkeys(r["id"] for r in reasons)), text=step["basis"],
        evidence_refs=list(dict.fromkeys(ref for r in reasons for ref in r["evidence_refs"]))))
    first["reasoning_ref"] = joint
    for q in peers:
        first["targets"].extend(q["targets"])
        for option in first["alternatives"]["options"]:
            value = option["assignments"][0]["value"]
            matching, = [o for o in q["alternatives"]["options"]
                         if o["assignments"][0]["value"] == value]
            option["assignments"].extend(matching["assignments"])
        record["qualifications"].remove(q)
    return [dict(id=first["id"], peers=step["peers"], evidence=step["positions"],
                 basis=step["basis"])]
