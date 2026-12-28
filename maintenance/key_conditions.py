"""Carry literal sign conditions into an already adopted local spelling."""
import re
from collections import Counter

from .storage import decisions_for, require
from .validator import _notation, _witness, conservative_search_form, local_index


def decisions():
    return decisions_for("key_conditions", key=0)


def _conditioned(literal, spelling):
    """Only signs internal to the selected key, never a case ending on its own."""
    if not spelling or not re.search(r"[?#<!\[]", literal):
        return None
    if "<<" in literal or ">>" in literal or any(sign in literal for sign in "⸢⸣⌈⌉"):
        return None
    if re.search(r"(?<![A-Za-z0-9_])(?:x|n)(?![A-Za-z0-9_])|\.\.\.|…", literal):
        return None
    if not re.fullmatch(r"(?:[^\[\]<>]|\[[^\[\]<>]+\]|<[^\[\]<>]+>)+", literal):
        return None
    full = conservative_search_form(literal)
    if full != spelling:
        lexical, _, ending = literal.rpartition("-")
        if ending not in {"ta", "sze3", "me", "ra", "e"} or conservative_search_form(lexical) != spelling:
            return None
        literal = lexical
    return [mark for mark in ("damaged", "restored", "queried", "editorial_correction")
            if _notation(mark, None, literal, None)]


def candidates(record, original):
    index = local_index(record)
    text, _ = _witness(record["document"], original)
    claims = Counter(t["record_id"] for q in record["qualifications"] for t in q["targets"]
                     if t["field"] == "/search_form")
    mentions = {m["id"]: m for m in record["mentions"]}
    for q in record["qualifications"]:
        if (len(q["targets"]) != 1 or q["support"] != "well_supported" or q.get("reading_marks")
                or "alternatives" in q or "null_reason" in q):
            continue
        target, = q["targets"]
        key = target["record_id"]
        if target["field"] != "/search_form" or key not in mentions or claims[key] != 1:
            continue
        m = mentions[key]
        if len(m["evidence"]) != 1:
            continue
        ref, = m["evidence"]
        if ref not in text or text[ref] != m["literal"]:
            continue
        spans = index[ref]["spans"]
        if len(spans) != 1 or spans[0]["token_end"] != spans[0]["token_start"] + 1:
            continue
        point, = spans
        cited = index[q["reasoning_ref"]]["evidence_refs"]
        if ref not in cited and not any(
                "character_start" not in span and span["line"] == point["line"]
                and span["token_start"] <= point["token_start"] < span["token_end"]
                for anchor in cited for span in index[anchor]["spans"]):
            continue
        conditions = _conditioned(m["literal"], m["search_form"])
        if conditions:
            yield [q["id"], key, ref, m["literal"], m["search_form"], conditions]


def repair(record, plan, original):
    available = {step[0]: step for step in candidates(record, original)}
    require(plan and all(available.get(step[0]) == step for step in plan)
            and len({step[0] for step in plan}) == len(plan), "changed or disputed spelling evidence")
    index = local_index(record)
    edits = []
    for qid, key, ref, _, _, conditions in plan:
        claim = index[qid]
        marks = [dict(evidence_ref=ref, condition=c) for c in conditions]
        claim["reading_marks"] = marks
        # A trace of damage by itself need not make the adopted reading depend on a proposal.
        if conditions != ["damaged"] and "evidence_dependence" not in claim["impact"]:
            claim["impact"].append("evidence_dependence")
        edits.append(dict(id=qid, mention=key, marks=marks))
    return edits
