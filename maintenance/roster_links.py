"""Assess reviewed correspondences between named parties on the same witness."""
from . import local_basis
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("roster_links", key="id")


def _pin(record, ix, lines, step):
    key = step["id"]
    z = ix[key]
    require(step["assess"] == [key] and z["type"] == "local_coreference"
            and z["members"] and len(z["members"]) >= 2
            and all(ix[m]["kind"] == "person" for m in z["members"]), "different named group")
    basis = local_basis._pin(record, ix, lines, step)
    require(type(step["hold"]) is bool, "missing decision")
    if step["hold"]:
        require(len(z["members"]) == 2 and encode(record).count(encode(key).strip()) == 1
                and all(o == z or o["type"] != "local_coreference"
                        or set(o["members"] or []).isdisjoint(z["members"])
                        for o in record["relations"]), "dependent or overlapping link")
    return digest(encode([basis, step["hold"]]))


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    step, = plan
    require(_pin(record, ix, lines, step) == step["pin"], "changed correspondence")
    if not step["hold"]:
        return local_basis.repair(record, [dict(step, pin=local_basis._pin(record, ix, lines, step))],
                                  original)
    editor = RecordBuilder._for_edit(record, original, namespace="roster_link")
    z = ix[step["id"]]
    target = dict(record_id=z["id"], field="/members")
    option = dict(id=editor.new_id("candidate"),
                  assignments=[dict(target=target.copy(), value=z["members"])])
    refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["lines"]]
    z["members"] = None
    key = editor.qualify([target], "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                         step["text"], refs, null_reason="unresolved",
                         alternatives=dict(exhaustive=False, options=[option]))
    return [dict(id=z["id"], assessment=key, targets=[target])]
