"""Preserve competing scopes of a custody clause while indexing its sole named bearer."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("custody_bearers", key="claim")


def binding(ix, step):
    q = ix[step["claim"]]
    clause = ix[step["caption"]]
    group = ix[clause["subject_id"]]
    return digest(encode([q, ix[q["reasoning_ref"]], clause, group, ix[step["person"]]]))


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pending = {}
    for step in plan:
        q, clause = ix[step["claim"]], ix[step["caption"]]
        group, person = ix[clause["subject_id"]], ix[step["person"]]
        link = ix[step["link"]]
        head, = clause["evidence"]
        name, = person["evidence"]
        n = step["line"]
        require(binding(ix, step) == step["pin"] and step["reason"].strip()
                and group in record["entries"] and group["kind"] == "group"
                and group["participants"] == [link] and group["action"]["type"] == "custody"
                and group["action"]["state"] == "stated" and clause in record["relations"]
                and clause["type"] == "unclassified" and person in record["mentions"]
                and person["kind"] == "person" and group["part_id"] == person["part_id"]
                and person["search_form"] and link["role"] == "unclassified"
                and link["native_label"] == "i3-dab5" and link["ref"] == person["id"]
                and link["evidence"] == group["action"]["evidence"] == group["evidence"] == [head]
                and link["id"] not in pending, f"{n}: changed custody or party")
        require(n > 0 and ix[head]["spans"] == [dict(line=n, token_start=0, token_end=2)]
                and ix[name]["spans"] == [dict(line=n, token_start=0, token_end=1)]
                and text[name] == person["literal"]
                and text[head] == clause["native_label"] == text[name] + " i3-dab5"
                and text[head] == " ".join(line_tokens(lines[n - 1])),
                f"{n}: changed witness or holder")
        protected = {group["id"], group["action"]["id"], person["id"], clause["id"], link["id"]}
        claims = [x for x in record["qualifications"]
                  if any(t["record_id"] in protected for t in x["targets"])]
        options = q["alternatives"]["options"]
        require(claims == [q] and q["support"] == "ambiguous"
                and head in ix[q["reasoning_ref"]]["evidence_refs"]
                and {t["record_id"] for t in q["targets"]} == {clause["id"]}
                and len(options) >= 2 and clause["scope_refs"]
                and all(len(o["assignments"]) == 1 and
                        o["assignments"][0]["target"] == dict(record_id=clause["id"], field="/scope_refs")
                        and set(clause["scope_refs"]) <= set(o["assignments"][0]["value"])
                        for o in options), f"{n}: change extends beyond panel boundaries")
        pending[link["id"]] = (step, [head, name])
    require(pending, "No custody clauses")
    editor = RecordBuilder._for_edit(record, original, namespace="custody_bearer")
    edits = []
    for key, (step, refs) in pending.items():
        link = ix[key]
        q = editor.qualify([dict(record_id=key, field="/role")], "well_supported",
                           ["meaning", "evidence_dependence", "permitted_use"], step["reason"], refs)
        edits.append(dict(id=key, prior=link.pop("native_label"), result="custodian", assessment=q))
        link["role"] = "custodian"
    return edits
