"""Supply the action citations omitted from specific inherited summaries.

The dispatcher verifies the exact prior version. Context outside an action
can be significant in its own right. Never discard an existing citation or
infer that a different explanation must cite every target.
"""

from .storage import decisions_for, require
from .validator import _witness, local_index


_PREFIXES = ("Inherited source-local interpretation retained:", "Source-local inherited interpretation:")


def errors(record):
    for reason in record["reasoning"]:
        text = reason["text"].strip()
        if not text or text in _PREFIXES:
            yield f"empty reasoning {reason['id']}"


def decisions():
    return decisions_for("citations", key="reason")


def repair(record, plan, original):
    literal, _ = _witness(record["document"], original)
    index = local_index(record)
    actions = {a["id"]: a for e in record["entries"] if (a := e.get("action"))}
    step, = plan
    key = step["reason"]
    reason, claim = index[key], index[step["claim"]]
    require(reason in record["reasoning"] and reason["text"].startswith(_PREFIXES)
            and not reason["premise_refs"] and not reason.get("supporting_evidence_refs")
            and [q for q in record["qualifications"] if q["reasoning_ref"] == key] == [claim]
            and claim["support"] == "well_supported" and "alternatives" not in claim,
            f"{key}: changed or shared explanation")
    targets = [actions[t["record_id"]] for t in claim["targets"] if t["field"] == "/type"]
    require(targets and [[a["id"], a["type"], a["evidence"]] for a in targets] == step["actions"],
            f"{key}: changed action targets")

    def tokens(ref):
        spans = index[ref]["spans"]
        require(all("character_start" not in s for s in spans), f"{ref}: partial token")
        return {(s["line"], i) for s in spans for i in range(s["token_start"], s["token_end"])}

    prior = reason["evidence_refs"]
    require(prior and prior == step["prior"] and all(n == 5 for ref in prior for n, _ in tokens(ref)),
            f"{key}: changed opening context")
    # A full-line citation may already contain the verb. Two actions can
    # also cite the same clause, or a more specific span inside it.
    covered = set().union(*(tokens(ref) for ref in prior))
    additions = []
    for action in targets:
        for ref in action["evidence"]:
            cells = tokens(ref)
            if not cells <= covered:
                additions.append([ref, [s["line"] for s in index[ref]["spans"]], literal[ref]])
                covered.update(cells)
    require(additions and additions == step["add"], f"{key}: different or missing action evidence")
    edit = dict(id=key, added=[ref for ref, _, _ in additions])
    if reason["text"] == _PREFIXES[0] + " ":
        require(step.get("text", "").strip() and literal[edit["added"][0]] == "szu ba-ti"
                and [a["type"] for a in targets] in (["receipt"], ["receipt", "return"]),
                f"{key}: expected a receipt explanation")
        edit["prior"] = reason["text"]
        reason["text"] = step["text"]
    else:
        require("text" not in step, f"{key}: preserve existing reasoning")
    prior.extend(edit["added"])
    return [edit]


def matches(record, plan, original):
    """Cite local spelling parallels without equating their bearers."""
    literal, _ = _witness(record["document"], original)
    index = local_index(record)
    edits = []
    for step in plan:
        key = step["reason"]
        reason = index[key]
        claims = [q for q in record["qualifications"] if q["reasoning_ref"] == key]
        require(len(claims) == 1 and claims[0]["id"] == step["claim"]
                and any(t["field"] == "/search_form" for t in claims[0]["targets"])
                and reason["text"] == step["before"] and reason["evidence_refs"] == step["prior"],
                f"{key}: changed name assessment")
        refs = step["refs"]
        changes = set(refs) ^ set(step["prior"])
        require(len(refs) == len(set(refs)) and changes and step["text"].strip()
                and {k: literal[k] for k in changes} == step["literals"],
                f"{key}: changed comparison")
        reason.update(text=step["text"], evidence_refs=refs)
        edits.append(dict(id=key, prior=step["prior"], result=refs, reworded=step["before"] != step["text"]))
    return edits


def context(record, plan, original):
    """Correct a template's assertion only on the assessed local clause."""
    literals, _ = _witness(record["document"], original)
    index = local_index(record)
    changes = []
    for key, old, text, before, refs in plan:
        reason = index[key]
        require(reason in record["reasoning"] and reason["text"] == old
                and reason["evidence_refs"] == before and text.strip() and text != old
                and set(before) <= set(refs) <= literals.keys() and len(set(refs)) == len(refs),
                f"{key}: changed wording or citation set")
        changes.append(dict(id=key, prior=old, result=text, before=before, refs=refs))
    for edit in changes:
        index[edit["id"]].update(text=edit["result"], evidence_refs=edit["refs"])
    return changes
