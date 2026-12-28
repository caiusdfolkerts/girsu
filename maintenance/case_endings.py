"""Replay assessed name boundaries on one exact reconciled version.

Each evidence row is [source ID, prior digest, selections]. A selection gives
the mention ID, prior key, lexical key, evidence IDs and the construction that
supports the boundary. The caller checks the prior digest before any pass.
"""

import re

from .storage import decisions_for, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("case_endings", key=0)


# The non-source constructions require a separately written local stem. These
# phrases describe the inspected evidence, not a rule for parsing new names.
_CONTEXT = {
    "mu": ("sze3", "the enclosing mu ... -sze3 phrase"),
    "dumu": ("me", "the plural dumu statement with multiple child links"),
    "kin": ("ke4", "the kinship construction"),
    "szu": ("ke4", "the subject of szu ba-ti"),
    "tum3": ("ke4", "the actor expression with tum3-dam"),
    "gi": ("ra", "the dative phrase before confirmation"),
    "szum": ("ra", "the dative phrase with su-su-de3 ba-szum2"),
    "ki": ("ka", "the local ki ... -ka i3-gal2 construction"),
    "ARAD2": ("ka", "the possessive ARAD2 construction"),
}


def _reason(item, index, evidence, lines, links, blocked):
    key, old, new, refs, scope = item
    mention = index[key]
    require(mention["kind"] == "person" and key not in blocked,
            f"{key}: uncertain or non-person mention")
    literal = mention["literal"]
    require(mention["evidence"] == refs[:1] and evidence[refs[0]] == literal,
            f"{key}: changed literal")
    span, = index[refs[0]]["spans"]
    line = span["line"]
    tokens = line_tokens(lines[line - 1])
    pos = span["token_start"]
    require(span["token_end"] == pos + 1 and tokens[pos] == literal
            and conservative_search_form(literal) == old
            and not re.search(r"\?|\.\.\.|(?:^|-)x(?:-|$)", literal),
            f"{key}: unsupported name boundary")
    if scope.startswith("source:"):
        link_id = scope.split(":", 1)[1]
        link = links[link_id]
        require(link_id not in blocked and link["role"] == "source" and link["ref"] == key
                and tokens[-2:] == ["ki", literal] and pos == len(tokens) - 1
                and any(ref in link["evidence"] and "ki " + literal in evidence[ref]
                        for ref in refs[1:]), f"{key}: changed source phrase")
        suffix = "ta"
        text = f"L{line} ki {literal} marks the source on {link_id}."
    else:
        suffix, context = _CONTEXT[scope]
        require(new in (evidence[ref] for ref in refs[1:]) and
                " ".join(tokens) in (evidence[ref] for ref in refs),
                f"{key}: missing local comparison")
        text = f"L{line} {literal} occurs in {context}. The separate spelling {new} supports the stem."
    require(new and old == new + "-" + suffix and old != "tul2-ta",
            f"{key}: changed ending or lexical -ta")
    return f"{text} Only the final -{suffix} falls outside the lexical key {new}."


def _direction(item, index, evidence, endpoints, blocked, qualified, kind):
    key, old, new, refs, representative = item
    obj = index[key]
    anchor, = obj["evidence"]
    span, = index[anchor]["spans"]
    links = [p for p in endpoints if p["ref"] == key]
    require(obj["kind"] == kind and key not in blocked | qualified
            and evidence[anchor] == obj["literal"] == conservative_search_form(old) == old
            and "character_start" not in span and refs[0] == anchor,
            f"{key}: changed or qualified {kind}")
    roles = {"ta": "source"} if kind == "institution" else {"ta": "origin", "sze3": "destination"}
    role = roles.get(old.rsplit("-", 1)[-1])
    require(role and links and representative == links[0]["id"]
            and all(p["role"] == role and p["id"] not in blocked for p in links)
            and all(any(old in evidence[x] for x in p["evidence"]) for p in links)
            and set(refs) == {anchor, *(x for x in links[0]["evidence"] if old in evidence[x])},
            f"{key}: changed direction or scope")
    stem, _, suffix = old.rpartition("-")
    excluded = ("-ta", "-sze3") if kind == "institution" else ("-ka", "-ma", "-ta", "-sze3")
    require(new and new == stem and not new.endswith(excluded),
            f"{key}: unsupported {kind} boundary")
    return (f"L{span['line']} {old} marks the {role} on {representative}. "
            f"The outer -{suffix} marks direction. The {kind} key retains {new}.")


def repair(record, plan, original, *, endpoint=None):
    """Retain literals, links and prior assessments. Add a narrow, positive boundary claim."""
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    links = {p["id"]: p for entry in record["entries"] for p in entry.get("participants", [])}
    blocked = {t["record_id"] for q in record["qualifications"]
               if q["support"] != "well_supported" or "alternatives" in q
               for t in q["targets"]}
    if endpoint:
        field = "participants" if endpoint == "institution" else "places"
        endpoints = [p for e in record["entries"] for p in e.get(field) or []]
        qualified = {t["record_id"] for q in record["qualifications"]
                     for t in q["targets"] if t["field"] == "/search_form"}
    pending = []
    for item in plan:
        key, old, new, refs, _ = item
        mention = index[key]
        claim, reason = "q_case_" + key, "reason_case_" + key
        if mention["search_form"] == new and claim in index and reason in index:
            continue
        require(mention["search_form"] == old and claim not in index and reason not in index,
                f"{key}: changed key or conflicting assessment ID")
        if endpoint:
            text = _direction(item, index, evidence, endpoints, blocked, qualified, endpoint)
        else:
            text = _reason(item, index, evidence, lines, links, blocked)
        pending.append((key, old, new, refs, claim, reason, text))

    changes = []
    for key, old, new, refs, claim, reason, text in pending:
        index[key]["search_form"] = new
        record["qualifications"].append(dict(
            id=claim, targets=[dict(record_id=key, field="/search_form")],
            support="well_supported", impact=["meaning", "evidence_dependence"],
            reasoning_ref=reason))
        record["reasoning"].append(dict(id=reason, evidence_refs=refs, premise_refs=[], text=text))
        changes.append(dict(id=key, prior=old, new=new, assessment=claim))
    return changes


def place_keys(record, plan, original):
    return repair(record, plan, original, endpoint="place")


def institutions(record, plan, original):
    return repair(record, plan, original, endpoint="institution")
