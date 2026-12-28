"""Anchor a native taking predicate to its own posting within the assessed group."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("roster_predicates", key="relation")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    pending = []
    for step in plan:
        rel, q = ix[step["relation"]], ix[step["assessment"]]
        group = [ix[k] for k in step["scope"]]
        host, last = group[0], group[-1]
        verb, = rel["evidence"]
        source, = host["evidence"]
        person, = host["participants"]
        actor = ix[person["ref"]]
        n = step["line"]
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and rel["native_label"] == text[verb] == "i3-dab5"
                and rel["scope_refs"] == step["scope"] and rel["subject_id"] == last["id"]
                and q["support"] == "well_supported"
                and q["targets"] == [dict(record_id=rel["id"], field="/scope_refs")]
                and not any(dict(record_id=rel["id"], field="/subject_id") in c["targets"]
                            for c in record["qualifications"]), "changed roster predicate")
        require(actor["kind"] == "person" and actor["literal"] == actor["search_form"] == step["name"]
                and text[source] == actor["literal"] + " i3-dab5"
                and ix[source]["spans"] == [dict(line=n, token_start=0, token_end=2)]
                and ix[verb]["spans"] == [dict(line=n, token_start=1, token_end=2)]
                and host["action"]["native_label"] == text[verb] and host["action"]["evidence"] == [verb]
                and all(e in record["entries"] and e["part_id"] == host["part_id"] for e in group)
                and all(s["line"] > n for e in group[1:] for k in e["evidence"] for s in ix[k]["spans"])
                and last.get("measurements") and not last.get("action"), "changed source or personnel run")
        pending.append((rel, host, step, ix[q["reasoning_ref"]]["evidence_refs"]))
    editor = RecordBuilder._for_edit(record, original, namespace="taking")
    edits = []
    for rel, host, step, refs in pending:
        rel["subject_id"] = host["id"]
        reason = (f"At line {step['line']}, {step['name']} directly precedes i3-dab5. "
                  "Anchor the predicate to that clause. The last personnel row in the group "
                  "has no such verb. The extent of the surrounding group remains separately assessed.")
        claim = editor.qualify([dict(record_id=rel["id"], field="/subject_id")],
                               "well_supported", ["meaning", "permitted_use"], reason, list(refs))
        edits.append(dict(id=rel["id"], entry=host["id"], line=step["line"], assessment=claim))
    return edits
