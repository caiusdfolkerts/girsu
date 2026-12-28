"""Reassess explicit membership holds on inspected written summaries.

A row can have a secure place in a summary while its own number is unknown.
The reviewed list supplies the accounting scope. No amounts are evaluated.
"""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    pins = decisions_for("held_recaps", key="target", group="steps")
    for sid, (prior, plan) in pins.items():
        require(prior == plan["prior"], f"{sid}: changed prior for held recap")
    return pins


def _check_hold(record, index, membership, claim):
    key = membership["id"]
    require(claim in index and index[claim] in record["qualifications"], f"{key}: missing assessment")
    q = index[claim]
    paths = {(t["record_id"], t["field"]) for t in q["targets"]}
    rid = q["reasoning_ref"]
    required = (key, "/member_measurement_ids")
    require(membership["state"] == "unresolved" and membership["member_measurement_ids"] is None
            and q["support"] == "unresolved" and q.get("null_reason") in {"unresolved", "unreadable"}
            and "permitted_use" in q["impact"] and not q.get("alternatives") and not q.get("reading_marks")
            and required in paths and paths <= {required, (key, "/state")},
            f"{key}: expected isolated unresolved membership")
    for other in record["qualifications"]:
        if other["id"] == claim:
            continue
        require(other["reasoning_ref"] != rid and not any(
            t["record_id"] == key and (t["field"] != "/state" or other["support"] != "well_supported"
                                       or other.get("alternatives")) for t in other["targets"]),
            f"{key}: shared reasoning or competing membership claim")
    reason = index[rid]
    require(not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
            and not any(rid in note["premise_refs"] for note in record["reasoning"]),
            f"{key}: prior reasoning has separate dependencies")
    return q, reason


def _row(key, host, index, refs, axis):
    m = index[key]
    terms = (m.get("expression") or {}).get("terms")
    require(terms and m["function"] == "amount" and not m.get("derivation")
            and (m["adopted"] is None or m["adopted"]["dimension"] == axis),
            f"{key}: expected a compatible written amount")
    item = index.get(m["subject_ref"])
    require(item and item in (host.get("items") or []), f"{key}: changed subject")
    first, token = min((span["line"], span["token_start"]) for term in terms for ev in term["evidence"]
                       for span in index[ev]["spans"])
    require(any(span["line"] == first for ref in m["evidence"] if ref in refs
                for span in index[ref]["spans"]), f"{key}: amount evidence missing")
    return [first, token, item["native_term_id"]]


