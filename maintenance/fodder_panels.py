"""Connect the two successive named barley lines to their own stock and rate rows."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("fodder_panels", key="grain")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    require(len(plan) == 2 and all(s["pin"] == binding(record, s) for s in plan),
            "different named feed panels")
    require(len({s["party"] for s in plan}) == 2 and
            len({s["grain"] for s in plan}) == 2, "repeated party or grain posting")
    pending = []
    first = 5
    for step in plan:
        grain, person = ix[step["grain"]], ix[step["party"]]
        rows = [ix[k] for k in step["scope"]]
        end = step["line"]
        mark, line = step["mark"], step["caption"]
        amount, = grain["measurements"]
        label = text[mark]
        require(grain in record["entries"] and amount["function"] == "amount"
                and ix[amount["subject_ref"]]["type_id"] == "barley"
                and ix[amount["subject_ref"]]["designation"] == [mark]
                and label in {"sze", "sze#"} and grain["evidence"] == [line]
                and person["kind"] == "person" and text[line].endswith(" " + label + " " + person["literal"])
                and {p["line"] for k in [mark, line, *person["evidence"]] for p in ix[k]["spans"]} == {end},
                "different grain caption")
        require(end - first in {3, 4} and len(rows) == len(set(step["scope"])),
                "changed panel boundary")
        anchors = []
        for n in range(first, end):
            group = [e for e in rows if ix[e["evidence"][0]]["spans"][0]["line"] == n]
            require(group and all(e in record["entries"] and e["kind"] == "detail"
                                  and e["evidence"] == group[0]["evidence"] for e in group)
                    and [m["function"] for e in group for m in e["measurements"]] == ["amount", "rate"],
                    "changed count or rate pairing")
            ev, = group[0]["evidence"]
            require(("udu" if n < first + 3 else "sila4") in text[ev]
                    and "sila3" in text[ev] and "-ta" in text[ev], "changed animal provision")
            anchors.append(ev)
        links = [p for e in [grain, *rows] for p in e.get("participants") or []]
        require(links and all(p["role"] == "associated_person" and p["ref"] == person["id"]
                              for p in links) and all(e["evidence"][0] in anchors for e in rows)
                and not any(z.get("subject_id") == grain["id"] and z.get("scope_refs")
                            for z in record["relations"]), "different or already linked block")
        pending.append((step, label, [*anchors, line, mark, *person["evidence"]]))
        first = end + 1
    editor = RecordBuilder._for_edit(record, original, namespace="fodder")
    changes = []
    for step, label, anchors in pending:
        rid = editor.add("relations", dict(type="unclassified", subject_id=step["grain"],
            scope_refs=list(step["scope"]), native_label=label, evidence=[step["mark"]],
            value=dict(code="unclassified", native_term=label)), "rel")
        marks = [dict(condition="damaged", evidence_ref=k)
                 for k in (step["mark"], anchors[-1]) if "#" in text[k]]
        q = editor.qualify([dict(record_id=rid, field="/scope_refs")], "well_supported",
            ["meaning", "evidence_dependence", "permitted_use"], step["reason"], anchors,
            **({"reading_marks": marks} if marks else {}))
        changes.append(dict(id=rid, subject=step["grain"], scope=step["scope"], assessment=q))
    return changes
