"""Preserve two distinguishable caption roles, with their earlier reach held jointly."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("paired_applications", key="claim")


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), f"{sid}: changed predecessor or plan")
    step, = plan
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    q = ix[step["claim"]]
    near = ix[step["near"]]
    pair = [ix[k] for k in step["clear"]]
    require(near in record["entries"] and len(pair) == 2 and all(z in near["participants"] for z in pair)
            and [z["role"] for z in pair] in (["intermediary", "document_party"],
                                               ["supervisor", "associated_person"])
            and [z["ref"] for z in pair] == step["refs"]
            and [[literal[k] for k in z["evidence"]] for z in pair] == step["captions"]
            and all(line_tokens(lines[n - 1]) == words for n, words in step["words"]),
            f"{sid}: changed closing captions")
    rows = step["rows"]
    keys = [k for host, left, right in rows for k in (left, right)]
    targets = [dict(record_id=k, field="/role") for k in keys]
    options = q["alternatives"]["options"]
    require(q["support"] == "ambiguous" and q.get("null_reason") == "unresolved"
            and not q["alternatives"]["exhaustive"] and q["targets"] == targets
            and len(set(keys)) == len(keys) == 2 * len(rows) and len(rows) > 1
            and len(options) == len(step["scopes"]) and step["reason"].strip()
            and not any(a["record_id"] in keys for other in record["qualifications"]
                        if other != q for a in other["targets"]),
            f"{sid}: changed paired assessment")
    for host, left, right in rows:
        entry = ix[host]
        for k, clear in zip((left, right), pair, strict=True):
            obj = ix[k]
            require(entry in record["entries"] and entry != near and obj in entry["participants"]
                    and obj == dict(clear, id=k, role=None), f"{k}: different party or evidence")
    new_targets = [dict(record_id=k, field="/ref") for k in keys]
    proposals = []
    for option, scope in zip(options, step["scopes"], strict=True):
        expected, updates = [], []
        for i, (host, left, right) in enumerate(rows):
            active = host in scope
            for j, clear in enumerate(pair):
                pos = 2 * i + j
                expected.append(dict(target=targets[pos], value=clear["role"] if active else None))
                updates.append(dict(target=dict(new_targets[pos]), value=clear["ref"] if active else None))
        require(option["assignments"] == expected, f"{sid}: changed scope")
        proposals.append(updates)
    for i, k in enumerate(keys):
        ix[k].update(role=pair[i % 2]["role"], ref=None)
    q["targets"] = new_targets
    for option, proposal in zip(options, proposals, strict=True):
        option["assignments"] = proposal
    editor = RecordBuilder._for_edit(record, original, namespace="paired")
    claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], list(ix[q["reasoning_ref"]]["evidence_refs"]))
    return [dict(id=q["id"], roles=claim, links=keys, near=step["near"])]
