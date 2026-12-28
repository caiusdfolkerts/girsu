"""Restrict a pronominal kin caption to its documentary context."""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("family_panels", key="relation")


def _prepare(record, ix, lines, step):
    key = step["relation"]
    relation = ix[key]
    q = ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    scopes = [ix[k] for k in relation["scope_refs"]]
    require(relation in record["relations"] and relation["type"] == "child_of"
            and relation["object_id"] is None and len(scopes) >= 2
            and all(entry in record["entries"] for entry in scopes)
            and len({entry["part_id"] for entry in scopes}) == 1,
            f"{key}: changed kin context")
    require(q["support"] == "unresolved" and "alternatives" not in q
            and "permitted_use" in q["impact"]
            and all(t["record_id"] == key for t in q["targets"])
            and {t["field"] for t in q["targets"]} == (
                {"/subject_id", "/object_id"} if relation["subject_id"] is None else {"/object_id"}
            ), f"{key}: changed unresolved endpoints")
    require(not any(t["record_id"] == key and t["field"] == "/scope_refs"
                    for other in record["qualifications"] for t in other["targets"]),
            f"{key}: existing scope assessment")
    require(digest(encode([relation, q, note, scopes])) == step["pin"],
            f"{key}: changed household assessment")
    anchor, = relation["evidence"]
    span, = ix[anchor]["spans"]
    n = span["line"]
    words = line_tokens(lines[n - 1])
    marker = words[-1]
    require(n == step["line"] and marker == step["marker"]
            and re.fullmatch(r"(?:dumu#?-ni(?:-me)?#?|\[dumu-ni\]-me)", marker)
            and span["token_end"] == len(words)
            and anchor in note["evidence_refs"], f"{key}: changed filiative wording")
    positions = [sorted({z["line"] for ref in entry["evidence"] for z in ix[ref]["spans"]})
                 for entry in scopes]
    require(all(pos and all(n - 8 <= i <= n for i in pos) for pos in positions)
            and max(max(pos) for pos in positions) >= n - 1, f"{key}: changed local block")
    if relation["subject_id"] is not None:
        require(marker.rstrip("#") == "dumu-ni" and len([
                p for e in scopes for p in (e.get("participants") or [])
                if p.get("ref") == relation["subject_id"]
                and n in {z["line"] for ref in e["evidence"] for z in ix[ref]["spans"]}
            ]) == 1, f"{key}: changed singular posting")
    refs = list(dict.fromkeys([*note["evidence_refs"],
            *(ref for entry in scopes for ref in entry["evidence"])]))
    return key, refs, note["id"]


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({step["relation"] for step in plan}), "duplicate family panels")
    pending = [_prepare(record, ix, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="family")
    edits = []
    for key, refs, premise in pending:
        relation = ix[key]
        targets = [dict(record_id=key, field="/scope_refs")]
        text = ("The listed postings give the local context of the pronominal child caption. "
                "The scope list does not identify a parent, establish a set of siblings "
                "or assign a child relationship to every named beneficiary.")
        claim = editor.qualify(targets, "well_supported", ["permitted_use"], text, refs,
                               premise_refs=[premise])
        edits.append(dict(id=key, assessment=claim, targets=targets, scope=relation["scope_refs"]))
    return edits
