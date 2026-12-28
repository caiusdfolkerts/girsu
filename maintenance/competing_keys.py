"""Reconcile local spelling decisions with independent grammatical and documentary claims."""
from copy import deepcopy

from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, local_index


def decisions():
    return decisions_for("competing_keys", key="mention")


def binding(record, step):
    ix = local_index(record)
    doc = record["document"]
    keys = [step["mention"], *step["context"]]
    target = dict(record_id=step["mention"], field="/search_form")
    claims = [q for q in record["qualifications"] if target in q["targets"]]
    objects = [ix[k] for k in keys] + claims
    objects += [ix[q["reasoning_ref"]] for q in objects if "reasoning_ref" in q]
    refs = {ref for obj in objects for field in ("evidence", "evidence_refs")
            for ref in obj.get(field, [])}
    refs.update(mark["evidence_ref"] for obj in objects for mark in obj.get("reading_marks", []))
    return digest(encode([doc["source_id"], doc["source_version"], objects,
                          [ix[k] for k in sorted(refs)]]))


def _check(record, ix, evidence, step):
    key, keep, drop = step["mention"], step["keep"], step["drop"]
    target = dict(record_id=key, field="/search_form")
    mention = ix[key]
    literal = "\n".join(evidence[k] for k in mention["evidence"])
    spelling = mention["search_form"]
    full = conservative_search_form(literal)
    claims = record["qualifications"]
    assessed = [q for q in claims if target in q["targets"]]
    require(mention in record["mentions"] and mention["kind"] == "person"
            and literal == mention["literal"] and literal != full and spelling
            and full in {spelling, spelling + "-ta"}
            and {q["id"] for q in assessed} == {keep, *drop}
            and len(assessed) == 1 + len(drop)
            and all(not {"alternatives", "null_reason"} & q.keys() for q in assessed)
            and all(a["target"] != target for q in claims
                    for option in q.get("alternatives", {}).get("options", [])
                    for a in option["assignments"])
            and binding(record, step) == step["pin"], f"{key}: changed reading or assessment")
    for q in assessed:
        note = ix[q["reasoning_ref"]]
        require(not note["premise_refs"] and not note.get("supporting_evidence_refs")
                and sum(r["reasoning_ref"] == note["id"] for r in claims) == 1
                and all(note["id"] not in other["premise_refs"] for other in record["reasoning"])
                and all(q["id"] not in other["premise_refs"] for other in record["reasoning"])
                and all(mark in ix[keep].get("reading_marks", []) for mark in q.get("reading_marks", [])),
                f"{key}: dependent reasoning or missing mark")
        if q["id"] != keep:
            require(q["targets"] == [target], f"{key}: shared discarded assessment")
    mode = step["mode"]
    retained = ix[keep]
    require(step["reason"].strip() and mode in {"hold", "retain", "split"}
            and ("spelling_" + key) not in ix, f"{key}: invalid decision")
    if mode == "split":
        others = [t for t in retained["targets"] if t != target]
        scope = ix[step["scope"]]
        require(not drop and retained["support"] == "ambiguous"
                and scope["support"] == "well_supported" and scope["targets"] == others
                and [t["field"] for t in others] == ["/participants", "/scope_refs"]
                and ix[others[0]["record_id"]]["participants"][0]["ref"] == key
                and ix[others[1]["record_id"]]["subject_id"] == key
                and "q_spelling_" + key not in ix and "reason_spelling_" + key not in ix,
                f"{key}: changed documentary scope")
    elif mode == "retain" and retained["targets"] != [target]:
        require(drop and retained["support"] == "well_supported" and len(retained["targets"]) == 2
                and retained["targets"][0] == target
                and retained["targets"][1]["field"] == "/search_form"
                and ix[retained["targets"][1]["record_id"]]["search_form"] is None
                and any(q["targets"] == [retained["targets"][1]] and q["support"] == "unresolved"
                        and q.get("null_reason") for q in claims), f"{key}: changed seal spelling")
    else:
        require(retained["targets"] == [target] and drop and retained["support"] == "ambiguous"
                and (mode != "retain" or full == spelling + "-ta"),
                f"{key}: changed spelling scope")


def repair(record, plan, original):
    evidence, _ = _witness(record["document"], original)
    ix = local_index(record)
    claims = [qid for row in plan for qid in [row["keep"], *row["drop"]]]
    require(plan and len(plan) == len({row["mention"] for row in plan})
            and len(set(claims)) == len(claims), "missing or repeated spelling")
    for step in plan:
        _check(record, ix, evidence, step)
    remove, edits = set(), []
    for step in plan:
        key, mode = step["mention"], step["mode"]
        mention = ix[key]
        target = dict(record_id=key, field="/search_form")
        claim = ix[step["keep"]]
        note = ix[claim["reasoning_ref"]]
        old = mention["search_form"]
        if mode == "split":
            claim["targets"].remove(target)
            claim = deepcopy(claim)
            note = deepcopy(note)
            claim.update(id="q_spelling_" + key, reasoning_ref="reason_spelling_" + key)
            note["id"] = claim["reasoning_ref"]
            record["qualifications"].append(claim)
            record["reasoning"].append(note)
        for discarded in step["drop"]:
            prior = ix[discarded]
            reason = ix[prior["reasoning_ref"]]
            remove.update((discarded, reason["id"]))
            claim["impact"] = list(dict.fromkeys(claim["impact"] + prior["impact"]))
            note["evidence_refs"] = list(dict.fromkeys(note["evidence_refs"] + reason["evidence_refs"]))
        for k in step["context"]:
            if ix[k] in record["mentions"]:
                note["evidence_refs"] = list(dict.fromkeys(note["evidence_refs"] + ix[k]["evidence"]))
        claim["targets"] = [target]
        note["text"] = step["reason"]
        if mode == "retain":
            claim["support"] = "well_supported"
        else:
            claim["null_reason"] = "unresolved"
            claim["alternatives"] = dict(exhaustive=False, options=[
                dict(id="spelling_" + key, assignments=[dict(target=target.copy(), value=old)])])
            mention["search_form"] = None
        edits.append(dict(mention=key, prior=old, assessment=claim["id"], mode=mode,
                          retired=step["drop"], basis=note["text"]))
    for field in ("qualifications", "reasoning"):
        record[field][:] = [obj for obj in record[field] if obj["id"] not in remove]
    return edits
