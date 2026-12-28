"""Index the counted dur3 classes with documented local donkey-class controls."""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("equid_classes", key="item")


def _protection(record):
    locked = set()
    for q in record["qualifications"]:
        keys = [*q["targets"]]
        for option in q.get("alternatives", {}).get("options", []):
            keys.extend(x["target"] for x in option["assignments"])
        for target in keys:
            if target["field"].split("/")[1] in {"type_id", "designation", "native_term_id"}:
                locked.add(target["record_id"])
    return locked


def _check(index, entry, item, value, line, lines, evidence):
    host, subject = index[entry], index[item]
    require(subject in host["items"] and subject["type_id"] == value
            and host["kind"] in {"detail", "subtotal", "balance"},
            f"{item}: changed role or class")
    m, = [m for m in host["measurements"] if m["subject_ref"] == item]
    require(m["function"] == "amount" and (m.get("adopted") or {}).get("dimension") == "count"
            and not m.get("derivation") and m["expression"]["rule"] == "entity_count",
            f"{item}: expected written headcount")
    refs = subject["designation"]
    require(refs and subject["native_term_id"] == native_term_id(refs, evidence),
            f"{item}: changed native designation")
    anchor, = [sp for k in refs for sp in index[k]["spans"]]
    require(1 <= line <= len(lines), f"{item}: invalid source line")
    words = line_tokens(lines[line - 1])
    start, end = anchor["token_start"], anchor["token_end"]
    require(anchor["line"] == line and words[start] == "dur3"
            and not set(words).intersection({"apin-bi", "hi-a", "nu"})
            and " ".join(words[start:end]) == evidence[refs[0]],
            f"{item}: changed class or panel")
    operands = [sp for term in m["expression"]["terms"]
                for key in term["evidence"] for sp in index[key]["spans"]]
    require(operands and all(sp["line"] == line for sp in operands)
            and max(sp["token_end"] for sp in operands) == start,
            f"{item}: missing adjacent count")
    return host, subject


def repair(record, plan, original):
    evidence, lines = _witness(record["document"], original)
    index = local_index(record)
    protected = _protection(record)
    require(plan and len({step["item"] for step in plan}) == len(plan),
            "missing or repeated equid class")
    changes = []
    for step in plan:
        key, other = step["item"], step["parallel"]
        require(key not in protected and step["reason"].strip(), f"{key}: disputed or unsupported class")
        host, subject = _check(index, step["entry"], key, "unclassified",
                               step["line"], lines, evidence)
        parallel, control = _check(index, step["control"], other, "donkey",
                                  step["control_line"], lines, evidence)
        require(host["part_id"] == parallel["part_id"] and
                subject["native_term_id"] == control["native_term_id"] == step["term"],
                f"{key}: dissimilar control")
        q = index[step["basis"]]
        require(q["support"] == "well_supported" and "alternatives" not in q and
                any(t["field"] == "/type_id" and index[t["record_id"]].get("type_id") == "donkey"
                    and index[t["record_id"]].get("native_term_id") == "atf:dur3" for t in q["targets"]),
                f"{key}: missing local dur3 assessment")
        basis = index[q["reasoning_ref"]]
        require(any(ref in basis["evidence_refs"] for target in q["targets"]
                    if target["field"] == "/type_id"
                    for ref in index[target["record_id"]]["designation"]),
                f"{key}: unattested basis")
        changes.append(dict(id=key, field="type_id", prior="unclassified", result="donkey",
                            line=step["line"], parallel=other, control_line=step["control_line"],
                            basis=q["id"], reason=step["reason"]))
    for change in changes:
        index[change["id"]]["type_id"] = change["result"]
    return changes
