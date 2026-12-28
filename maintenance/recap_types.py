"""Refine the index on a reviewed account level without altering its operands."""

from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("recap_types", key="item")


def _field(key, path):
    return {"record_id": key, "field": path}


def _claims(record, step, index):
    keys = [step["measure"], *step["members"]]
    fields = {(k, "/subject_ref") for k in keys}
    fields.update((index[k]["subject_ref"], "/type_id") for k in keys)
    fields.update({(step["entry"], "/items"), (step["entry"], "/membership"),
                   (step["membership"], "/state"), (step["membership"], "/member_measurement_ids")})
    return [q for q in record["qualifications"] if any(
        (v["record_id"], v["field"]) in fields for v in q["targets"])]


def binding(record, index, step):
    """Fingerprint the reviewed subjects, operands, grounds and exact source anchors."""
    measures = [index[k] for k in [step["measure"], *step["members"]]]
    claims = _claims(record, step, index)
    return digest(encode([
        record["document"]["source_version"], index[step["membership"]], measures,
        [index[m["subject_ref"]] for m in measures], claims,
        [index[q["reasoning_ref"]] for q in claims],
        [index[k] for k in step["refs"]],
    ]))


def _prepare(record, step, index, evidence, owners):
    item, entry, measure = step["item"], step["entry"], step["measure"]
    old, new = step["prior"], step["result"]
    host, subject, amount = index[entry], index[item], index[measure]
    group = host.get("membership")
    require(host in record["entries"] and host["kind"] in {"total", "subtotal", "calculation"}
            and subject in host["items"] and amount in host["measurements"]
            and amount["subject_ref"] == item and owners[item] == [measure]
            and old == subject["type_id"] and old != new
            and (old == "unclassified" and new in {"sheep", "goat", "lamb", "ox", "flour"}
                 or old == "sheep" and new == "lamb"),
            f"{item}: changed recap subject or class")
    members = step["members"]
    require(group and group["id"] == step["membership"] and group["state"] == "complete"
            and group["target_measurement_ref"] == measure
            and group["member_measurement_ids"] == members
            and members and len(set(members)) == len(members) and measure not in members,
            f"{item}: changed membership")
    if host["kind"] == "calculation":
        recipe = amount.get("derivation", {})
        require(new == "flour" and recipe.get("operation") == "sum_members"
                and recipe.get("membership_id") == group["id"] and not amount["evidence"],
                f"{item}: changed calculation")
    else:
        require(amount["expression"] and amount["evidence"] and not amount.get("derivation"),
                f"{item}: missing written recap")
    keys = [*members, measure]
    refs = step["refs"]
    require(step["text"].strip() and refs and len(refs) == len(set(refs))
            and set(refs) <= evidence.keys(), f"{item}: missing assessment or anchors")
    for key in keys:
        m = index[key]
        require(m["function"] == "amount" and (key == measure or
                index[m["subject_ref"]]["type_id"] == new and m["expression"])
                and (not m["evidence"] or set(m["evidence"]).intersection(refs)),
                f"{key}: changed amount, operand type or citation")
    require(not subject["designation"] or set(subject["designation"]) <= set(refs),
            f"{item}: missing designation")
    claims = _claims(record, step, index)
    require(all(q["support"] == "well_supported" and "alternatives" not in q for q in claims)
            and step["binding"] == binding(record, index, step),
            f"{item}: changed evidence, assessment or operand")
    direct = [q for q in claims if _field(item, "/type_id") in q["targets"]]
    claim = step.get("claim")
    if claim:
        require(direct == [index[claim]], f"{item}: changed type assessment")
        why = index[index[claim]["reasoning_ref"]]
        require(not why["premise_refs"] and not why.get("supporting_evidence_refs")
                and sum(q["reasoning_ref"] == why["id"] for q in record["qualifications"]) == 1
                and set(why["evidence_refs"]) <= set(refs), f"{item}: shared or dependent reason")
    else:
        require(not direct and "q_recap_type_" + item not in index
                and "reason_recap_type_" + item not in index,
                f"{item}: existing assessment")
    return subject


def repair(record, plan, original):
    """Apply a fixed set of item edits after checking every step against the source."""
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    owners = {}
    for entry in record["entries"]:
        for m in entry.get("measurements") or ():
            owners.setdefault(m["subject_ref"], []).append(m["id"])
    require(plan and len({step["item"] for step in plan}) == len(plan),
            "missing or repeated recap decision")
    subjects = [_prepare(record, step, index, evidence, owners) for step in plan]
    shared = {}
    for step in plan:
        if claim := step.get("claim"):
            pair = (step["text"], step["refs"])
            require(shared.setdefault(claim, pair) == pair, f"{claim}: competing reason revisions")
    edits = []
    for step, subject in zip(plan, subjects, strict=True):
        item = step["item"]
        subject["type_id"] = step["result"]
        claim = step.get("claim")
        if claim:
            q = index[claim]
            index[q["reasoning_ref"]].update(text=step["text"], evidence_refs=step["refs"])
            if "evidence_dependence" not in q["impact"]:
                q["impact"].append("evidence_dependence")
        else:
            claim, reason = "q_recap_type_" + item, "reason_recap_type_" + item
            record["qualifications"].append(dict(id=claim, targets=[_field(item, "/type_id")],
                support="well_supported", impact=["meaning", "evidence_dependence"],
                reasoning_ref=reason))
            record["reasoning"].append(dict(id=reason, evidence_refs=step["refs"],
                premise_refs=[], text=step["text"]))
        edits.append(dict(id=item, target=step["measure"], membership=step["membership"],
                          prior=step["prior"], result=step["result"], assessment=claim))
    return edits
