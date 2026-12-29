"""Separate broken references from documentary parties and supplied house designations."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("fragment_parties", key="mention")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, literals, lines, step):
    key, n, mode = step["mention"], step["line"], step["mode"]
    m, q = ix[key], ix[step["assessment"]]
    note = ix[q["reasoning_ref"]]
    ref, = m["evidence"]
    span, = ix[ref]["spans"]
    kind = dict(record_id=key, field="/kind")
    search = dict(record_id=key, field="/search_form")
    require(step["basis"].strip() and m in record["mentions"] and q in record["qualifications"]
            and note in record["reasoning"] and span["line"] == n
            and m["literal"] == literals[ref] == step["literal"]
            and any(s["line"] == n for ev in note["evidence_refs"] for s in ix[ev]["spans"])
            and n in [line for line, _ in step["context"]]
            and all(0 < line <= len(lines) and tokens and line_tokens(lines[line - 1]) == tokens
                    for line, tokens in step["context"]), f"{key}: changed wording or context")
    if mode == "fragment":
        link, host = ix[step["link"]], ix[step["entry"]]
        require(m["kind"] is m["search_form"] is None and kind in q["targets"]
                and q["support"] == "unresolved" and "alternatives" not in q
                and any(k in m["literal"] for k in ("...", "x"))
                and m["literal"] == " ".join(line_tokens(lines[n - 1]))
                and "kiszib" not in m["literal"] and "nig2-ka9" not in m["literal"]
                and host in record["entries"] and host["part_id"] == m["part_id"]
                and link == dict(id=step["link"], role="document_party", ref=key, evidence=[ref])
                and [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
                     if p["ref"] == key] == [(host, link)]
                and not any(p["ref"] is p["role"] is None for p in host["participants"])
                and not any(t["record_id"] == link["id"] or
                            t == dict(record_id=host["id"], field="/participants")
                            for z in record["qualifications"] for t in z["targets"])
                and not any(key in (rel.get("object_id"), rel.get("subject_id"))
                            for rel in record["relations"]),
                f"{key}: changed fragment or additional attribution evidence")
    else:
        require(m["kind"] == "institution" and m["literal"].startswith(("[e2 ", "[e2]", "[e2-"))
                and search in q["targets"]
                and not any(kind in z["targets"] for z in record["qualifications"])
                and sum(z["reasoning_ref"] == note["id"] for z in record["qualifications"]) == 1,
                f"{key}: changed house designation or assessment")
        if mode == "heading":
            basis = ix[step["heading"]]
            readings = ix[basis["reasoning_ref"]]["evidence_refs"]
            require(m["search_form"] is None and q["support"] == "unresolved"
                    and "alternatives" not in q and q["targets"] == [search]
                    and line_tokens(lines[n - 1])[0] in ("[e2", "[e2]")
                    and basis in record["qualifications"] and basis["support"] == "well_supported"
                    and basis["targets"] == [dict(record_id=record["document"]["id"], field="/document_type")]
                    and record["document"]["document_type"] == "account"
                    and ref in readings and len(step["context"]) > 1
                    and all(any(dict(line=i, token_start=0, token_end=len(tokens)) in ix[k]["spans"]
                                for k in readings) for i, tokens in step["context"])
                    and any(p["ref"] == key and p["role"] == "document_party" and p["evidence"] == [ref]
                            for e in record["entries"] for p in (e.get("participants") or [])),
                    f"{key}: changed account closure or proposed key")
        elif mode == "candidate":
            opts = q.get("alternatives", {})
            require(m["search_form"] is None and q["support"] == "ambiguous"
                    and opts.get("exhaustive") is False and len(opts["options"]) == 1
                    and any(a["target"] == search and a["value"].startswith("e2 ")
                            for a in opts["options"][0]["assignments"]),
                    f"{key}: missing house proposal")
        else:
            require(mode == "supported" and m["search_form"] and q["support"] == "well_supported"
                    and "alternatives" not in q, f"{key}: no adopted house reading")
    require(step["pin"] == binding(record, step), f"{key}: reviewed decision changed")


def repair(record, plan, original):
    literals, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and all(len({p[k] for p in plan}) == len(plan) for k in ("mention", "assessment")),
            "missing or repeated caption")
    for step in plan:
        _check(record, ix, literals, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="fragment")
    edits = []
    for step in plan:
        key, mode, qid = step["mention"], step["mode"], step["assessment"]
        if mode == "fragment":
            link = ix[step["link"]]
            targets = [dict(record_id=link["id"], field=f) for f in ("/ref", "/role")]
            refs = [editor.anchor(n, 0, len(tokens)) for n, tokens in step["context"]]
            link["ref"] = link["role"] = None
            qid = editor.qualify(targets, "unresolved", ["meaning", "permitted_use"],
                                 step["basis"], refs, null_reason="unreadable")
        elif mode == "heading":
            refs = [editor.anchor(n, 0, len(tokens)) for n, tokens in step["context"]]
            sign = editor.anchor(step["line"], 0, 1)
            qid = editor.qualify([dict(record_id=key, field="/kind")], "well_supported",
                                 ["meaning", "evidence_dependence"], step["basis"], [*refs, sign],
                                 reading_marks=[dict(evidence_ref=sign, condition="restored")])
        else:
            target = dict(record_id=key, field="/kind")
            q = ix[qid]
            q["targets"].append(target)
            ix[q["reasoning_ref"]]["text"] += " " + step["basis"]
            if mode == "candidate":
                ix[key]["kind"] = None
                option, = q["alternatives"]["options"]
                option["assignments"].append(dict(target=target.copy(), value="institution"))
        edits.append(dict(mention=key, assessment=qid, mode=mode))
    return edits
