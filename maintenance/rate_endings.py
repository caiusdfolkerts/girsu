"""Preserve the editorial basis of a rate separately from the numerical terms."""
import re

from .author import RecordBuilder
from .storage import decisions_for, require
from .supplied import _marks
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("rate_endings", key="measure")


def _marker(editor, ix, step):
    key, ref = step["measure"], step["ref"]
    m = ix[key]
    terms = (m.get("expression") or {}).get("terms", [])
    refs = set(m["evidence"]).union(*(t.get("unit_evidence", ()) for t in terms))
    marks = step["marks"]
    require(m["function"] == "rate" and ref in refs and marks, f"{key}: changed rate evidence")
    n, _, end, *_ = marks[0]
    require(any(x["line"] == n and x["token_start"] < end <= x["token_end"] for x in ix[ref]["spans"])
            and all(a == n and b == end for a, _, b, _, _ in marks),
            f"{key}: detached ending")
    tokens = line_tokens(editor.lines[n - 1])
    token = tokens[end - 1]
    match = re.search(r"(?:-\[?ta|^\[ta|-t\[a)[#?!\]]*$", token)
    require(match, f"{key}: missing distributive")
    prefix = " ".join([*tokens[:end - 1], token[:match.start()]])
    expected = {name for mark, name in (("?", "queried"), ("#", "damaged")) if mark in match.group()}
    if "[" in match.group() or prefix.rfind("[") > prefix.rfind("]"):
        expected.add("restored")
    require(expected & {"queried", "restored"} and sorted(expected) == sorted(z[-1] for z in marks),
            f"{key}: changed condition on the ending")
    return _marks(editor, marks)


def _extend(ix, step, target, marks):
    q = ix[step["branch"]]
    options = q["alternatives"]["options"]
    m = ix[step["measure"]]
    terms = m["expression"]["terms"]
    require(q["support"] == "ambiguous" and not q["alternatives"]["exhaustive"]
            and len(options) == len(terms) == 1 and q["reading_marks"] == marks
            and dict(record_id=m["id"], field="/adopted") in q["targets"]
            and terms[0]["number"] is terms[0]["unit"] is None
            and [a["target"]["record_id"] for a in options[0]["assignments"]]
            == [terms[0]["id"], terms[0]["id"], m["expression"]["id"]], "changed supplied rate option")
    q["targets"].append(target)
    options[0]["assignments"].append(dict(target=target.copy(), value="rate"))
    return q["id"]

def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="rate")
    ix = local_index(record)
    targets = {t["record_id"] for q in record["qualifications"] for t in q["targets"] if t["field"] == "/function"}
    require(plan and len(plan) == len({p["measure"] for p in plan}), "empty or duplicate rate decision")
    edits = []
    for step in plan:
        key = step["measure"]
        require(key not in targets and not ("hold" in step and "branch" in step),
                f"{key}: competing assessment")
        marks = _marker(editor, ix, step)
        target = dict(record_id=key, field="/function")
        refs = [step["ref"], *(z["evidence_ref"] for z in marks)]
        for n in step.get("parallel", []):
            refs.append(editor.anchor(n, 0, len(line_tokens(editor.lines[n - 1]))))
        refs = list(dict.fromkeys(refs))
        held = "hold" in step or "branch" in step
        if held:
            require(ix[key]["adopted"] is None, f"{key}: retained amount")
            ix[key]["function"] = None
        if "branch" in step:
            claim = _extend(ix, step, target, marks)
        elif held:
            option = dict(id=editor.new_id("option"), assignments=[dict(target=target.copy(), value="rate")])
            claim = editor.qualify([target], "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                                   step["hold"], refs, null_reason="unresolved", reading_marks=marks,
                                   alternatives=dict(exhaustive=False, options=[option]))
        else:
            reading = "queried" if any(z["condition"] == "queried" for z in marks) else "supplied"
            note = (f"The rate reading uses the {reading} distributive ending at line {step['marks'][0][0]}. "
                    "The operands and their numerical use retain their separate assessments.")
            claim = editor.qualify([target], "well_supported", ["evidence_dependence"], note, refs, reading_marks=marks)
        edits.append(dict(measure=key, assessment=claim, held=held))
    return edits
