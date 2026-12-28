"""Preserve native headings, local count counterparts and return subgroups."""
from copy import deepcopy
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("scope_companions", key="relation")


def binding(r, step):
    ix = local_index(r)
    doc = r["document"]
    # Bind the actual entries rather than the year spelling or an unrelated
    # relation appended by a separate pass on the same predecessor.
    keys = [step["subject"], *step["scope"], *step["refs"]]
    if step["kind"] == "return":
        keys.extend([step["relation"], step["claim"], ix[step["claim"]]["reasoning_ref"]])
    return digest(encode([doc["source_id"], doc["source_version"], [ix[k] for k in keys],
                          {k: v for k, v in step.items() if k != "binding"}]))


def _check(r, p, ix, lines, owners):
    rid, subject, scope, kind = (p[k] for k in ("relation", "subject", "scope", "kind"))
    require(binding(r, p) == p["binding"] and scope and len(set(scope)) == len(scope)
            and {subject, *scope} <= owners, f"{rid}: changed caption context")
    if kind == "return":
        rel = ix[rid]
        require(r["document"]["source_id"] == "P204319" and rid in {"rel9", "rel12"}
                and rel["subject_id"] == subject and scope == [*rel["scope_refs"], "entry5"]
                and ix["entry4"]["evidence"] == ix["entry5"]["evidence"] == ["ev30"]
                and ix["entry4"]["action"]["type"] == ix["entry5"]["action"]["type"] == "return"
                and ix[p["claim"]]["support"] == "well_supported"
                and dict(record_id=rid, field="/scope_refs") in ix[p["claim"]]["targets"],
                f"{rid}: changed return group")
        return
    require(rid not in ix and "why_" + rid not in ix and "q_" + rid not in ix
            and not any(z.get("subject_id") == subject and z.get("scope_refs") == scope
                        and z.get("native_label") == p["label"] for z in r["relations"]),
            f"{rid}: duplicate caption")
    row = line_tokens(lines[p["line"] - 1])
    stop = p["stop"]
    require(0 < stop <= len(row) and " ".join(row[:stop]) == p["label"],
            f"{rid}: changed native phrase")
    if kind == "heading":
        dated = {e["id"] for e in r["entries"] if any(
            z["ref"] == p["date"] and z["role"] == p["role"] for z in e.get("dates") or ())}
        require(row[stop:stop + 1] == ["mu"] and dated == set(scope) and subject in dated
                and any(sp["line"] == p["line"] for k in ix[p["date"]]["evidence"]
                        for sp in ix[k]["spans"]), f"{rid}: changed dated heading")
        return
    require(kind in {"wool", "held"}, f"{rid}: unknown clause")
    host = ix[subject]
    mass, = host["measurements"]
    require(mass["function"] == "amount" and subject not in scope and all(
        len(ix[k]["measurements"]) == 1 and ix[k]["measurements"][0]["function"] == "amount"
        and (ix[k]["measurements"][0]["adopted"] or {}).get("dimension") == "count"
        for k in scope), f"{rid}: count or mass counterpart changed")
    if kind == "held":
        base, = scope
        require(mass["adopted"] is None and host["evidence"] == ix[base]["evidence"]
                and host["items"][0]["designation"] == ix[base]["items"][0]["designation"]
                and "-ta" not in p["label"] and "gurdub" in p["label"]
                and p["line"] in {48, 50, 53, 68} and r["document"]["source_id"] == "P317778",
                f"{rid}: changed held clause")
    else:
        require(p["label"] in {"siki-bi", "siki udu-bi"}
                and (mass["adopted"] or {}).get("dimension") == "mass"
                and all(ix[k]["kind"] == "total" for k in [subject, *scope]),
                f"{rid}: different wool recap")


def repair(record, plan, original):
    staged = deepcopy(record)
    ix = local_index(staged)
    literals, lines = _witness(staged["document"], original)
    owners = {e["id"] for e in staged["entries"]}
    require(plan and len(plan) == len({p["relation"] for p in plan}), "empty or duplicate scope")
    for p in plan:
        require(p["refs"] and set(p["refs"]) <= literals.keys(), "missing evidence")
        _check(staged, p, ix, lines, owners)
    editor = RecordBuilder._for_edit(staged, original, namespace="caption_scope")
    changes = []
    for p in plan:
        rid = p["relation"]
        scopes = list(p["scope"])
        if p["kind"] == "return":
            q = ix[p["claim"]]
            why = ix[q["reasoning_ref"]]
            ix[rid]["scope_refs"] = scopes
            why.update(text=p["text"], evidence_refs=list(p["refs"]))
            changes.append(dict(id=rid, assessment=q["id"], scope=scopes, added=False))
            continue
        ev = editor.anchor(p["line"], 0, p["stop"])
        qid, reason = "q_" + rid, "why_" + rid
        label = p["label"]
        refs = list(dict.fromkeys([ev, *p["refs"]]))
        staged["relations"].append(dict(id=rid, type="unclassified", native_label=label,
            value=dict(code="unclassified", native_term=label), subject_id=p["subject"],
            scope_refs=scopes, evidence=refs))
        staged["qualifications"].append(dict(id=qid, support="well_supported",
            impact=["meaning", "evidence_dependence", "permitted_use"], reasoning_ref=reason,
            targets=[dict(record_id=rid, field="/scope_refs")]))
        staged["reasoning"].append(dict(id=reason, text=p["text"], evidence_refs=refs.copy(),
                                        premise_refs=[]))
        changes.append(dict(id=rid, assessment=qid, scope=scopes, added=True, anchor=ev))
    record.update(staged)
    return changes
