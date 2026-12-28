"""Reassess specifically reviewed local designations at their existing mention scope."""

import re
from copy import deepcopy

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, local_index


def decisions():
    return decisions_for("caption_assessments", key="mention")


def _binding(record, index, step, literals):
    key = step["mention"]
    objects = [index[k] for k in [key, *step["parallels"]]]
    targets = {obj["id"] for obj in objects}
    claims = [q for q in record["qualifications"]
              if any(t["record_id"] in targets for t in q["targets"])]
    notes = [index[q["reasoning_ref"]] for q in claims]
    refs = {ref for n in notes for ref in n["evidence_refs"]}
    refs.update(ref for m in objects for ref in m["evidence"])
    refs.update(mark["evidence_ref"] for q in claims for mark in q.get("reading_marks", []))
    refs.update(step["context"])
    source = record["document"]
    return digest(encode([source["source_id"], source["source_version"], objects, claims, notes,
                          [[index[ref], literals[ref]] for ref in sorted(refs)]]))


def _marks(span, literal):
    """Anchor a bracketed name segment, a damaged sign or a gap on its actual token."""
    tokens = literal.split()
    start = span["token_start"]
    for pos, token in enumerate(tokens):
        at = start + pos
        if "#" in token:
            yield span["line"], at, at + 1, "damaged"
        if "?" in token:
            yield span["line"], at, at + 1, "queried"
        if re.search(r"\bx\b|\.\.\.", token):
            yield span["line"], at, at + 1, "unreadable"
        if "[" in token and not re.search(r"\bx\b|\.\.\.", token):
            stop = pos + 1
            while stop < len(tokens) and "]" not in tokens[stop - 1]:
                stop += 1
            if "]" in tokens[stop - 1] and not re.search(r"\bx\b|\.\.\.", " ".join(tokens[pos:stop])):
                yield span["line"], at, start + stop, "restored"


def _check(record, index, literals, step):
    key = step["mention"]
    m, q = index[key], index[step["claim"]]
    note = index[q["reasoning_ref"]]
    target = dict(record_id=key, field="/search_form")
    require(m in record["mentions"] and m["kind"] in {"place", "institution", "deity", "person"}
            and m["search_form"] is None and q["support"] == "unresolved"
            and q["null_reason"] == "unreadable" and q["targets"] == [target]
            and not q.get("alternatives") and not note["premise_refs"]
            and not note.get("supporting_evidence_refs")
            and [a for a in record["qualifications"] if target in a["targets"]] == [q]
            and [a for a in record["qualifications"] if a["reasoning_ref"] == note["id"]] == [q]
            and step["text"].strip() and step["text"] != note["text"]
            and _binding(record, index, step, literals) == step["binding"],
            f"{key}: changed or shared designation assessment")
    anchor, = m["evidence"]
    span, = index[anchor]["spans"]
    literal = m["literal"]
    require(literals[anchor] == literal and "character_start" not in span
            and len(literal.split()) == span["token_end"] - span["token_start"],
            f"{key}: changed lexical extent")
    marks = list(_marks(span, literal))
    loss = any(mark[3] == "unreadable" for mark in marks)
    value = step["value"]
    if value is not None:
        require(not loss and not q.get("reading_marks")
                and not re.search(r"[?!<>]|[.]{2,}", literal)
                and value == conservative_search_form(literal)
                and any(mark[3] in {"damaged", "restored"} for mark in marks)
                and ("[" not in literal or step["parallels"]),
                f"{key}: unsupported complete spelling")
        for other in step["parallels"]:
            p = index[other]
            require(p in record["mentions"] and p is not m and p["kind"] == m["kind"]
                    and p["literal"] == literals[p["evidence"][0]]
                    and conservative_search_form(p["literal"]) in {value, "a-sza3 " + value}
                    and p["search_form"] in {None, value, "a-sza3 " + value}
                    and not re.search(r"\bx\b|\.\.\.|[?!<>]", p["literal"]),
                    f"{key}: changed parallel spelling")
    else:
        require(m["kind"] != "person" and step["null_reason"] in {"unreadable", "unresolved"}
                and (step["null_reason"] != "unreadable" or loss),
                f"{key}: missing local reason for withholding")
    return m, q, note, marks


def repair(record, plan, original):
    literals, _ = _witness(record["document"], original)
    index = local_index(record)
    require(plan and len({step["mention"] for step in plan}) == len(plan),
            "missing or repeated caption decision")
    checked = [_check(record, index, literals, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="caption")
    changes = []
    for step, (m, q, note, marks) in zip(plan, checked, strict=True):
        edit = dict(id=m["id"], claim=q["id"], before=deepcopy([m, q, note]))
        if step["value"] is None:
            q["null_reason"] = step["null_reason"]
        else:
            m["search_form"] = step["value"]
            q["support"] = "well_supported"
            del q["null_reason"]
            record["document"]["important_uncertainty"].remove(q["id"])
        if "evidence_dependence" not in q["impact"]:
            q["impact"].append("evidence_dependence")
        refs = [*note["evidence_refs"], *m["evidence"], *step["context"]]
        for other in step["parallels"]:
            refs.extend(index[other]["evidence"])
        for line, first, stop, condition in marks:
            ref = editor.anchor(line, first, stop)
            mark = dict(evidence_ref=ref, condition=condition)
            if mark not in q.setdefault("reading_marks", []):
                q["reading_marks"].append(mark)
            refs.append(ref)
        note["evidence_refs"] = list(dict.fromkeys(refs))
        note["text"] = step["text"]
        edit["after"] = deepcopy([m, q, note])
        changes.append(edit)
    return changes
