"""Keep the evaluated local endpoint proposals as open, source-bound options."""
from copy import deepcopy

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("conditional_endpoints", key="key")


RELATIONS = {
    "child": "child_of", "pair": "child_of", "father": "child_of",
    "detached": "child_of", "child_scope": "child_of", "marked": "child_of", "restored": "child_of",
    "spouse": "spouse_of", "sibling": "sibling_of",
}
ROLES = {
    "runner": "beneficiary", "parcel": "associated_person", "supervisor": "supervisor",
    "destination": "destination", "place": "reference_location", "source": "source",
}


def _check(record, step, ix, literal, lines):
    key, kind = step["key"], step["kind"]
    require(step["reason"].strip() and step["words"] and step["evidence"]
            and all(line_tokens(lines[i - 1]) == words for i, words in step["words"])
            and all(literal[e] == v for e, v in step["evidence"])
            and all(ix[k] == obj for k, obj in step["objects"].items()),
            f"{key}: changed wording or endpoint")
    ev = {e for e, _ in step["evidence"]}
    words = [token for _, row in step["words"] for token in row]
    claims = step["claims"]
    require(len(claims) == {"pair": 2, "supervisor": 2, "runner": 5}.get(kind, 1)
            and claims[0][0]["id"] == key, f"{key}: changed joint proposal")
    targets = []
    endpoints = []
    for q, note in claims:
        require(q in record["qualifications"] and note in record["reasoning"]
                and q["reasoning_ref"] == note["id"] and q["support"] == "ambiguous"
                and not q.get("alternatives") and not q.get("null_reason")
                and set(note["evidence_refs"]) <= ev, f"{key}: changed assessment")
        ids = {t["record_id"] for t in q["targets"]}
        require(len(ids) == 1, f"{key}: mixed targets")
        obj_id = next(iter(ids))
        obj = ix[obj_id]
        require(obj_id in step["objects"] and set(obj["evidence"]) <= ev,
                f"{key}: unbound target")
        fields = {t["field"] for t in q["targets"]}
        if kind in RELATIONS:
            require(obj in record["relations"] and obj["type"] == RELATIONS[kind]
                    and fields == ({"/subject_id", "/object_id"} if kind in ("spouse", "detached", "marked", "restored")
                                   or (kind == "sibling" and record["document"]["source_id"] != "P136189")
                                   else {"/subject_id"} if kind in ("sibling", "child_scope") else {"/object_id"})
                    and all(ix[obj[f]] in record["mentions"] and obj[f] in step["objects"]
                            for f in ("subject_id", "object_id")), f"{key}: changed kinship frame")
            endpoints.append(obj["object_id"])
            targets.extend(q["targets"])
        else:
            host = ix[step["hosts"][obj_id]]
            collection = "places" if kind in ("destination", "place") else "participants"
            require(host in record["entries"] and obj in host[collection] and obj["role"] == ROLES[kind]
                    and ix[obj["ref"]] in record["mentions"] and obj["ref"] in step["objects"]
                    and set(host["evidence"]) <= ev and fields in ({"/ref"}, {"/ref", "/role"}),
                    f"{key}: changed local scope")
            endpoints.append(obj["ref"])
            targets.extend(dict(record_id=obj_id, field=f) for f in ("/ref", "/role"))
    touched = {t["record_id"] for t in targets}
    require(len(touched) == len(claims) and len(set(endpoints)) == 1
            and not any(t["record_id"] in touched for q in record["qualifications"]
                        if q["id"] not in {a["id"] for a, _ in claims} for t in q["targets"])
            and not any(a["target"]["record_id"] in touched for q in record["qualifications"]
                        for o in q.get("alternatives", {}).get("options", []) for a in o["assignments"]),
            f"{key}: competing assessment or distinct referents")
    if kind in ("child", "pair"):
        require(sum("dumu" in token and "-ni" in token for token in words) == len(claims),
                f"{key}: changed pronoun")
    elif kind == "sibling":
        require(any("szesz" in token and "-a-ni" in token for token in words),
                f"{key}: changed sibling wording")
    elif kind == "spouse":
        require(any("dam" in token for token in words) and any("[" in token for token in words),
                f"{key}: changed spouse restoration")
    elif kind in ("detached", "child_scope", "marked", "restored", "father"):
        require(any("dumu" in token for token in words)
                and (kind != "detached" or any(row[:2] == ["$", "blank"] for _, row in step["words"]))
                and (kind != "marked" or "dumu#" in words)
                and (kind not in ("restored", "father") or any(token.startswith("[dumu") for token in words)),
                f"{key}: changed local filial wording")
    elif kind == "supervisor":
        require(ix["link28"] in ix["e5"]["participants"] and ix["link28"]["ref"] == endpoints[0]
                and ix["link28"]["role"] == "supervisor" and set(step["hosts"].values()) == {"e4", "e23"},
                f"{key}: changed immediate overseer scope")
    elif kind == "runner":
        require(words[-2:] == ["zi-ga", "kas4#"]
                and set(step["hosts"].values()) == {f"entry{i}" for i in range(1, 6)},
                f"{key}: changed outlay frame")
    return targets


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), f"{sid}: changed predecessor or plan")
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    targets = [_check(record, step, ix, literal, lines) for step in plan]
    updated = deepcopy(record)
    editor = RecordBuilder._for_edit(updated, original, namespace="conditional_endpoints")
    ix = local_index(updated)
    edits = []
    for step, fields in zip(plan, targets, strict=True):
        assignments = []
        for t in fields:
            obj = ix[t["record_id"]]
            field = t["field"][1:]
            assignments.append(dict(target=t, value=obj[field]))
            obj[field] = None
        options = [dict(id=editor.new_id("option"), assignments=assignments)]
        qid = editor.qualify(fields, "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], [e for e, _ in step["evidence"]],
                             premise_refs=[note["id"] for _, note in step["claims"]],
                             null_reason="unresolved", alternatives=dict(exhaustive=False, options=options))
        edits.append(dict(id=step["key"], qualification=qid, prior=assignments, reason=step["reason"]))
    editor.refresh()
    record.update(updated)
    return edits
