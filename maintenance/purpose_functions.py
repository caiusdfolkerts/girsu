"""Reclassify attested economic purposes without changing any posting or attachment."""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("purpose_functions", key="purpose")


# These are constraints on individually reviewed readings, not a lexicon.
READINGS = {
    "hire": ("remuneration", r"a2 (?:lu2 )?hun-ga2(?: erin2 bala tusz-a| a-sza3 .+)?"),
    "seed": ("production", r"(?:sze[- ])?numun(?:-sze3| a-sza3 .+)?"),
    "loan": ("debt_or_obligation", r"sze ur5-ra(?: engar-e-ne| erin2 didli|-bi-sze3 1\(u\) udu)"),
    "return": ("debt_or_obligation", r"(?:su-su-dam|la2-ia3 su-ga nig2-sa10 dur2-bala-sze3)"),
    "equids": ("animal_feed", r"(?:sza3-gal ansze zi-gum2 .+\{ki\}|\{ansze\}kunga2 gu7)"),
    "fodder": ("animal_feed", r"(?:sze )?mur-gu4(?: hu-bu7\{bu\}(?:-sze3)?)?"),
    "animals": ("animal_feed", r"(?:ur-gi7(?: gal-gal)?|sza3-gal ur-ra)"),
    "ration": ("subsistence", r"sze-ba(?: .+)?"),
    "crews": ("subsistence", r"sza3-gal (?:erin2(?:-na-sze3| engar sza3-gu4| gi-zi)|simug|"
                               r"muhaldim-sze3|he2-dab5 lu2 x \.\.\.)"),
    "consumption": ("subsistence", r"(?:sze erin2-e gu7-a|gu7-de3)"),
    "meal": ("subsistence", r"na-ap-ta2-num2"),
    "rites": ("ritual_or_festival", r"(?:siskur2 (?:\{d\}en-ki|uruda mu)|nig2-siskur2-ra|"
                                    r"sa2-du11 \{d\}nansze szesz-du3-a-ka)"),
    "memorial": ("ritual_or_festival", r"ki-a-nag (?:szabra|dam iszib)"),
    "festival": ("ritual_or_festival", r"(?:sa2-du11 )?nig2 ezem-ma .+"),
}


def applications(r, key):
    return [(e, link) for e in r["entries"] for link in e.get("purposes", [])
            if link["ref"] == key]


