"""Recognize beneficiaries in separately measured provision sequences."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("menu_parties", key="first")


def _lines(x, obj):
    return {span["line"] for key in obj["evidence"] for span in x[key]["spans"]}


def _pin(record, plan):
    return digest(encode([record, {k: v for k, v in plan.items() if k != "pin"}]))


def repair(record, plan, original):
    step, = plan
    _, lines = _witness(record["document"], original)
    x = local_index(record)
    links = step["links"]
    require(links and step["first"] == links[0] and len(set(links)) == len(links)
            and step["pin"] == _pin(record, step) and step["text"].strip(),
            "changed provisions or interpretation")
    entries = {p["id"]: e for e in record["entries"] for p in (e.get("participants") or [])}
    cited = step["lines"]
    require(cited and cited == sorted(set(cited)) and all(
        1 <= n <= len(lines) and line_tokens(lines[n - 1]) for n in cited),
        "changed cited provisions")
    for key in links:
        p = x[key]
        host = entries[key]
        ref = x[p["ref"]]
        require(p["role"] == "associated_person" and ref in record["mentions"]
                and ref["kind"] in {"person", "collective", "unnamed_role_holder"}
                and host["kind"] in {"detail", "group"} and host["measurements"]
                and all(o["role"] not in {"recipient", "beneficiary"} for o in host["participants"])
                and sum(o["ref"] == p["ref"] for o in host["participants"]) == 1
                and all(_lines(x, z) and _lines(x, z) <= set(cited) for z in [ref, p, *host["measurements"]]),
                f"{key}: changed portion or party")
        require(not any(
            t["record_id"] == key or (
                t["record_id"] == host["id"] and t["field"] == "/participants"
                and q["support"] != "well_supported")
            for q in record["qualifications"] for t in q["targets"]),
            f"{key}: competing interpretation")
    editor = RecordBuilder._for_edit(record, original, namespace="menu")
    refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in cited]
    for key in links:
        x[key]["role"] = "beneficiary"
    q = editor.qualify([dict(record_id=k, field="/role") for k in links], "well_supported",
                       ["meaning", "evidence_dependence", "permitted_use"], step["text"], refs)
    return [dict(id=step["first"], links=links, assessment=q)]
