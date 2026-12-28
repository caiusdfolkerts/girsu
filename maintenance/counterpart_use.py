"""Surface an assessed limitation on a written counterpart at its own value.

The sign alone supplies no direction or restriction. The plan selects a
reviewed relation and its existing reasoning, never the objects in its scope.
"""
from .accounts import expression_components
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("counterpart_use", key="claim")


_AXES = {"ku3-bi": ("silver", "mass"), "sze-bi": ("barley", "capacity"),
         "udu-bi": ("sheep", "count")}


def binding(record, index, step):
    q = index[step["claim"]]
    reason = index[q["reasoning_ref"]]
    rel = index[step["relation"]]
    owner = index[rel["subject_id"]]
    m = index[step["measurement"]]
    d = record["document"]
    refs = set(reason["evidence_refs"] + rel["evidence"] + m["evidence"] + owner["evidence"])
    return digest(encode([d["source_id"], d["source_version"],
                          {k: v for k, v in step.items() if k != "pin"}, q, reason,
                          rel, owner["id"], owner.get("action"), m, index[m["subject_ref"]],
                          [index[k] for k in sorted(refs)]]))


def _sites(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def _check(record, index, lines, step):
    key, rid, mid = step["claim"], step["relation"], step["measurement"]
    q, rel, m = index[key], index[rid], index[mid]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and "permitted_use" in q["impact"] and not {"alternatives", "null_reason"} & q.keys()
            and any(t["record_id"] == rid and t["field"] in {"/value", "/scope_refs"}
                    for t in q["targets"]), f"{key}: expected an assessed counterpart restriction")
    reason = index[q["reasoning_ref"]]
    entries = {e["id"]: e for e in record["entries"]}
    require(rel in record["relations"] and rel["type"] == "unclassified"
            and rel.get("subject_id") in entries and rel.get("scope_refs")
            and set(rel["scope_refs"]) <= entries.keys(), f"{rid}: missing relation endpoints")
    owner = entries[rel["subject_id"]]
    action = owner.get("action") or {}
    require(owner.get("measurements") == [m] and m["function"] == "amount" and m["adopted"]
            and m.get("expression") and "derivation" not in m
            and expression_components(m["expression"]) == m["adopted"]["components"]
            and (not action or (action["type"] in {"reference", "assessment"}
                                and action["state"] in {"stated", "referenced"})
                 or (action["type"], action["state"]) == ("return", "owed")),
            f"{mid}: expected a single written counterpart, no performed transfer")
    item = index[m["subject_ref"]]
    n, marker = step["line"], step["marker"]
    require(marker in _AXES and item in owner.get("items", [])
            and (item["type_id"], m["adopted"]["dimension"]) == _AXES[marker]
            and 1 <= n <= len(lines) and step["pin"] == binding(record, index, step),
            f"{mid}: changed assessment, source or measured material")
    words = line_tokens(lines[n - 1])
    require(words and " ".join(words) == step["wording"] and words[0].rstrip("#") == marker
            and any(line.split() and line.split()[0] == words[0]
                    for line in rel["native_label"].splitlines())
            and all((n, 0) in _sites(index, refs) for refs in
                    (reason["evidence_refs"], rel["evidence"], owner["evidence"], m["evidence"]))
            and any(k != owner["id"] and any(j < n for j, _ in _sites(index, entries[k]["evidence"]))
                    for k in rel["scope_refs"]), f"{rid}: expected local caption and prior scope")
    terms = [t for t in m["expression"]["terms"] if not t.get("deleted")]
    require(terms and all(t["evidence"] and all(j == n and pos > 0
                          for j, pos in _sites(index, t["evidence"])) for t in terms),
            f"{mid}: detached written operands")
    for prior in record["qualifications"]:
        for target in prior["targets"]:
            field = target["field"]
            if target["record_id"] == mid and (field in {"/function", "/subject_ref"}
                                                or field.startswith("/adopted")):
                require(prior["support"] == "well_supported" and "alternatives" not in prior,
                        f"{mid}: disputed measured amount")
                require(not field.startswith("/adopted") or prior["reasoning_ref"] != reason["id"],
                        f"{mid}: assessment already present")
    qid = "q_counterpart_use_" + key
    require(qid not in index, f"{key}: occupied claim ID")
    return dict(id=qid, support="well_supported", reasoning_ref=reason["id"],
                impact=["permitted_use"], targets=[dict(record_id=mid, field="/adopted/components")])


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and all(len({p[k] for p in plan}) == len(plan)
                         for k in ("claim", "relation", "measurement")),
            "empty or duplicate counterpart restriction")
    claims = [_check(record, index, lines, p) for p in plan]
    record["qualifications"].extend(claims)
    return [dict(id=q["id"], premise=p["claim"], measurement=p["measurement"],
                 relation=p["relation"]) for p, q in zip(plan, claims, strict=True)]
