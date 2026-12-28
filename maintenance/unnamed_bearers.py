"""Distinguish a written title alone from a named bearer at an existing occurrence."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("unnamed_bearers", key="mention")


def binding(record, ix, step):
    key, tid = step["mention"], step["title"]
    claims = [[q, ix[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in (key, tid) for t in q["targets"])]
    return digest(encode([ix[key], ix[tid], claims, step["reason"]]))


def _check(record, ix, text, lines, step):
    m, title, hold = (ix[step[key]] for key in ("mention", "title", "hold"))
    key, tid, n = m["id"], title["id"], step["line"]
    head, = m["evidence"]
    span, = ix[head]["spans"]
    require(binding(record, ix, step) == step["pin"] and step["reason"].strip()
            and m in record["mentions"] and m["kind"] == "person" and m["search_form"] is None
            and span["line"] == n and n > 0 and text[head] == m["literal"] == step["literal"]
            and " ".join(line_tokens(lines[n - 1])) == step["line_text"],
            f"{key}: changed office occurrence")
    require([r for r in record["relations"] if r["type"] == "title" and r["subject_id"] == key]
            == [title] and title["evidence"] == [head] and title.get("value")
            and title["value"]["code"] and title["value"]["native_term"] == text[head]
            and not any(key in (r.get("members") or []) or
                        (r["type"] == "seal_owner" and r["subject_id"] == key)
                        for r in record["relations"]), f"{key}: different title, owner or identity")
    refs = ix[hold["reasoning_ref"]]["evidence_refs"]
    require(hold in record["qualifications"] and hold["support"] == "unresolved"
            and hold.get("null_reason") == "not_written"
            and dict(record_id=key, field="/search_form") in hold["targets"]
            and any(z["line"] == n and z["token_start"] <= span["token_start"]
                    and z["token_end"] >= span["token_end"]
                    for ref in refs for z in ix[ref]["spans"]),
            f"{key}: missing independent assessment of unwritten name")
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] in {key, tid}:
                require("alternatives" not in q and (target["record_id"] != key
                        or target["field"] == "/search_form")
                        and (q == hold or q["support"] == "well_supported"),
                        f"{key}: competing assessment")
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["value"] != key and a["target"]["record_id"] not in (key, tid)
                        for a in option["assignments"]), f"{key}: candidate bearer")
    return m, list(dict.fromkeys([head, *refs]))


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pending = [_check(record, ix, text, lines, step) for step in plan]
    require(pending and len({m["id"] for m, refs in pending}) == len(plan),
            "Empty or repeated office occurrence")
    editor = RecordBuilder._for_edit(record, original, namespace="unnamed_bearer")
    edits = []
    for step, (m, refs) in zip(plan, pending):
        q = editor.qualify([dict(record_id=m["id"], field="/kind")], "well_supported",
                           ["meaning", "evidence_dependence", "permitted_use"], step["reason"], refs)
        edits.append(dict(id=m["id"], prior=m["kind"], result="unnamed_role_holder", assessment=q))
        m["kind"] = "unnamed_role_holder"
    return edits
