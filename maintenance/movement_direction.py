"""Preserve the Anshan journey while withholding its expressly provisional direction."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("movement_direction", key="claim")


def repair(record, plan, original):
    text, lines = _witness(record["document"], original)
    x = local_index(record)
    require(len(plan) == 1 and plan[0]["pin"] == digest(encode(record)), "changed predecessor")
    s = plan[0]
    host, loc, q, place = (x[s[k]] for k in ("host", "claim", "assessment", "ref"))
    target = dict(record_id=loc["id"], field="/role")
    mark, = loc["evidence"]
    action = host["action"]
    note = x[q["reasoning_ref"]]
    require(host in record["entries"] and host["places"] == [loc] and loc["ref"] == place["id"]
            and place in record["mentions"] and place["literal"] == "an-sza-an{ki}"
            and loc["role"] == "destination" and "native_label" not in loc
            and action["native_label"] == text[mark] == "an-sza-an{ki} du"
            and action["state"] == "stated" and action["evidence"] == [mark]
            and x[mark]["spans"] == [dict(line=s["line"], token_start=0, token_end=2)]
            and line_tokens(lines[s["line"] - 1]) == text[mark].split(), "changed motion clause")
    require(q["targets"] == [target] and q["support"] == "unresolved"
            and "alternatives" not in q and "null_reason" not in q
            and note["evidence_refs"] == [mark] and note["text"] == s["reason"]
            and "provisionally travel toward Anshan" in note["text"]
            and [z for z in record["qualifications"] if target in z["targets"]] == [q],
            "different directional assessment")
    editor = RecordBuilder._for_edit(record, original, namespace="motion")
    opt = dict(id=editor.new_id("opt"), assignments=[dict(target=target, value=loc["role"])])
    loc["role"] = None
    q.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[opt]))
    return [dict(id=loc["id"], assessment=q["id"], option=opt["id"])]
