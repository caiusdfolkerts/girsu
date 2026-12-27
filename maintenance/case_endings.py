"""Replay inspected personal name boundaries on one exact reconciled version.

Each evidence row is [source ID, prior digest, selections]. A selection gives
the mention ID, prior key, lexical key, evidence IDs and the construction that
supports the boundary. The caller checks the prior digest before any pass.
"""

from functools import cache
from pathlib import Path
import re

from .storage import canonical, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


@cache
def decisions():
    path = Path(__file__).with_name("evidence") / "case_endings.jsonl"
    result = {}
    with path.open("rb") as stream:
        for raw in stream:
            sid, version, plan = canonical(raw)
            require(sid not in result and plan, f"{sid}: conflicting or empty name plan")
            require(len({item[0] for item in plan}) == len(plan),
                    f"{sid}: repeated name selection")
            result[sid] = version, plan
    return result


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


def repair(record, plan, original):
    """Retain literals, links and prior assessments. Add a narrow, positive boundary claim."""
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    links = {p["id"]: p for entry in record["entries"] for p in entry.get("participants", [])}
    blocked = {t["record_id"] for q in record["qualifications"]
               if q["support"] != "well_supported" or "alternatives" in q
               for t in q["targets"]}
    pending = []
    for item in plan:
        key, old, new, refs, _ = item
        mention = index[key]
        claim, reason = "q_case_" + key, "reason_case_" + key
        if mention["search_form"] == new and claim in index and reason in index:
            continue
        require(mention["search_form"] == old and claim not in index and reason not in index,
                f"{key}: changed key or conflicting assessment ID")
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