def binding(r, step):
    ix = local_index(r)
    p = ix[step["purpose"]]
    linked = applications(r, p["id"])
    keys = {p["id"], *p["entity_refs"], *p["evidence"], *step["basis"]}
    keys.update(ref for ref, _ in step.get("context", []))
    keys.update(v["id"] for e, link in linked for v in (e, link))
    claims = [q for q in r["qualifications"] if q["id"] in keys
              or any(t["record_id"] in keys for t in q["targets"])]
    keys.update(q["reasoning_ref"] for q in claims)
    return digest(encode([r["document"]["source_version"], [ix[k] for k in sorted(keys)], claims,
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, ix, lines, text, step):
    key, family = step["purpose"], step["reading"]
    p = ix[key]
    linked = applications(r, key)
    require(family in READINGS and p in r["document"]["purposes"] and p["category"] == "other"
            and linked and len(linked) == step["count"] and all(z["role"] == "purpose" for _, z in linked)
            and step["text"].strip() and binding(r, step) == step["pin"], "changed purpose or posting")
    result, pattern = READINGS[family]
    term, cue = p["native_term"], step["cue"]
    plain = re.sub(r"[<>#\[\]]", "", term)
    require(result == step["category"] and re.fullmatch(pattern, plain) and cue in p["evidence"]
            and ((" " + term + " ") in (" " + text[cue] + " ") or
                 term == "a2 lu2 hun-ga2" and text[cue] == "[" + term + "]"
                 and step.get("marks") == [["restored", 1, 4]]), "changed native purpose")
    span, = ix[cue]["spans"]
    n = span["line"]
    words = line_tokens(lines[n - 1])
    require(n == step["line"] and n > 0 and text[cue].split() ==
            words[span["token_start"]:span["token_end"]], "detached purpose evidence")
    protected = {key, *(link["id"] for _, link in linked)}
    for q in r["qualifications"]:
        if any(t["record_id"] in protected for t in q["targets"]):
            require(q["support"] == "well_supported" and "alternatives" not in q
                    and q["id"] in step["basis"], "unreviewed or disputed reading")
        require(not any(a["target"]["record_id"] in protected for op in
                        q.get("alternatives", {}).get("options", []) for a in op["assignments"]),
                "conditional purpose link")
    basis = [ix[k] for k in step["basis"]]
    require(all(q in r["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q for q in basis), "uncertain premise")
    materials = {obj["type_id"] for e, _ in linked for obj in e.get("items") or []}
    if family in {"ration", "loan"}:
        require("barley" in materials, "missing grain context")
    if family == "hire":
        require("barley" in materials or plain == "a2 lu2 hun-ga2"
                and any("wage subtotal" in ix[q["reasoning_ref"]]["text"] for q in basis),
                "missing hired labor payment basis")
    if family == "seed" and "barley" not in materials:
        require(plain in {"numun", "numun-sze3"} and "unclassified" in materials,
                "changed seed context")
    if family == "animals" and plain.startswith("ur-gi7"):
        require("bread" in materials, "missing bread for dogs")
    if family == "return":
        require(any((e.get("action") or {}).get("type") in {"return", "obligation"}
                    for e, _ in linked), "changed settlement")
    if family == "festival" and "#" in term:
        require(len(linked) == 1 and not linked[0][0].get("measurements")
                and any(dict(record_id=linked[0][0]["id"], field="/purposes") in q["targets"]
                        and q["support"] == "unresolved" for q in r["qualifications"]),
                "lost boundary on damaged festival caption")
    refs = list(dict.fromkeys([*p["evidence"], *(k for e, link in linked
                                               for obj in (e, link) for k in obj["evidence"])]))
    for ref, literal in step.get("context", []):
        require(text.get(ref) == literal, "changed parallel or context")
        if ref not in refs:
            refs.append(ref)
    conditions = {m[0] for m in step.get("marks", [])}
    require(("#" not in term or "damaged" in conditions) and
            (not re.search(r"\[[a-z0-9]", term) or "restored" in conditions),
            "lost reading condition")
    for cond, start, end in step.get("marks", []):
        require(cond in {"damaged", "restored"}
                and span["token_start"] <= start < end <= span["token_end"]
                and ("#" if cond == "damaged" else "[") in " ".join(words[start:end]),
                "changed reading condition")
    replaced = None
    for q in basis:
        note = ix[q["reasoning_ref"]]
        if "designation under other" in note["text"]:
            require(not replaced and family == "seed" and term == "sze-numun-sze3"
                    and q["targets"] == [dict(record_id=key, field="/category")]
                    and note["evidence_refs"] == [cue] and not note["premise_refs"]
                    and not any(note["id"] in a["premise_refs"] for a in r["reasoning"]),
                    "shared legacy assessment")
            replaced = (q, note)
    return p, result, refs, basis, replaced


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["purpose"] for s in plan}), "duplicate purpose decision")
    pending = [_check(record, ix, lines, text, step) for step in plan]
    b = RecordBuilder._for_edit(record, original, namespace="economic")
    edits = []
    for step, (p, result, refs, basis, replaced) in zip(plan, pending, strict=True):
        prior = p["category"]
        p["category"] = result
        edit = dict(id=p["id"], prior=prior, result=result)
        if replaced:
            q, note = replaced
            edit.update(assessment=q["id"], previous_reason=note["text"])
            note["text"] = step["text"]
        else:
            impact = ["meaning", "permitted_use"]
            opts = {}
            if step.get("marks"):
                impact.append("evidence_dependence")
                opts["reading_marks"] = []
                for cond, start, end in step["marks"]:
                    anchor = b.anchor(step["line"], start, end)
                    if anchor not in refs:
                        refs.append(anchor)
                    opts["reading_marks"].append(dict(condition=cond, evidence_ref=anchor))
            edit["assessment"] = b.qualify([dict(record_id=p["id"], field="/category")],
                "well_supported", impact, step["text"], refs,
                premise_refs=list(dict.fromkeys(q["reasoning_ref"] for q in basis)), **opts)
        edits.append(edit)
    return edits
