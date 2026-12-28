"""Use the written parentage of reviewed seal legends in their explanations.

The convention for dumu alone is gender-neutral. The version-bound decisions
change only the specified reasoning text, never an occurrence or an assessment.
"""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("parents", key=1, group="reasons")


def repair(record, plan, original):
    doc = record["document"]
    sid = doc["source_id"]
    literal, lines = _witness(doc, original)
    index = local_index(record)
    owner, kin = index[plan["owner"]], index[plan["kin"]]
    child, parent = index[plan["child"]], index[plan["parent"]]
    part, = doc["parts"]
    require(part["kind"] == "composite_seal_legend" and not record.get("supporting_sources")
            and child != parent and all(m in record["mentions"] and m["kind"] == "person"
                                        and m["part_id"] == part["id"] for m in (child, parent))
            and owner in record["relations"] and kin in record["relations"]
            and (owner["type"], owner["subject_id"], owner["object_id"])
            == ("seal_owner", child["id"], part["id"])
            and (kin["type"], kin["subject_id"], kin["object_id"])
            == ("child_of", child["id"], parent["id"]),
            f"{sid}: changed seal owner or filiation")
    line, clause = plan["line"]
    name = parent["literal"]
    require(0 < line <= len(lines) and lines[line - 1] == clause
            and line_tokens(clause) == ["dumu", name],
            f"{sid}: changed parent clause")
    for obj, start in ((kin, 0), (parent, 1)):
        ref, = obj["evidence"]
        require(index[ref]["spans"] == [dict(line=line, token_start=start, token_end=2)]
                and literal[ref] == ("dumu " + name if start == 0 else name),
                f"{sid}: changed parent evidence")
    paired = sid == "P456966"
    targets = [step[1] for step in plan["reasons"]]
    require(len(targets) == 1 if not paired else targets == ["reason2", "reason3"],
            f"{sid}: changed pairing")
    changes = []
    for qid, key, old, new in plan["reasons"]:
        q, reason = index[qid], index[key]
        held = paired and key == "reason2"
        require(q in record["qualifications"] and reason in record["reasoning"]
                and q["reasoning_ref"] == key and kin["evidence"][0] in reason["evidence_refs"]
                and q["support"] == ("unresolved" if held else "well_supported")
                and reason["text"] == old and "father" in old and "parent" in new and new != old,
                f"{sid}/{key}: changed assessment or wording")
        if held:
            require(q["targets"] == [dict(record_id="rel3", field="/subject_id")]
                    and index["rel3"]["subject_id"] is None and q["null_reason"] == "unresolved",
                    f"{sid}: changed royal-service bearer")
        changes.append(dict(id=key, assessment=qid, prior=old, result=new,
                            filiation=kin["id"], line=line))
    for change in changes:
        index[change["id"]]["text"] = change["result"]
    return changes
