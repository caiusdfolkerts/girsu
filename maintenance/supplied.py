"""Bind the editorial evidence of assessed fields without changing the readings."""

from collections import defaultdict

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _notation, local_index, resolve_target


def decisions():
    return decisions_for("supplied")


def _marks(editor, steps):
    marks = []
    for line, first, stop, literal, condition in steps:
        key = editor.anchor(line, first, stop)
        require(condition in {"restored", "queried", "editorial_correction", "damaged"}
                and editor.literal([key]) == literal and _notation(condition, None, literal, editor.lines),
                f"{key}: editorial notation differs at line {line}")
        marks.append(dict(evidence_ref=key, condition=condition))
    require(marks, "missing editorial evidence")
    return marks


def _extend(index, claim, targets, marks):
    q = index[claim]
    reason = index[q["reasoning_ref"]]
    require(q["support"] == "well_supported" and "alternatives" not in q and "null_reason" not in q,
            f"{claim}: competing assessment")
    q["targets"].extend(targets)
    if "evidence_dependence" not in q["impact"]:
        q["impact"].append("evidence_dependence")
    for mark in marks:
        if mark not in q.setdefault("reading_marks", []):
            q["reading_marks"].append(mark)
        if mark["evidence_ref"] not in reason["evidence_refs"]:
            reason["evidence_refs"].append(mark["evidence_ref"])


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original)
    index = local_index(record)
    assessed = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            assessed[target["record_id"], target["field"]].append(q)
    edits = []
    for step in plan:
        targets, prior = [], set()
        for key, path, value in step["targets"]:
            target = dict(record_id=key, field=path)
            require(value is not None and resolve_target(index, target) == value,
                    f"{key}{path}: changed field")
            for q in assessed[key, path]:
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        f"{key}{path}: disputed field")
                prior.add(q["id"])
            require(target not in targets, f"{key}{path}: duplicate target")
            targets.append(target)
        require(targets and sorted(prior) == step.get("alongside", []) and step.get("extend") not in prior,
                "missing or already assessed restoration targets")
        marks = _marks(editor, step["marks"])
        if "extend" in step:
            claim = step["extend"]
            _extend(index, claim, targets, marks)
        else:
            refs = list(dict.fromkeys([*step["refs"], *(m["evidence_ref"] for m in marks)]))
            claim = editor.qualify(targets, "well_supported", ["evidence_dependence"],
                                   step["text"], refs, step["premises"], reading_marks=marks)
        for target in targets:
            assessed[target["record_id"], target["field"]].append(dict(id=claim, support="well_supported"))
        edits.append(dict(id=claim, targets=targets, marks=marks))
    return edits
