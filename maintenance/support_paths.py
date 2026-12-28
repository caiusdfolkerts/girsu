"""Expose explicit comparisons through the record's existing witness anchors."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("support_paths", key="reason")


def binding(record, p):
    ix = local_index(record)
    reason = ix[p["reason"]]
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], reason,
                          [ix[k] for k in reason["evidence_refs"]], ix[p["claim"]],
                          ix[p["witness"]], {k: v for k, v in p.items() if k != "binding"}]))


def repair(record, plan, original):
    _witness(record["document"], original)
    ix = local_index(record)
    edits = []
    require(len({p["reason"] for p in plan}) == len(plan) > 0, "missing or repeated comparison")
    for p in plan:
        key, refs = p["reason"], p["refs"]
        reason = ix[key]
        claims = [q for q in record["qualifications"] if q["reasoning_ref"] == key]
        sources = [s for s in record["supporting_sources"] if s["source_id"] == p["source"]]
        require(reason in record["reasoning"] and "supporting_evidence_refs" not in reason
                and p["source"] in reason["text"] and len(claims) == 1
                and claims[0]["id"] == p["claim"], f"{key}: changed comparison")
        require(len(sources) == 1 and sources[0]["id"] == p["witness"]
                and len(set(refs)) == len(refs) > 0
                and set(refs) <= {a["id"] for a in sources[0]["evidence"]}
                and binding(record, p) == p["binding"], f"{key}: changed witness or grounds")
        edits.append(dict(id=key, source=p["source"], added=list(refs)))
    for edit in edits:
        ix[edit["id"]]["supporting_evidence_refs"] = list(edit["added"])
    return edits
