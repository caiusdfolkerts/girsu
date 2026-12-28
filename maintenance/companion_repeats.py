"""Connect assessed companion measurements of the same documentary posting."""

from collections import defaultdict
from copy import deepcopy

from .author import RecordBuilder
from .correspondence import _check_operands, _local_witness
from .storage import decisions_for, digest, encode, require
from .validator import _witness, correspondence, local_index


def decisions():
    return decisions_for("companion_repeats", group="groups")


def binding(record, groups):
    return digest(encode([record, groups]))


def _targets(record):
    targets = defaultdict(list)
    for q in record["qualifications"]:
        for t in q["targets"]:
            targets[t["record_id"], t["field"]].append(q)
    return targets


def repair(record, plan, original):
    groups = plan["groups"]
    require(groups and binding(record, groups) == plan["pin"], "changed companion plan or record")
    doc = record["document"]
    _witness(doc, original)
    after = deepcopy(record)
    builder = RecordBuilder._for_edit(after, original, namespace="companion")
    index = local_index(record)
    items = {x["id"]: x for e in record["entries"] for x in e.get("items") or []}
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    repeats = {r["id"]: r for r in record["relations"] if r["type"] == "repeated_representation"}
    used = {mid for r in repeats.values() for mid in r["members"] or []}
    held = {key for key, qs in _targets(record).items() if any(q["support"] != "well_supported" for q in qs)}
    disputed = {key for key, field in held}
    additions = []
    for group in groups:
        targets, premises, anchors, new = [], [], [], []
        require(group["reason"].strip() and group["pairs"] and group["claims"], "missing companion basis")
        for key in group["claims"]:
            q = index[key]
            require(q in record["qualifications"] and q["support"] == "well_supported",
                    "uncertain companion assessment")
            note = index[q["reasoning_ref"]]
            anchors.extend(note["evidence_refs"])
            premises.append(note["id"])
        for key in group["context"] + group["links"]:
            require(index[key] in record["relations"] and key not in disputed,
                    "changed companion context")
            premises.append(key)
            anchors.extend(index[key]["evidence"])
        for left, right, x, y, basis in group["pairs"]:
            rid = f"repeat_{left}_{right}"
            require(left in owners and right in owners and rid not in index and rid not in repeats
                    and used.isdisjoint([left, right]) and x < y, "missing or repeated companion")
            a, b = pair = [index[left], index[right]]
            first, second = owners[left], owners[right]
            pa, pb = index[first["part_id"]], index[second["part_id"]]
            envelope = (pa["kind"], pb["kind"]) == ("tablet", "envelope")
            require(first != second and (envelope or pa == pb)
                    and all(_local_witness(m, part, index)
                            and any(span["line"] == line for key in m["evidence"]
                                    for span in index[key]["spans"])
                            for m, part, line in ((a, pa, x), (b, pb, y))),
                    "changed companion witnesses")
            require(a["function"] == b["function"] and a["function"] in {"amount", "rate"}
                    and a["adopted"] and b["adopted"], "changed companion reading")
            refs = a["evidence"] + b["evidence"]
            premises.extend([left, right])
            if a["function"] == "rate":
                require(basis in repeats and basis not in disputed, "missing repeated population")
                base = repeats[basis]
                require(len(base["members"] or []) == 2
                        and all(not m["adopted"].get("time_basis_ref")
                                and any(owners[k] == entry and index[k]["function"] == "amount"
                                        and index[k]["subject_ref"] == m["adopted"]["population_ref"]
                                        for k in base["members"])
                                for entry, m in ((first, a), (second, b))),
                        "changed rate basis")
                refs.extend(base["evidence"])
                premises.append(basis)
            else:
                require(envelope and not basis, "unexpected amount pairing")
            rel = dict(id=rid, type="repeated_representation", members=[left, right])
            if group["context"]:
                mappings = correspondence._operands(pair, items)
                require(envelope and mappings and group["maps"] == [list(v) for v in sorted(mappings)],
                        "changed local designations")
                rel["documentary_correspondence"] = dict(
                    scope="source_local_tablet_envelope", context_relation_refs=group["context"],
                    item_pairs=[dict(left_item_id=i, right_item_id=j) for i, j in sorted(mappings)])
                targets.append(dict(record_id=rid, field="/documentary_correspondence"))
            else:
                require(not group["maps"], "unexpected local designations")
                _check_operands(a, b, first, second, items, held, basis, rid)
            targets.append(dict(record_id=rid, field="/members"))
            rel["evidence"] = list(dict.fromkeys(refs + anchors))
            new.append(rel)
            used.update([left, right])
            repeats[rid] = rel
        after["relations"].extend(new)
        qid = builder.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                              group["reason"], list(dict.fromkeys(k for r in new for k in r["evidence"])),
                              premise_refs=list(dict.fromkeys(premises)))
        for r in new:
            if "documentary_correspondence" in r:
                require(correspondence.supported(after, r, [index[k] for k in r["members"]],
                                                 items, _targets(after)), "unsupported local pairing")
            additions.append(dict(id=r["id"], members=r["members"], qualification=qid))
    for name in ("relations", "qualifications", "reasoning"):
        record[name].extend(after[name][len(record[name]):])
    return additions
