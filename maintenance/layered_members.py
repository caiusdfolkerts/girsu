"""Bind the reviewed operands inside pre-existing documentary recap scopes."""
from collections import Counter
from fractions import Fraction

from .accounts import _axis
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import local_index


def decisions():
    return decisions_for("layered_members", key="target")


def binding(record, step):
    ix = local_index(record)
    z = ix[step["scope"]]
    keys = [z["id"], z["subject_id"], *z["scope_refs"], *step["refs"], *step["premises"]]
    keys.extend(ix[q]["reasoning_ref"] for q in step["premises"])
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], [ix[k] for k in keys],
                          {k: v for k, v in step.items() if k != "binding"}]))


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="layer")
    ix = local_index(record)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    targets = {e["membership"]["target_measurement_ref"] for e in record["entries"] if "membership" in e}
    held = {t["record_id"] for q in record["qualifications"] if q["support"] != "well_supported"
            for t in q["targets"] if t["field"] in {"/adopted", "/function", "/subject_ref", "/scope_refs"}}
    require(plan, "empty recap plan")
    seen, inputs = set(), set()
    for step in plan:
        key, members = step["target"], step["members"]
        host, z = hosts[key], ix[step["scope"]]
        require(key not in targets and host["id"] not in seen and "membership" not in host
                and not held.intersection([key, *members, z["id"]])
                and host["kind"] in {"total", "subtotal"} and z in record["relations"]
                and z["type"] == "unclassified" and z["subject_id"] == host["id"]
                and binding(record, step) == step["binding"], f"{key}: changed recap or scope")
        require(len(set(members)) == len(members) >= 2 and key not in members
                and not inputs.intersection(members)
                and all(hosts[k]["part_id"] == host["part_id"] and hosts[k]["id"] in z["scope_refs"]
                        for k in members), f"{key}: overlapping or out-of-scope operands")
        ms = [ix[k] for k in [*members, key]]
        require(all(m["function"] == "amount" and m["adopted"] and m.get("expression") for m in ms)
                and len({_axis(m["adopted"]) for m in ms}) == 1, f"{key}: different bases")
        positions = []
        residual = Counter()
        for m in ms:
            start = ix[m["expression"]["terms"][0]["evidence"][0]]["spans"][0]
            positions.append((start["line"], start["token_start"], start.get("character_start", 0)))
            for unit, value in m["adopted"]["components"].items():
                residual[unit] += Fraction(value) * (-1 if m["id"] == key else 1)
        require(positions == sorted(set(positions)) and not any(residual.values())
                and step["text"].strip() and all(ix[q] in record["qualifications"]
                    and ix[q]["support"] == "well_supported" for q in step["premises"]),
                f"{key}: changed order, component check or assessment")
        seen.add(host["id"])
        inputs.update(members)
    edits = []
    for step in plan:
        key, members = step["target"], step["members"]
        host, mid = hosts[key], editor.new_id("membership")
        host["membership"] = dict(id=mid, target_measurement_ref=key,
                                  state="complete", member_measurement_ids=list(members))
        claim = editor.qualify([dict(record_id=mid, field=p) for p in ("/state", "/member_measurement_ids")],
                               "well_supported", ["evidence_dependence", "permitted_use"],
                               step["text"], step["refs"], step["premises"])
        edits.append(dict(id=host["id"], target=key, membership=mid, assessment=claim))
    return edits
