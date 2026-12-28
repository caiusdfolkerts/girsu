"""Supply the local scope of reviewed provision captions, independently of arithmetic."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("provision_counterparts", key="amount", group="rows")


def binding(record, rows):
    return digest(encode([record, rows]))


def _lines(obj, ix):
    return {p["line"] for k in obj["evidence"] for p in ix[k]["spans"]}


def _verify(r, ix, lines, step):
    host, label, n = step["host"], step["label"], step["line"]
    amount, bases = step["amount"], step["scope"]
    ids = step["inputs"]
    require(label and step["reason"].strip() and step["lines"] == sorted(set(step["lines"]))
            and n in step["lines"] and 0 < min(step["lines"]) <= n <= max(step["lines"]) <= len(lines)
            and line_tokens(lines[n - 1])[:len(label.split())] == label.split()
            and label.translate(str.maketrans("", "", "#[]")) in {
                "sze-bi", "ninda-bi", "duh gesz-i3-bi", "i3-gesz-bi", "kasz ninda-bi",
                "i3-bi", "kasz saga-bi", "kasz du-bi", "kasz 2(barig) 4(ban2) lugal"},
            "different provision caption")
    require(bases and host not in bases and len(set(bases)) == len(bases)
            and all(ix[k] in r["entries"] and ix[k]["kind"] != "calculation"
                    and ix[k]["part_id"] == ix[host]["part_id"] for k in [host, *bases])
            and ix[amount] in ix[host]["measurements"] and not ix[host].get("membership")
            and ix[amount]["function"] == "amount" and "derivation" not in ix[amount]
            and n in _lines(ix[amount], ix), "different written provision or basis")
    require(ids and len(ids) == len(set(ids)) and any(ix[k]["function"] == "rate" for k in ids)
            and all(any(ix[k] in ix[b]["measurements"] for b in bases)
                    and "derivation" not in ix[k] and _lines(ix[k], ix).intersection(
                        z for z in step["lines"] if z < n) for k in ids)
            and all(any(ix[k] in ix[b]["measurements"] for k in ids) for b in bases),
            "missing or detached provision basis")
    if step.get("party"):
        party = step["party"]
        require(ix[party] in r["mentions"] and _lines(ix[party], ix) <= set(step["lines"])
                and all(any(a["ref"] == party for a in ix[b].get("participants") or [])
                        for b in [host, *bases]), "different named panel")
    for k in step["claims"]:
        q = ix[k]
        require(q in r["qualifications"] and q["support"] == "well_supported"
                and not q.get("alternatives"), "changed premise")
    prior = [a for a in r["relations"] if a.get("subject_id") == host
             and a.get("native_label") == label]
    if step["prior"]:
        z = ix[step["prior"]]
        require(prior == [z] and z["type"] == "unclassified" and "scope_refs" not in z
                and z["value"] == dict(code="unclassified", native_term=label)
                and _lines(z, ix) == {n}
                and not any(t == dict(record_id=z["id"], field="/scope_refs")
                            for q in r["qualifications"] for t in q["targets"]),
                "changed existing caption")
    else:
        require(not prior, "existing counterpart")
    for rel in r["relations"]:
        involved = {rel.get("subject_id"), *(rel.get("scope_refs") or [])}
        require(host not in involved or involved.isdisjoint(bases), "existing scope")


def repair(record, plan, original):
    rows = plan["rows"]
    require(rows and plan["pin"] == binding(record, rows)
            and len({s["amount"] for s in rows}) == len(rows)
            and len({(s["host"], s["label"]) for s in rows}) == len(rows),
            "changed or repeated provision")
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    for step in rows:
        _verify(record, ix, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="provision_basis")
    changes = []
    for step in rows:
        label, host, rid = step["label"], step["host"], step["prior"]
        scope = list(step["scope"])
        if rid:
            ix[rid]["scope_refs"] = scope
            anchor, = ix[rid]["evidence"]
        else:
            anchor = editor.anchor(step["line"], 0, len(label.split()))
            rid = editor.add("relations", dict(subject_id=host, type="unclassified",
                native_label=label, evidence=[anchor], scope_refs=scope,
                value=dict(code="unclassified", native_term=label)), "rel")
        refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["lines"]]
        marks = [dict(condition=kind, evidence_ref=anchor)
                 for char, kind in (("#", "damaged"), ("[", "restored")) if char in label]
        qid = editor.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
            ["meaning", "evidence_dependence", "permitted_use"], step["reason"],
            list(dict.fromkeys([*refs, anchor])), premise_refs=list(step["claims"]),
            **({"reading_marks": marks} if marks else {}))
        changes.append(dict(id=rid, subject=host, scope=scope, assessment=qid))
    return changes
