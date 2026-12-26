"""Identify existing native captions independently attested in the exact ATF.

Callers must preserve the old editorial label and complete version bindings.
No role, account interpretation or documentary equivalence is inferred here.
"""

import re

from . import _witness


# Observable English words in the released free-text captions. This is a
# conservative screen for editorial text, never a vocabulary of relation types.
_EDITORIAL = frozenset("""
account accounts actual adjacent administrative affiliation aggregate allocation
allowance amount amounts animal area assessment assignment associated association
attribution authority balance barley basis beneficiary block bounded branch broken
calculation caption captions category cattle charge class classification clause
closing coefficient cohort collective commodity comparison complete confirmation
container content context continuation count counted counterpart counts credit custody
cycle damaged date day debit deficit deposit designation detail discharge distinction
document documentary duty economic editorial entry equivalent evidence excess
expenditure extent family farmer field filiation flour fodder food fragment
fragmentary gift grain granary group headcount heading held holder homonym house
household incoming inferred institution institutional intermediary inventory issue
issued journey labor land layer legend livestock loading loan local location loss lost
marker mass material measured membership month monthly name named native nominal
object occasion occupation office opening orchard origin outgoing ownership panel
partition party payment people period person personnel phase physical place ploughman
population posting postings preceding price profile prospective provision purpose
qualification qualifier quantity rate ration recap receipt receiver reference
referenced register registered relation remainder repayment replacement residual
responsibility restored role roster route royal salary schedule scope scoped seal
sealed sealer section service sheep shortfall silver source standing statement status
stock subaccount subject subsistence substitution subtotal supervision supervisor
surplus survey surviving tablet task textile time title total transaction transfer
unit unresolved value vessel weight witness wool work worker workforce
""".split())
_WORD = re.compile(r"(?<![a-z0-9])[a-z]+(?![a-z0-9])")
_NUMBER = re.compile(r"(?:[0-9nx]+(?:/[0-9nx]+)?\([^()]+\))")
_USE_LIMIT = re.compile(
    r"\b(?:no|not|never|avoid|except|unless|without|only|rather|cannot|"
    r"non.?additive|withhold|uncertain|unresolved|ambiguous|candidate|"
    r"held|excluded|overlap|alternative|possible|restriction)\b", re.I,
)
_MARKS = str.maketrans("", "", "[]<>#?!")


def _caption(label, term, anchors):
    if not term or label == term or label == "metrological_standard":
        return False
    # Compare complete selected lines, allowing the V1 space/LF join variants.
    phrase = " ".join(term.split())
    evidence = " ".join(" ".join(text.split()) for text in anchors)
    if not phrase or f" {phrase} " not in f" {evidence} ":
        return False
    if not re.search("[a-wy-zA-WY-Z]", _NUMBER.sub("", phrase)):
        return False
    if re.search(r"(?:^|\s)[#@$&]", phrase) or _USE_LIMIT.search(label.replace("_", " ")):
        return False
    # Keep a shorter native selection, or a conservative reading, unchanged.
    old = " ".join(label.split())
    if old.translate(_MARKS) in evidence.translate(_MARKS):
        return False
    # English markers have to be absent from the source phrase itself.
    words = set(_WORD.findall(old.lower())) - set(_WORD.findall(evidence.lower()))
    return bool(words & _EDITORIAL)


_DESCRIPTORS = _EDITORIAL | set("""
accountable administrator assertion beer building dairy death divine donation donor
female for keeper of officer patron ploughing provenance taker weaver
""".split())


def _native_prefix(label, anchors):
    """Strip a descriptive tail only when the author supplied the native prefix."""
    if _USE_LIMIT.search(label.replace("_", " ")):
        return None
    words = label.split()
    for i in range(len(words) - 1, 0, -1):
        prefix = " ".join(words[:i]).rstrip(":,")
        tail = " ".join(words[i:]).lower()
        # A discontinuous native phrase or a gloss containing more native
        # material cannot be split reliably. Never translate or restore it.
        if not re.fullmatch(r"[a-z /,–—-]+", tail):
            return None
        terms = set(re.findall("[a-z]+", tail))
        if not terms:
            continue
        if not terms <= _DESCRIPTORS:
            return None
        if not re.search(r"[a-zA-Z].*[0-9{}-]", prefix):
            continue
        if any(f" {prefix} " in f" {' '.join(anchor.split())} " for anchor in anchors):
            return prefix
    return None


def _targeted(record):
    """Leave assessed captions and possible changes to either field alone."""
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["field"] == "/native_label":
                yield target["record_id"]
            elif q["support"] != "well_supported" and target["field"] in {
                "/role", "/type", "/value", "/value/native_term",
            }:
                yield target["record_id"]
        for option in q.get("alternatives", {}).get("options", []):
            for assignment in option["assignments"]:
                target = assignment["target"]
                if target["field"] in {"/role", "/type", "/value", "/value/native_term", "/native_label"}:
                    yield target["record_id"]


def _objects(record):
    for i, relation in enumerate(record["relations"]):
        if relation["type"] == "unclassified":
            yield f"/relations/{i}", relation
    for i, entry in enumerate(record["entries"]):
        action = entry.get("action")
        if action and action.get("native_label"):
            yield f"/entries/{i}/action", action
        for j, link in enumerate(entry.get("participants", [])):
            if link.get("native_label"):
                yield f"/entries/{i}/participants/{j}", link


def repair_labels(record, original: bytes) -> list[tuple[str, str, str, str]]:
    """Update a successor in place and return every change for the version ledger.

    Attribute relations may have a separately selected native term. For
    binary relations, actions and participants, require an exact native
    prefix in both the authored label and a single selected evidence span.
    """
    objects = list(_objects(record))
    if not objects:
        return []
    evidence, _ = _witness(record["document"], original)
    unavailable = set(_targeted(record))
    changes = []
    for path, obj in objects:
        label = obj.get("native_label")
        if not label or obj["id"] in unavailable or label == "metrological_standard":
            continue
        anchors = [evidence[key] for key in obj["evidence"]]
        value = obj.get("value")
        if value:
            term = value["native_term"]
            if not _caption(label, term, anchors):
                continue
            why = "The existing native term reproduces a phrase in this relation’s own evidence."
        else:
            term = _native_prefix(label, anchors)
            if not term:
                continue
            why = "The caption begins with this exact native phrase in the cited evidence."
        why += " Preserve the earlier editorial caption in the change history."
        changes.append((path + "/native_label", label, term, why))
        obj["native_label"] = term
    return changes