def _prepare(record, step, index, owners, lines, literals):
    target, members = step["target"], step["members"]
    keys = [*members, target]
    require(members and set(keys) <= owners.keys() and len(set(keys)) == len(keys)
            and step["state"] in {"complete", "partial"} and step["text"].strip()
            and step["axis"] in {"count", "area", "capacity", "mass"},
            f"{target}: missing or duplicate operands, state or reason")
    host = owners[target]
    membership = host.get("membership")
    require(host["kind"] in {"subtotal", "total"} and membership
            and membership["target_measurement_ref"] == target
            and all(owners[k]["kind"] in {"detail", "group"} and owners[k]["part_id"] == host["part_id"]
                    for k in members), f"{target}: changed summary, detail or part")
    q, reason = _check_hold(record, index, membership, step["claim"])
    refs = step["refs"]
    require(refs and len(set(refs)) == len(refs) and set(refs) <= literals.keys(),
            f"{target}: invalid evidence")
    rows = [_row(k, owners[k], index, refs, step["axis"]) for k in keys]
    positions = [(row[0], row[1]) for row in rows]
    require(rows == step["rows"] and positions == sorted(set(positions)),
            f"{target}: changed class or physical order")
    marker = step["marker"]
    end = positions[-1][0]
    tokens = line_tokens(lines[end - 1])
    if marker == "zi-ga":
        require(step["state"] == "partial" and 1 < end < len(lines)
                and tokens[-1:] == ["zi-ga"] and line_tokens(lines[end - 2])[:1] == ["szu-nigin2"]
                and line_tokens(lines[end - 2])[-1:] == ["gub-ba"]
                and line_tokens(lines[end])[-1:] == ["la2-ia3"]
                and all(any(index[k]["spans"][0]["line"] == n and literals[k].endswith(cue)
                            for k in refs) for n, cue in
                        ((end - 1, "gub-ba"), (end, "zi-ga"), (end + 1, "la2-ia3"))),
                f"{target}: missing surrounding account headings")
    else:
        require(marker in {"szunigin", "szu-nigin2", "sze-bi", "siki-bi"} and tokens[:1] == [marker]
                and any(literals[k].split()[:1] == [marker] and index[k]["spans"][0]["line"] == end
                        for k in refs), f"{target}: changed summary wording")
    premises = step.get("premises", [])
    require(len(premises) == len(set(premises)) and all(
        k in index and set(index[k].get("evidence", index[k].get("evidence_refs", []))) & set(refs)
        for k in premises), f"{target}: missing premise evidence")
    targets = [dict(record_id=membership["id"], field=path)
               for path in ("/state", "/member_measurement_ids")]
    for k in keys:
        field = "/adopted" if index[k]["adopted"] is not None else "/expression"
        targets.append(dict(record_id=k, field=field))
    # Unassigned positions document the limit of each partial reading. Restrict
    # live amounts against double counting without making them additive members.
    for k in step.get("unassigned", []):
        detail = owners[k]
        amount = index[k]
        require(detail["kind"] in {"detail", "group"} and detail["part_id"] == host["part_id"]
                and amount["function"] == "amount" and not amount.get("derivation")
                and any(span["line"] < end for ref in amount["evidence"] if ref in refs
                        for span in index[ref]["spans"]), f"{k}: missing unassigned detail")
        if amount["adopted"] is not None:
            require(amount["adopted"]["dimension"] == step["axis"], f"{k}: unrelated detail")
            targets.append(dict(record_id=k, field="/adopted"))
    if "item_note" in step:
        claim = step["item_note"]["claim"]
        require(claim in index and index[claim] in record["qualifications"], "missing item assessment")
        prior = index[claim]
        item = index[target]["subject_ref"]
        note = index[prior["reasoning_ref"]]
        require(prior["support"] == "well_supported" and not prior.get("alternatives")
                and prior["targets"] == [dict(record_id=item, field="/type_id")]
                and set(note["evidence_refs"]) & set(refs) and "membership" in note["text"]
                and note["text"] == step["item_note"]["old"] and step["item_note"]["new"].strip(),
                f"{target}: changed remark on recap classification")
    return membership, q, reason, targets


def repair(record, plan, original):
    """Update the same membership and assessment IDs, keeping value holds intact."""
    require(digest(encode(record)) == plan["prior"], "changed held recap predecessor")
    literals, lines = _witness(record["document"], original)
    index = local_index(record)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    steps = plan["steps"]
    keys = [k for step in steps for k in [*step["members"], step["target"]]]
    used = {k for e in record["entries"] if e.get("membership")
            for k in e["membership"]["member_measurement_ids"] or []}
    repeated = {k for rel in record["relations"] if rel["type"] == "repeated_representation"
                for k in rel["members"]}
    require(steps and len(keys) == len(set(keys)) and not set(keys) & (used | repeated)
            and not {owners[k]["id"] for k in keys if k in owners} & repeated,
            "overlapping or repeated held recap operands")
    for step in steps:
        pending = step.get("unassigned", [])
        require(bool(pending) == (step["state"] == "partial") and len(set(pending)) == len(pending)
                and set(pending) <= owners.keys() and not set(pending) & (set(keys) | used | repeated),
                "missing or overlapping partial scope")
    prepared = [_prepare(record, step, index, owners, lines, literals) for step in steps]
    edits = []
    for step, (membership, q, reason, targets) in zip(steps, prepared, strict=True):
        membership.update(state=step["state"], member_measurement_ids=list(step["members"]))
        q.pop("null_reason")
        q.update(support="well_supported", targets=targets,
                 impact=["meaning", "evidence_dependence", "permitted_use"])
        reason.update(text=step["text"], evidence_refs=list(step["refs"]),
                      premise_refs=list(step.get("premises", [])))
        edits.append(dict(id=membership["id"], target=step["target"], assessment=q["id"],
                          reason=reason["id"], state=step["state"], members=list(step["members"])))
        if "item_note" in step:
            patch = step["item_note"]
            key = index[patch["claim"]]["reasoning_ref"]
            index[key]["text"] = patch["new"]
            edits[-1]["item_note"] = key
    return edits
