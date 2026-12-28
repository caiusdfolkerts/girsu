"""Explain the already adopted scope of particular intermediary clauses."""
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("giri_scope", key="person")


def repair(record, plan, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    pending = []
    require(plan and len(plan) == len({step["person"] for step in plan}), "duplicate scope")
    for step in plan:
        key = step["person"]
        mention = index[key]
        pairs = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
                 if p["role"] == "intermediary" and p["ref"] == key]
        claim, reason = "q_scope_" + key, "reason_scope_" + key
        links = [p["id"] for _, p in pairs]
        hosts = [e["id"] for e, _ in pairs]
        require(len(pairs) > 1 and links == step["links"] and hosts == step["hosts"]
                and mention["literal"] == step["literal"] and mention["evidence"] == step["name"]
                and all(e["part_id"] == mention["part_id"] for e, _ in pairs)
                and [p["evidence"] for _, p in pairs] == step["citations"]
                and claim not in index and reason not in index and step["basis"].strip(),
                f"{key}: changed intermediary or scope")
        require(not any(t["record_id"] in links or
                        (t["record_id"] in hosts and t["field"] == "/participants")
                        for q in record["qualifications"] for t in q["targets"]),
                f"{key}: already assessed")
        clauses = {int(n): text for n, text in step["clauses"].items()}
        refs = step["refs"]
        require(set(refs) <= evidence.keys() and len(refs) == len(set(refs))
                and set(mention["evidence"]) <= set(refs) and len(clauses) > 1
                and all(0 < n <= len(lines) and " ".join(line_tokens(lines[n - 1])) == text
                        for n, text in clauses.items())
                and set(clauses) <= {s["line"] for ref in refs for s in index[ref]["spans"]},
                f"{key}: changed or missing clause")
        require(any("giri3" in text.split() for text in clauses.values())
                and all(set(p["evidence"]).intersection(refs) for _, p in pairs),
                f"{key}: unbound attribution")
        pending.append((claim, reason, step))
    edits = []
    for claim, reason, step in pending:
        record["reasoning"].append(dict(id=reason, evidence_refs=step["refs"],
                                        premise_refs=[], text=step["basis"]))
        record["qualifications"].append(dict(
            id=claim, support="well_supported", impact=["meaning", "evidence_dependence", "permitted_use"],
            targets=[dict(record_id=link, field="/role") for link in step["links"]],
            reasoning_ref=reason))
        edits.append(dict(id=claim, links=step["links"], evidence=step["refs"]))
    return edits
