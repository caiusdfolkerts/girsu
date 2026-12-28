"""Link native partitive clauses to their reviewed entries, without creating sums."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("partitive_scopes", key="relation")


def binding(record, p):
    ix = local_index(record)
    keys = p["scope"] + p["refs"] + p["premises"]
    keys += [ix[q]["reasoning_ref"] for q in p["premises"]]
    if p["existing"]:
        keys += [p["relation"], p["subject"]]
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], [ix[k] for k in keys],
                          {k: v for k, v in p.items() if k != "binding"}]))


def _check(record, p, ix, literals, entries):
    rid, subject, scope = p["relation"], p["subject"], p["scope"]
    refs, cue, label = p["refs"], p["cue"], p["label"]
    require(len(set(scope)) == len(scope) >= 2 and {subject, *scope} <= entries
            and len({ix[k]["part_id"] for k in [subject, *scope]}) == 1
            and refs and cue in refs and set(refs) <= literals.keys()
            and binding(record, p) == p["binding"], f"{rid}: changed entries or evidence")
    require(p["premises"] and p["text"].strip()
            and all(ix[k] in record["qualifications"] and ix[k]["support"] == "well_supported"
                    for k in p["premises"]), f"{rid}: changed supporting assessment")
    require(label in {"sza3-bi-ta", "sza3-bi-[ta]", "[sza3-bi-ta]", "diri"}
            and label == literals[cue] and "q_part_" + rid not in ix
            and "why_part_" + rid not in ix, f"{rid}: changed marker or repeated edit")
    if p["existing"]:
        z = ix[rid]
        require(z in record["relations"] and z["type"] == "unclassified"
                and z["native_label"] == label and z["subject_id"] == subject
                and cue in z["evidence"] and "scope_refs" not in z,
                f"{rid}: changed local caption")
    else:
        require(rid not in ix and subject == scope[0] and label == "sza3-bi-ta"
                and not any(z.get("subject_id") == subject and z.get("native_label") == label
                            for z in record["relations"]), f"{rid}: duplicate partitive")
    def positions(k):
        return {s["line"] for ref in ix[k]["evidence"] if ref in refs for s in ix[ref]["spans"]}
    pivot = ix[cue]["spans"][0]["line"]
    require(any(n < pivot for n in positions(scope[0])), f"{rid}: no preceding account")
    if label == "diri":
        require(ix[subject]["kind"] == "balance" and p["existing"] and subject not in scope
                and all(any(n < pivot for n in positions(k)) for k in scope)
                and any(literals[k] == "sza3-bi-ta" for k in refs), "changed excess panel")
    else:
        require(all(any(n > pivot for n in positions(k)) for k in scope[1:]),
                f"{rid}: changed following section")
    if p.get("household"):
        require(p["existing"] and subject not in scope and ix[scope[0]]["items"][0]["type_id"] == "barley"
                and all([a["ref"] for a in ix[k]["participants"] if a["role"] == "associated_person"]
                        == [p["household"]] for k in [subject, *scope]),
                f"{rid}: different household")
    if p.get("shared"):
        tagged = [e["id"] for e in record["entries"]
                  if e.get("measurements") and cue in e["evidence"]]
        require(tagged == scope[1:], f"{rid}: different entries sharing the marker")


def repair(record, plan, original):
    ix = local_index(record)
    literals, _ = _witness(record["document"], original)
    entries = {e["id"] for e in record["entries"]}
    require(plan and len(plan) == len({p["relation"] for p in plan}), "repeated scope")
    for p in plan:
        _check(record, p, ix, literals, entries)
    changes = []
    for p in plan:
        rid, label = p["relation"], p["label"]
        qid, why = "q_part_" + rid, "why_part_" + rid
        if p["existing"]:
            ix[rid]["scope_refs"] = list(p["scope"])
        else:
            record["relations"].append(dict(id=rid, type="unclassified", native_label=label,
                subject_id=p["subject"], value=dict(code="unclassified", native_term=label),
                scope_refs=list(p["scope"]), evidence=list(p["refs"])))
        record["qualifications"].append(dict(id=qid, support="well_supported",
            impact=["meaning", "evidence_dependence", "permitted_use"], reasoning_ref=why,
            targets=[dict(record_id=rid, field="/scope_refs")]))
        record["reasoning"].append(dict(id=why, text=p["text"], evidence_refs=list(p["refs"]),
            premise_refs=[ix[k]["reasoning_ref"] for k in p["premises"]]))
        changes.append(dict(id=rid, assessment=qid, added=not p["existing"], scope=p["scope"]))
    return changes
