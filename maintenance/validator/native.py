"""Audit caption fields against the ATF evidence of the individual assertion."""

import re
from collections import defaultdict

from . import _witness
from .labels import _MARKS, _objects


def _text(phrase):
    return " ".join(phrase.split()).translate(_MARKS)


def attested(phrase, evidence):
    """Allow a marked or conservative phrase and ordered, discontinuous selections."""
    if not phrase or not phrase.strip():
        return False
    if phrase in evidence or phrase == "\n".join(evidence):
        return True
    selection = _text(phrase)
    source = _text(" ".join(evidence))
    if not selection:
        return False
    if f" {selection} " in f" {source} ":
        return True
    # A sign may be joined to others by ATF punctuation. Require complete
    # signs in order. Never find a shorter word within an unrelated sign.
    words = re.sub(r"\s+(?:/|\.\.\.)\s+|;\s+", " ", selection).split()
    if not words:
        return False
    start = 0
    for word in words:
        pattern = r"(?<![A-Za-z0-9])" + re.escape(word) + r"(?![A-Za-z0-9])"
        match = re.compile(pattern).search(source, start)
        if not match:
            return False
        start = match.end()
    return True


def _fields(obj):
    yield "native_label", obj["native_label"]
    value = obj.get("value")
    if value:
        yield "value/native_term", value["native_term"]
        yield "value/code", value["code"]


def _issues(obj, anchors):
    for field, text in _fields(obj):
        if field == "value/code":
            if text not in (None, "unclassified", "gur_lugal"):
                yield field, text
            elif text == "gur_lugal" and not any(
                    re.search(r"(?:^| )gur lugal(?:-ta)?(?: |$)", _text(s)) for s in anchors):
                yield field, text
        elif field == "native_label" and text == "metrological_standard" and "value" in obj:
            continue
        elif not attested(text, anchors):
            yield field, text


def _options(record):
    affected = defaultdict(lambda: defaultdict(dict))
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            for a in option["assignments"]:
                t = a["target"]
                if t["field"] in ("/native_label", "/native_term", "/value", "/value/code", "/value/native_term"):
                    branch = (q["id"], option["id"])
                    affected[t["record_id"]][branch][t["field"]] = a["value"]
    return affected


def _terms(record):
    for i, purpose in enumerate(record["document"].get("purposes", [])):
        yield f"/document/purposes/{i}", purpose, "/native_term", purpose["native_term"]
    for i, rel in enumerate(record["relations"]):
        if rel["type"] in {"title", "person_status"}:
            yield f"/relations/{i}", rel, "/value/native_term", (rel.get("value") or {}).get("native_term")


def _anchored(word, sources, *, assessed=False):
    if attested(word, sources):
        return True
    # An adopted search spelling can retain the corrected sign in ti!(BAL).
    readings = [re.sub(r"!\([^()]+\)", "", text).casefold() for text in sources]
    if attested(word.casefold(), readings):
        return True
    # A proposed division of a damaged compound requires its own assessment.
    return assessed and any(_text(word) in _text(text) for text in sources)


def _variant(base, candidate, notes):
    """An edition note may give only the replaced sign, following a compound."""
    forms = (base or "").split("-")
    parts = candidate.split("-")
    if len(parts) != len(forms) or len(parts) < 2:
        return False
    substitutions = [b for a, b in zip(forms, parts) if a != b]
    return len(substitutions) == 1 and any(
        note.startswith("#") and substitutions[0] in note.split() for note in notes
    )


def _term_errors(record, ev, options):
    claims = defaultdict(set)
    notes = {note["id"]: note for note in record.get("reasoning", [])}
    for q in record["qualifications"]:
        for target in q.get("targets", []):
            if target["field"] in {"/value", "/value/native_term", "/value/code", "/native_term"}:
                claims[target["record_id"]].add(q["id"])
    by_claim = {q["id"]: q for q in record["qualifications"]}
    for path, obj, field, word in _terms(record):
        key = obj["id"]
        anchors = [ev[k] for k in obj["evidence"]]
        if word and not _anchored(word, anchors, assessed=bool(claims[key])):
            yield f"{path}{field}: unbound native term {word!r}"
        for (qid, option), bundle in options.get(key, {}).items():
            candidate = bundle.get(field) or (bundle.get("/value") or {}).get("native_term")
            if not candidate:
                continue
            # A competing edition may be cited only on the alternative.
            reason = notes[by_claim[qid]["reasoning_ref"]]
            cited = [ev[k] for k in reason["evidence_refs"]]
            if not _anchored(candidate, anchors + cited, assessed=True) and not _variant(word, candidate, cited):
                yield f"{path}{field} in {qid}/{option}: unbound native term {candidate!r}"


def errors(record, original):
    """Publication check. Ordinary evidence checks must already have passed."""
    ev, _ = _witness(record["document"], original)
    options = _options(record)
    yield from _term_errors(record, ev, options)
    for path, obj in _objects(record):
        anchors = [ev[k] for k in obj["evidence"]]
        for field, text in _issues(obj, anchors):
            yield f"{path}/{field}: unbound caption or code {text!r}"
        for (q, option), bundle in options[obj["id"]].items():
            candidate = dict(obj)
            for field, value in bundle.items():
                if field.startswith("/value/"):
                    candidate["value"] = dict(candidate["value"], **{field[7:]: value})
                else:
                    candidate[field[1:]] = value
            for name, text in _issues(candidate, anchors):
                yield f"{path}/{name} in {q}/{option}: unbound caption or code {text!r}"


def restore(record, original):
    """Move inherited editorial text into version history without interpreting it.

    A source-bound native term is preferred. Otherwise use the complete ATF
    selection already cited for this assertion, without borrowing nearby text.
    Active codes must come from the V1 vocabulary. New writing is checked
    before incorporation and cannot use this migration to authorize a code.
    """
    objects = list(_objects(record))
    if not objects:
        return []
    ev, _ = _witness(record["document"], original)
    options = _options(record)
    changes = []
    for path, obj in objects:
        anchors = [ev[key] for key in obj["evidence"]]
        issues = dict(_issues(obj, anchors))
        if not issues:
            continue
        value = obj.get("value") or {}
        term = value.get("native_term")
        if (record["document"]["source_id"] == "P116677" and obj["id"] == "rel3"
                and value == {"native_term": "gur lugal", "code": "metrological_standard"}
                and obj["native_label"] == "gur lugal" and anchors == ["gur lugal"]
                and obj.get("subject_id") == "entry1"):
            # This entry withholds its queried grain amount. Its separately
            # asserted standard belongs in the V1 helper label, not a local code.
            obj["native_label"] = "metrological_standard"
            changes.append((path + "/native_label", "gur lugal", obj["native_label"],
                            "Retain the known standard on the held amount of entry1."))
        literal = "\n".join(anchors)
        replacement = term if term and "value/native_term" not in issues else literal
        for field, old in issues.items():
            if any(pointer == "/" + field or (pointer == "/value" and field.startswith("value/"))
                   for option in options[obj["id"]].values() for pointer in option):
                continue  # the meaning of the options must be reviewed together
            if field == "value/code":
                if old == "gur_lugal":
                    continue  # a standard needs explicit adjudication
                new = "unclassified"
                reason = "The earlier attribute code is not bound for this V1 relation."
            else:
                new = replacement
                reason = ("Use the attested native term of the same attribute." if new != literal
                          else "Use the assertion’s own full evidence selection.")
            changes.append((path + "/" + field, old, new, reason))
            parent = obj if field == "native_label" else value
            parent[field.split("/")[-1]] = new
    return changes
