"""Partial membership for two royal-gur accounts with an open position."""

from .accounts import expression_components
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("grain_lists", key="target")


def _positions(record, ix, step):
    host, target = ix[step["entry"]], step["target"]
    pending, members = step["pending"], step["members"]
    keys = [*members, pending, target]
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    require(step["state"] == "partial" and members and len(keys) == len(set(keys))
            and set(keys) <= owners.keys() and owners[target] is host and host["kind"] == "total"
            and "membership" not in host and not any("alternatives" in q for q in record["qualifications"]),
            "changed grain account or reading")
    used = {k for e in record["entries"] if e.get("membership")
            for k in e["membership"]["member_measurement_ids"] or []}
    repeated = {k for z in record["relations"] if z["type"] == "repeated_representation"
                for k in z["members"]}
    require(not set(keys) & (used | repeated) and not {owners[k]["id"] for k in keys} & repeated,
            "overlapping grain positions")
    pos = {}
    for key in keys:
        m, entry = ix[key], owners[key]
        item = ix[m["subject_ref"]]
        require(entry["part_id"] == host["part_id"] and entry["measurements"] == [m]
                and (key == target or entry["kind"] == "detail")
                and item in entry["items"] and m["function"] == "amount" and "derivation" not in m
                and all(ev in step["refs"] for ev in m["evidence"]), "changed grain position")
        pos[key] = min(a["line"] for ev in m["evidence"] for a in ix[ev]["spans"])
        if key == pending and m["adopted"] is None:
            require(item["type_id"] == "barley" and m["expression"] is None and any(
                q.get("null_reason") == "not_written" and q["support"] == "unresolved" and
                all(dict(record_id=key, field=f) in q["targets"] for f in ("/expression", "/adopted"))
                for q in record["qualifications"]), "changed unnumbered row")
            continue
        a = m["adopted"] or {}
        require(item["type_id"] == ("bread" if key == pending else "barley")
                and a.get("dimension") == "capacity" and a["standard_ref"] is None
                and a.get("native_standard", {}).get("native_term_id") == "atf:gur%20lugal"
                and expression_components(m["expression"]) == a["components"],
                "changed grain, bread or native standard")
    ordered = sorted(pos, key=pos.get)
    require([k for k in ordered if k != pending] == members + [target]
            and pos[pending] < pos[target] and sorted(set(pos.values())) == step["lines"]
            and len(step["lines"]) == len(pos), "changed grain order")
    return ordered


def _context(sid, ix, step, ordered, lines):
    def row(n):
        return " ".join(line_tokens(lines[n - 1]))
    end = step["lines"][-1]
    require(row(6).endswith("sze gur lugal") and row(end).startswith("szunigin ")
            and step["text"].strip() and all(k in ix for k in step["premises"]),
            "missing royal heading, recap or grounds")
    if sid == "P108592":
        require(step["lines"] == [6, 9, 11, 13, 16] and step["pending"] == ordered[1]
                and ix[ordered[1]]["adopted"] is None
                and [row(n) for n in (9, 10, 17, 18)] ==
                    ["gur", "sze apin-la2", "sag-nig2-gur11-ra-kam", "sza3-bi-ta"]
                and row(16).endswith("sze gur lugal"), "changed principal or grain heading")
    else:
        require(sid == "P108593" and len(ordered) == 25 and end == 66
                and step["lines"][18] == 50 and step["pending"] == ordered[18]
                and ix[ix[ordered[18]]["subject_ref"]]["native_term_id"] == "atf:ninda"
                and row(50) == "1(barig) 2(disz) sila3 ninda erin2-e gu7"
                and row(7).startswith("a2 hun-ga2 ") and row(30) == "sze erin2-e szu ti-a"
                and all(row(n).startswith("nig2-ka9 ") for n in (35, 46, 52, 63, 65))
                and row(67) == "a2 hun-ga2 u3 " + row(30) and row(68) == "nig2-ka9-ta szu su-ba",
                "changed workforce account")


def repair(record, plan, original):
    require(len(plan) == 1, "expected one grain account")
    step = plan[0]
    require(step["pin"] == digest(encode([record, {k: v for k, v in step.items() if k != "pin"}])),
            "changed grain account or decision")
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    ordered = _positions(record, ix, step)
    _context(record["document"]["source_id"], ix, step, ordered, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="grain_list")
    mid = editor.new_id("membership")
    ix[step["entry"]]["membership"] = dict(id=mid, target_measurement_ref=step["target"],
                                         state="partial", member_measurement_ids=step["members"][:])
    targets = [dict(record_id=mid, field=f) for f in ("/state", "/member_measurement_ids")]
    targets.extend(dict(record_id=k, field="/adopted") for k in ordered if ix[k]["adopted"] is not None)
    claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["text"], step["refs"][:], step["premises"][:])
    return [dict(id=step["entry"], added=[mid, claim, record["qualifications"][-1]["reasoning_ref"]])]
