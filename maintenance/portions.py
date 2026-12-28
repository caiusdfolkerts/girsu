"""Bind reviewed restrictions on adding stock and its uses to the amounts."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import line_tokens, local_index


def decisions():
    return decisions_for("portions")


def _marker(lines, line, token):
    require(1 <= line <= len(lines), "partitive outside source")
    marks = str.maketrans("", "", "[]#!<>?*")
    words = line_tokens(lines[line - 1])
    if token is not None:
        require(0 <= token < len(words) and words[token] == "sza3", "changed account reference")
        return token
    positions = [n for n, token in enumerate(words)
                 if token.translate(marks) in {"sza3-ba", "sza3-bi", "sza3-bi-ta"}]
    require(len(positions) == 1, "expected one partitive in this clause")
    return positions[0]


def _start(measure, index):
    terms = (measure.get("expression") or {}).get("terms")
    require(terms and measure["function"] == "amount" and measure["adopted"]
            and measure["adopted"]["components"], "expected a written adopted amount")
    return min((span["line"], span["token_start"]) for term in terms for key in term["evidence"]
               for span in index[key]["spans"])


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="portion")
    index = local_index(record)
    hosts = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    evidence = {ev["id"] for ev in record["document"]["evidence"]}
    reasons = {r["id"] for r in record["reasoning"]}
    clauses = {(d["cue"], tuple(sorted(d["whole"]))) for d in plan}
    require(plan and len(clauses) == len(plan), "missing or repeated clause")
    prepared = []
    for step in plan:
        line = step["cue"]
        pos = _marker(editor.lines, line, step.get("token"))
        whole, dependent = step["whole"], step["dependent"]
        keys = whole + dependent
        require(whole and dependent and len(set(keys)) == len(keys) and set(keys) <= hosts.keys()
                and {hosts[k]["id"] for k in whole}.isdisjoint(hosts[k]["id"] for k in dependent)
                and len({hosts[k]["part_id"] for k in keys}) == 1, "changed account levels")
        starts = {k: _start(index[k], index) for k in keys}
        # An inclusive panel can continue or close after the marked subgroup.
        if "token" in step:
            # Bare sza3 introduces the reference figure after the smaller posting.
            require(all(starts[k] < (line, pos) for k in dependent)
                    and all(starts[k][0] == line and starts[k][1] > pos for k in whole),
                    "changed reverse comparison")
        else:
            require(min(starts[k][0] for k in whole) <= line <= min(starts[k][0] for k in dependent),
                    "changed amount sequence")
        require(len({index[k]["adopted"]["dimension"] for k in keys}) == 1,
                "changed amount dimension")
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
