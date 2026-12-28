"""Bind reviewed restrictions on adding stock and its uses to the amounts."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("portions", key="cue")


def _marker(lines, line):
    require(1 <= line <= len(lines), "partitive outside source")
    marks = str.maketrans("", "", "[]#!<>?*")
    positions = [n for n, token in enumerate(line_tokens(lines[line - 1]))
                 if token.translate(marks) in {"sza3-ba", "sza3-bi", "sza3-bi-ta"}]
    require(len(positions) == 1, "expected one partitive in this clause")
    return positions[0]


def _first_line(measure, index):
    terms = (measure.get("expression") or {}).get("terms")
    require(terms and measure["function"] == "amount" and measure["adopted"]
            and measure["adopted"]["components"], "expected a written adopted amount")
    return min(span["line"] for term in terms for key in term["evidence"]
               for span in index[key]["spans"])


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="portion")
    index = local_index(record)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    evidence = {ev["id"] for ev in record["document"]["evidence"]}
    reasons = {r["id"] for r in record["reasoning"]}
    require(plan and len({d["cue"] for d in plan}) == len(plan), "missing or repeated clause")
    prepared = []
    for step in plan:
        line = step["cue"]
        pos = _marker(editor.lines, line)
        whole, dependent = step["whole"], step["dependent"]
        keys = whole + dependent
        require(whole and dependent and len(set(keys)) == len(keys) and set(keys) <= hosts.keys()
                and {hosts[k]["id"] for k in whole}.isdisjoint(hosts[k]["id"] for k in dependent)
                and len({hosts[k]["part_id"] for k in keys}) == 1, "changed account levels")
        starts = {k: _first_line(index[k], index) for k in keys}
        # An inclusive panel can continue or close after the marked subgroup.
        require(min(starts[k] for k in whole) <= line <= min(starts[k] for k in dependent)
                and len({index[k]["adopted"]["dimension"] for k in keys}) == 1,
                "changed amount sequence or dimension")
        require(step["text"].strip() and step["refs"] and set(step["refs"]) <= evidence
                and set(step.get("premises", ())) <= reasons, "missing local basis")
        prepared.append((step, pos, keys))

    changes = []
    for step, pos, keys in prepared:
        cue = editor.anchor(step["cue"], pos, pos + 1)
        refs = [ref for k in keys for ref in index[k]["evidence"]]
        qid = editor.qualify([dict(record_id=k, field="/adopted") for k in keys],
                             "well_supported", ["permitted_use"], step["text"],
                             list(dict.fromkeys([cue, *refs, *step["refs"]])),
                             premise_refs=step.get("premises"))
        changes.append(dict(id=cue, assessment=qid, measurements=keys))
    return changes
