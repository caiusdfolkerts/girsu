"""Supply reviewed source arguments for existing unassessed local links.

The exact-hash plans select every relation, physical line and argument.
Matching designations below are a replay check, never a discovery rule.
"""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("local_basis", key="id")


def _pin(record, ix, lines, step):
    keys = step["assess"]
    rows = step["lines"]
    require(keys and len(keys) == len(set(keys)) and keys[0] == step["id"]
            and rows and rows == sorted(set(rows)) and step["text"].strip(),
            "empty or duplicate assessment")
    require(all(0 < n <= len(lines) and NUMBERED.match(lines[n - 1]) for n in rows),
            "different line context")
    names = set()
    for key in keys:
        group = ix[key]
        require(group in record["relations"] and group["type"] == "local_coreference"
                and len(set(group["members"] or [])) >= 2, "absent or held correspondence")
        people = [ix[k] for k in group["members"]]
        require(len({(p["kind"], p["search_form"]) for p in people}) == 1
                and all(p in record["mentions"] and p["kind"] and p["search_form"]
                        and p["evidence"] and all(sp["line"] in rows for ref in p["evidence"]
                                                 for sp in ix[ref]["spans"]) for p in people),
                "different designation or detached occurrence")
        names.update(group["members"])
    endpoints = [ix[m] for m in sorted(names)]
    anchors = sorted({ref for m in endpoints for ref in m["evidence"]})
    links = [p for e in record["entries"]
             for p in (e.get("participants") or []) + (e.get("places") or []) if p["ref"] in names]
    related = [z for z in record["relations"] if z["id"] in keys
               or z.get("subject_id") in names or z.get("object_id") in names]
    protected = set(keys) | names
    require(all(target["record_id"] not in protected or (
                q["support"] == "well_supported" and "alternatives" not in q
                and target["field"] != "/members")
                for q in record["qualifications"] for target in q["targets"]),
            "held designation or existing assessment")
    return digest(encode([record["document"]["source_version"], keys, rows, step["text"],
                          endpoints, [ix[k] for k in anchors], links, related]))


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    seen = set()
    for step in plan:
        require(seen.isdisjoint(step["assess"]) and _pin(record, ix, lines, step) == step["pin"],
                "different local rationale")
        seen.update(step["assess"])
    editor = RecordBuilder._for_edit(record, original, namespace="local_basis")
    changes = []
    for step in plan:
        refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["lines"]]
        targets = [dict(record_id=k, field="/members") for k in step["assess"]]
        qid = editor.qualify(targets, "well_supported",
                             ["meaning", "evidence_dependence", "permitted_use"], step["text"], refs)
        changes.append(dict(id=step["id"], assessment=qid, targets=targets))
    return changes
