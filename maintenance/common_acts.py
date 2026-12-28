"""Expose the single documentary predicate on the affected action states."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("common_acts", key="claim")


def _prepare(record, ix, lines, step):
    q = ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    action_ids = step["actions"]
    pairs = [(e, e["action"]) for e in record["entries"]
             if e.get("action") and e["action"]["id"] in action_ids]
    require(len(pairs) == len(action_ids) >= 2
            and [a["id"] for e, a in pairs] == action_ids
            and len({e["part_id"] for e, a in pairs}) == 1
            and q["support"] == "well_supported" and "alternatives" not in q
            and all(dict(record_id=a["id"], field="/type") in q["targets"] for e, a in pairs),
            "changed predicate or assessment")
    require(digest(encode([q, note, pairs])) == step["pin"], "changed action scope")
    refs = pairs[0][1]["evidence"]
    kind = pairs[0][1]["type"]
    require(all(a["type"] == kind and a["state"] == "source_asserts_completed"
                and a["evidence"] == refs for e, a in pairs),
            "changed documentary state")
    chap = {span["line"] for ref in refs for span in ix[ref]["spans"]}
    n = step["line"]
    words = line_tokens(lines[n - 1])
    require(n in chap and list(words) == step["words"] and
            any(z["line"] == n for ref in note["evidence_refs"] for z in ix[ref]["spans"]),
            "changed common predicate")
    marker = ["i3-dab5"] if kind == "custody" else list(words[-2:])
    require((kind == "custody" and words[-1] == "i3-dab5") or
            (kind == "receipt" and words[-2:] in (["szu", "ba-ti"], ["szu", "ba-ab-ti"])),
            "expected taking charge or receipt")
    points = {(z["line"], pos) for ref in refs for z in ix[ref]["spans"]
              for pos in range(z["token_start"], z["token_end"])}
    require({(n, pos) for pos in range(len(words) - len(marker), len(words))} <= points,
            "predicate outside selected evidence")
    require(not any(a.get("type") == kind and a["id"] not in action_ids
                    and any(z["line"] == n and z["token_start"] <= len(words) - 1 < z["token_end"]
                            for ref in a["evidence"] for z in ix[ref]["spans"])
                    for e in record["entries"] if (a := e.get("action"))),
            "omitted action on same predicate")
    require(not any(t["record_id"] in action_ids and t["field"] == "/state"
                    for other in record["qualifications"] for t in other["targets"]),
            "existing state assessment")
    return kind, [dict(record_id=k, field="/state") for k in action_ids], note


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({step["claim"] for step in plan}), "duplicate claim")
    pending = [_prepare(record, ix, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="common_act")
    edits = []
    for step, (kind, targets, note) in zip(plan, pending):
        predicate = "taking charge" if kind == "custody" else "receipt"
        text = (f"The one written {predicate} clause supplies the completed state for these postings. "
                "The source asserts the act. The separate entries supply neither independent "
                "verification nor a second act for each amount.")
        claim = editor.qualify(targets, "well_supported", ["permitted_use"], text,
                               note["evidence_refs"], premise_refs=[note["id"]])
        edits.append(dict(id=step["claim"], assessment=claim, targets=targets))
    return edits
