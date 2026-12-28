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


def _assessed(index, step, marks):
    """An existing positive assessment can itself depend on a supplied predicate."""
    claim = step["extend"]
    q = index[claim]
    require(set(step) == {"assessed", "marks", "targets", "extend"}
            and step["assessed"] and not step["targets"]
            and all(m["condition"] == "restored" for m in marks)
            and "evidence_dependence" not in q["impact"] and not q.get("reading_marks"),
            f"{claim}: expected previously unmarked predicate")
    for key, path, value in step["assessed"]:
        target = dict(record_id=key, field=path)
        require(target in q["targets"] and value is not None
                and resolve_target(index, target) == value, f"{key}{path}: changed predicate")
    _extend(index, claim, [], marks)
    return dict(id=claim, targets=[], marks=marks)


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original)
    index = local_index(record)
    assessed = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            assessed[target["record_id"], target["field"]].append(q)
    edits = []
    for step in plan:
        if "assessed" in step:
            edits.append(_assessed(index, step, _marks(editor, step["marks"])))
            continue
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


def queries(record, plan, original):
    """Mark queried signs independently of a separate gap in the expression."""
    index = local_index(record)
    editor = RecordBuilder._for_edit(record, original)
    edits = []
    for step in plan:
        key = step["term"]
        term = index[key]
        m = index[step["measurement"]]
        hold = dict(record_id=m["id"], field="/adopted")
        require(m["adopted"] is None and term in m["expression"]["terms"]
                and any(q["support"] in {"ambiguous", "unresolved"} and hold in q["targets"]
                        for q in record["qualifications"]),
                f"{key}: expected an independently held measurement")
        require(term["number"] is not None and not term.get("deleted")
                and term["evidence"] == step["refs"] and term["unit"] == step["unit"],
                f"{key}: changed numeral or unit")
        targets = []
        for ref, field, value in step["targets"]:
            target = dict(record_id=ref, field=field)
            require(ref == key and field in {"/number", "/unit"} and value is not None
                    and term[field[1:]] == value and target not in targets
                    and not any(target in q["targets"] for q in record["qualifications"]),
                    f"{key}: changed or previously assessed operand")
            targets.append(target)
        require(targets and targets[0]["field"] == "/number" and step["text"].strip(),
                f"{key}: missing assessment")
        line, first, stop, _, mark = step["mark"]
        require(mark == "queried" and stop == first + 1 and any(
            s["line"] == line and s["token_start"] <= first < s["token_end"] and "character_start" not in s
            for ev in term["evidence"] for s in index[ev]["spans"]), f"{key}: query outside term")
        marks = _marks(editor, [step["mark"]])
        refs = list(dict.fromkeys([*term["evidence"], marks[0]["evidence_ref"]]))
        claim = editor.qualify(targets, "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                               step["text"], refs, reading_marks=marks)
        edits.append(dict(id=claim, targets=targets, marks=marks))
    return edits
