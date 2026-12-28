"""Preserve candidate party readings on two exceptional column-end figures."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("column_parties", key="link")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(len(plan) == 2 and all(s["pin"] == binding(record, s) for s in plan),
            "different column evidence or party readings")
    require([lines[n - 1].strip() for n in (56, 116, 183, 184)] ==
            ["@column 3", "@column 5", "@reverse", "@column 1"], "changed column breaks")
    for s, n, p in zip(plan, (54, 182), (57, 187), strict=True):
        e, link, claim = ix[s["entry"]], ix[s["link"]], ix[s["claim"]]
        anchors = s["evidence"]
        require(e in record["entries"] and e["participants"] == [link]
                and link["role"] == "associated_person" and link["ref"] == s["party"]
                and ix[s["party"]]["evidence"] == link["evidence"]
                and e["measurements"][0]["adopted"] is None
                and e["action"]["state"] == "referenced" and e["action"]["type"] == "reference"
                and claim["targets"] == [dict(record_id=e["id"], field="/kind")]
                and not any(t["record_id"] == link["id"] for q in record["qualifications"]
                            for t in q["targets"]), "changed or contested column attachment")
        require(all(literal[k] for k in anchors)
                and {*link["evidence"], *e["evidence"]} <= set(anchors)
                and {ix[k]["spans"][0]["line"] for k in anchors} >= {54, 115, n, p}
                and ix[e["evidence"][0]]["spans"][0]["line"] == n
                and ix[link["evidence"][0]]["spans"][0]["line"] == p,
                "changed evidence for column comparison")
    editor = RecordBuilder._for_edit(record, original, namespace="colparty")
    changes = []
    for step in plan:
        link = ix[step["link"]]
        fields = [dict(record_id=link["id"], field="/" + k) for k in ("ref", "role")]
        prior = [dict(target=t, value=link[t["field"][1:]]) for t in fields]
        option = dict(id=editor.new_id("option"), assignments=prior)
        link.update(ref=None, role=None)
        qid = editor.qualify(fields, "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
            step["reason"], step["evidence"], null_reason="unresolved",
            premise_refs=[ix[step["claim"]]["reasoning_ref"]],
            alternatives=dict(exhaustive=False, options=[option]))
        changes.append(dict(id=link["id"], prior=prior, assessment=qid))
    return changes
