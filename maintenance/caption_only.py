"""Preserve caption and lost positions without unattested numerical expressions."""

from copy import deepcopy
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("caption_only", group="positions", key="entry")


def basis(record, index, plan):
    ids = {x["entry"] for x in plan["positions"]}
    ids.update(x["id"] for x in plan["claims"])
    ids.update(x["id"] for x in plan["notes"] if not x.get("new"))
    ids.update(x["id"] for x in plan.get("roles", ()))
    ids.update(plan["removed"])
    ids.update(plan.get("dependencies", ()))
    for claim in plan["claims"]:
        ids.add(index[claim["id"]]["reasoning_ref"])
    for position in plan["positions"]:
        ids.update(position["anchors"])
    return digest(encode([record["document"]["source_id"],
                          {key: index[key] for key in sorted(ids)}]))


def _check_position(position, index, evidence, lines):
    eid = position["entry"]
    entry = index[eid]
    n = position["line"]
    words = " ".join(line_tokens(lines[n - 1]))
    require(words == position["words"], f"{eid}: changed line {n}")
    for anchor in position["anchors"]:
        spans = index[anchor]["spans"]
        require(all(span["line"] == n for span in spans)
                and evidence[anchor] in words, f"{eid}: changed anchor {anchor}")
    measure, = entry["measurements"]
    require(measure["id"] == position["measure"] and measure["adopted"] is None
            and measure["subject_ref"] == position["subject"], f"{eid}: changed amount")
    terms = measure["expression"]["terms"]
    require(terms and all(t["number"] is None and t["unit"] is None for t in terms),
            f"{eid}: surviving component")
    require({a for term in terms for a in term["evidence"]} == set(position["anchors"]),
            f"{eid}: changed operand evidence")
    mode = position["mode"]
    require(mode in ("caption", "gap", "subject", "hold"), f"{eid}: unknown scope")
    if mode in ("caption", "gap"):
        require(entry["items"] is None or len(entry["items"]) == 1,
                f"{eid}: unrelated subject")
    if mode == "hold":
        return
    if mode == "caption":
        del entry["measurements"], entry["items"]
    elif mode == "gap":
        entry.update(items=None, measurements=None)
    elif position["unreadable"]:
        entry["measurements"] = None
    else:
        del entry["measurements"]


def _update_claims(record, index, plan):
    """Retarget the assessment or drop only its obsolete targets."""
    for change in plan["claims"]:
        key = change["id"]
        claim = index[key]
        require(claim in record["qualifications"] and "alternatives" not in claim,
                f"{key}: conditional or missing assessment")
        if change.get("retire"):
            record["qualifications"].remove(claim)
            continue
        for path in change.get("omit", ()):
            require(path in claim, f"{key}: missing field {path}")
            del claim[path]
        for target in change.get("remove", ()):
            require(target in claim["targets"], f"{key}: lost scope")
            claim["targets"].remove(target)
        for target in change.get("add", ()):
            require(target not in claim["targets"], f"{key}: duplicate target")
            claim["targets"].append(target)
        require(claim["targets"], f"{key}: empty scope")
        claim.update(change.get("values", {}))
    for note in plan["notes"]:
        key = note["id"]
        if note.get("new"):
            require(key not in index, f"{key}: duplicate note")
            record["reasoning"].append(dict(id=key, premise_refs=[],
                                             text=note["text"], evidence_refs=note["refs"]))
        elif note.get("retire"):
            record["reasoning"].remove(index[key])
        else:
            index[key].update(text=note["text"], evidence_refs=note["refs"])


def repair(record, plan, original):
    doc = record["document"]
    require(digest(original) == doc["source_version"]["sha256"], "changed original")
    evidence, lines = _witness(doc, original)
    index = local_index(record)
    positions = plan["positions"]
    require(positions and len({p["entry"] for p in positions}) == len(positions),
            "empty or duplicate position")
    require(digest(encode({k: v for k, v in plan.items() if k != "seal"})) == plan["seal"],
            "changed decision ledger")
    require(basis(record, index, plan) == plan["basis"], "changed claim or heading")
    draft = deepcopy(record)
    updated = local_index(draft)
    for position in positions:
        _check_position(position, updated, evidence, lines)
    _update_claims(draft, updated, plan)
    for role in plan.get("roles", ()):
        obj = updated[role["id"]]
        for field in role.get("omit", ()):
            del obj[field]
        obj.update(role["values"])
    final = local_index(draft)
    retired = sorted(index.keys() - final.keys())
    require(retired == plan["removed"], "unexpected retirement")
    require(not any(a["record_id"] in retired for q in draft["qualifications"]
                    for a in q["targets"]), "unresolved old target")
    require(not any(k in retired for reason in draft["reasoning"]
                    for k in reason["premise_refs"]), "removed premise")
    require(not any(q["reasoning_ref"] in retired for q in draft["qualifications"]),
            "removed shared reason")
    require(digest(encode([doc["source_id"], final_claims(final, plan)])) == plan["result"],
            "changed decision")
    for key in ("entries", "qualifications", "reasoning", "mentions"):
        if key in draft:
            record[key] = draft[key]
    return [dict(id=p["entry"], line=p["line"], mode=p["mode"], measure=p["measure"],
                 retired=retired if i == 0 else [])
            for i, p in enumerate(positions)]


def final_claims(index, plan):
    ids = {p["entry"] for p in plan["positions"]}
    ids.update(n["id"] for n in plan["notes"])
    ids.update(q["id"] for q in plan["claims"])
    ids.update(r["id"] for r in plan.get("roles", ()))
    return {key: index[key] for key in sorted(ids) if key in index}
