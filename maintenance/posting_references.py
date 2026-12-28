"""Keep disputed applicability with its existing role proposals.

A supported occurrence may belong to a narrower scope. Only reviewed references
move into the options. A null or omitted role in these options excludes the
attachment, while the independent mention, place or date stays in the source.
"""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("posting_references", key="claim")


def _check(record, step, ix, lines):
    q = ix[step["claim"]]
    require(q in record["qualifications"] and q["support"] == "ambiguous"
            and q.get("null_reason") == "unresolved"
            and q.get("alternatives", {}).get("exhaustive") is False,
            f"{q['id']}: changed applicability assessment")
    require(step["basis"].strip() and step["words"] and step["links"]
            and all(line_tokens(lines[n - 1]) == words for n, words in step["words"]),
            f"{q['id']}: missing or changed source context")
    bound = [q, ix[q["reasoning_ref"]]]
    options = q["alternatives"]["options"]
    pending = []
    for host, channel, key, ref in step["links"]:
        entry, obj = ix[host], ix[key]
        role = dict(record_id=key, field="/role")
        target = dict(record_id=key, field="/ref")
        require(channel in ("participants", "places", "dates") and entry in record["entries"]
                and obj in (entry.get(channel) or []) and obj["role"] is None
                and ref and obj["ref"] == ref and obj["evidence"]
                and ix[ref] in (record["document"]["dates"] if channel == "dates" else record["mentions"]),
                f"{key}: changed attachment")
        require([t for other in record["qualifications"] for t in other["targets"]
                 if t["record_id"] == key] == [role] and role in q["targets"],
                f"{key}: competing assessment")
        bound.extend([entry, ix[ref]])
        pairs = []
        for option in options:
            matches = [a["value"] for a in option["assignments"] if a["target"] == role]
            require(len(matches) <= 1, f"{key}: repeated proposal")
            if matches:
                pairs.append((option, ref if matches[0] is not None else None))
        require(any(value for _, value in pairs), f"{key}: no positive proposal")
        pending.append((obj, target, pairs))
    require(digest(encode(bound)) == step["binding"], f"{q['id']}: changed posting or options")
    return q, pending


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    keys = [key for step in plan for _, _, key, _ in step["links"]]
    require(keys and len(keys) == len(set(keys)) and decisions()[record["document"]["source_id"]][1] == plan,
            "changed or repeated posting decisions")
    checked = [_check(record, step, ix, lines) for step in plan]
    edits = []
    for step, (q, pending) in zip(plan, checked, strict=True):
        for obj, target, pairs in pending:
            q["targets"].append(target)
            for option, value in pairs:
                option["assignments"].append(dict(target=dict(target), value=value))
            obj["ref"] = None
        edits.append(dict(id=q["id"], links=step["links"], reason=step["basis"]))
    return edits
