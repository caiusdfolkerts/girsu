"""Expose assessed documentary correspondence at measurement level.

The caller verifies the exact post-selection version before applying a plan.
These decisions add no inferred correspondence, conversions or merged items.
"""

from functools import cache
from pathlib import Path

from .accounts import _item_signature, _value_signature
from .storage import require
from .validator.common import local_index, walk


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "correspondence.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        sid, version, left, right, authority, qid = line.split("\t")
        prior, plan = pins.setdefault(sid, (version, []))
        require(version == prior and left != right and all(
            {left, right}.isdisjoint(pair[:2]) for pair in plan
        ), f"{sid}: conflicting correspondence decisions")
        plan.append((left, right, authority, qid))
    return {sid: (version, tuple(plan)) for sid, (version, plan) in pins.items()}


def _compatible(left, right, items):
    """Use the accounting validator's supported-reading signatures."""
    if (left["function"] not in {"amount", "rate"}
            or left["function"] != right["function"]
            or not left["adopted"] or not right["adopted"]
            or left["subject_ref"] not in items or right["subject_ref"] not in items):
        return False
    first, second = items[left["subject_ref"]], items[right["subject_ref"]]
    return (first["type_id"] is not None
            and _item_signature(first, True) == _item_signature(second, True)
            and _value_signature(left["adopted"], items, True)
            == _value_signature(right["adopted"], items, True))


def _local_witness(measurement, part, index):
    return any(
        all(any(r["start"] <= span["line"] < r["end"] for r in part["line_ranges"])
            for span in index[key]["spans"])
        for key in measurement["evidence"]
    )


def _named_pair(authority, first, second, reason, index, held):
    """The reviewed named postings disambiguate equal amounts in one panel."""
    a, b = authority.split(",")
    left, right = index[a], index[b]
    require(left in first.get("participants", []) and right in second.get("participants", [])
            and left["role"] == right["role"] and left["ref"] != right["ref"]
            and not any(k in {a, b, left["ref"], right["ref"]} for k, _ in held),
            f"{authority}: unsupported named pairing")
    def positions(refs):
        return {(span["line"], pos) for ref in refs for span in index[ref]["spans"]
                for pos in range(span["token_start"], span["token_end"])}

    anchors = positions(reason["evidence_refs"])
    for participant in (left, right):
        require(anchors.intersection(positions(index[participant["ref"]]["evidence"])),
                f"{authority}: named posting absent from assessment")
    return left["evidence"] + right["evidence"]


def _check_operands(a, b, first, second, items, held, authority, label):
    require(_compatible(a, b, items)
            and sum(_compatible(a, m, items) for m in second["measurements"]) == 1
            and sum(_compatible(m, b, items) for m in first["measurements"]) == 1,
            f"{label}: incompatible or non-unique correspondence")
    inputs = {x["id"] for m in (a, b) for _, x in walk(m) if "id" in x}
    inputs.update(m["subject_ref"] for m in (a, b))
    inputs.update(m["adopted"].get("population_ref") for m in (a, b))
    inputs.update(m["adopted"].get("time_basis_ref") for m in (a, b))
    require(not any(k in inputs and not field.startswith("/attributes/")
                    for k, field in held)
            and not any(k in {first["id"], second["id"]}
                        and field in {"/part_id", "/measurements", "/items"}
                        for k, field in held)
            and (authority, "/members") not in held,
            f"{label}: unresolved correspondence dependency")


def repair(record, plan, original=None):
    """Add the pinned measurement pairs and extend their existing assessments.

    Check the whole plan before mutating anything. A positive entry-level
    correspondence is sufficient only for a unique compatible pair inside
    its two entries. A shared direct assessment must bind both measures and
    uniquely identify their counterparts, or explicitly delimit the names.
    """
    doc = record["document"]
    sid = doc["source_id"]
    index = local_index(record)
    parts = {p["id"]: p for p in doc["parts"]}
    items = {x["id"]: x for e in record["entries"] for x in e.get("items") or []}
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    grouped = {k for rel in record["relations"] if rel["type"] == "repeated_representation"
               for k in rel["members"] or []}
    held = {(t["record_id"], t["field"]) for q in record["qualifications"]
            if q["support"] != "well_supported" for t in q["targets"]}
    additions = []
    for left, right, authority, qid in plan:
        label = f"{sid}/{left}/{right}"
        require(left in owners and right in owners and {left, right}.isdisjoint(grouped),
                f"{label}: missing or already grouped measurements")
        first, second = owners[left], owners[right]
        a, b = index[left], index[right]
        pa, pb = parts[first["part_id"]], parts[second["part_id"]]
        require((pa["kind"], pb["kind"]) == ("tablet", "envelope")
                and _local_witness(a, pa, index) and _local_witness(b, pb, index),
                f"{label}: expected two local witnesses")
        _check_operands(a, b, first, second, items, held, authority, label)
        q = index[qid]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "permitted_use" in q["impact"], f"{label}: missing support")
        targets = {(t["record_id"], t["field"]) for t in q["targets"]}
        reason = index[q["reasoning_ref"]]
        anchors = a["evidence"] + b["evidence"]
        if authority == qid or "," in authority:
            require(any({(left, field), (right, field)} <= targets
                        for field in ("/adopted", "/function")),
                    f"{label}: missing exact assessment scope")
            if authority == qid:
                scope = {k for k, _ in targets if k in owners}
                require(sum(_compatible(a, index[k], items) for k in scope
                            if owners[k]["part_id"] == pb["id"]) == 1
                        and sum(_compatible(index[k], b, items) for k in scope
                                if owners[k]["part_id"] == pa["id"]) == 1,
                        f"{label}: multiple counterparts in assessment")
            else:
                anchors += _named_pair(authority, first, second, reason, index, held)
            anchors += reason["evidence_refs"]
        else:
            relation = index[authority]
            require(relation in record["relations"] and relation["type"] == "repeated_representation"
                    and set(relation["members"] or []) == {first["id"], second["id"]}
                    and ((authority, "/members") in targets
                         or {(first["id"], "/kind"), (second["id"], "/kind")} <= targets),
                    f"{label}: missing entry correspondence")
            anchors += relation["evidence"]
        key = f"repeat_{left}_{right}"
        require(key not in index, f"{label}: occupied relation ID")
        additions.append((dict(id=key, type="repeated_representation", members=[left, right],
                               evidence=list(dict.fromkeys(anchors))), q, authority))
        grouped.update((left, right))
    edits = []
    for relation, q, authority in additions:
        record["relations"].append(relation)
        q["targets"].append(dict(record_id=relation["id"], field="/members"))
        edits.append(dict(id=relation["id"], members=relation["members"],
                          authority=authority, qualification=q["id"]))
    return edits
