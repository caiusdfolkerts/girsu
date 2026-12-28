"""Restrict a named la2-ia3 to the corresponding opening worker class."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("worker_scopes", key="relation")


def _lines(obj, index):
    return {span["line"] for key in obj["evidence"] for span in index[key]["spans"]}


def _supervisor(entry, kind, line, index):
    refs = [p.get("ref") for p in entry.get("participants", ()) if p["role"] == "supervisor"]
    require(entry["kind"] == kind and line in _lines(entry, index)
            and len(refs) == 1 and refs[0] in index and index[refs[0]]["kind"] == "person"
            and any(m["function"] == "amount" and index[m["subject_ref"]]["type_id"] == "personnel"
                    and line in _lines(m, index) for m in entry["measurements"]),
            "check numbered worker class and supervisor")
    return refs[0]


def _check(index, step, lines):
    rel, same = index[step["relation"]], index[step["same"]]
    start, end = index[step["opening"]], index[step["balance"]]
    a, b = step["lines"]
    require(1 <= a < b <= len(lines)
            and rel["type"] == "unclassified" and rel.get("native_label", "").split()[:1] == ["la2-ia3"]
            and rel["subject_id"] == end["id"] and "scope_refs" not in rel
            and start["part_id"] == end["part_id"] and b in _lines(rel, index)
            and all(b < j <= b + 2 and line_tokens(lines[j - 1]) == ["iri-ta", "nu-e3"]
                    for j in _lines(rel, index) - {b})
            and "la2-ia3" in line_tokens(lines[b - 1]), "check deficit clause")
    first = _supervisor(start, "detail", a, index)
    last = _supervisor(end, "balance", b, index)
    require(same["type"] == "local_coreference" and first != last
            and sorted(same["members"]) == sorted([first, last])
            and index[last]["literal"] == step["name"]
            and min(_lines(index[first], index)) in {a, a + 1}
            and min(_lines(index[last], index)) in {b, b + 1},
            "check separate occurrences of the same local supervisor")
    premise = index[step["basis"]]
    require(premise["support"] == "well_supported" and
            dict(record_id=same["id"], field="/members") in premise["targets"],
            "check prior supervisor assessment")
    return rel, start, end, same


def repair(record, plan, original):
    """Add only a class comparison. No arithmetic membership or worker identity."""
    editor = RecordBuilder._for_edit(record, original, namespace="class")
    index = local_index(record)
    require(plan and all(len({p[k] for p in plan}) == len(plan)
                         for k in ("relation", "balance", "opening")),
            "repeated worker class")
    work = [_check(index, step, editor.lines) for step in plan]
    result = []
    for step, (rel, start, end, same) in zip(plan, work):
        refs = list(dict.fromkeys(k for obj in (start, end, same, rel) for k in obj["evidence"]))
        rel["scope_refs"] = [start["id"]]
        qid = editor.qualify([dict(record_id=rel["id"], field="/scope_refs")],
                             "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["text"], refs, premise_refs=[step["basis"]])
        result.append(dict(id=rel["id"], opening=start["id"], balance=end["id"], qid=qid))
    return result
