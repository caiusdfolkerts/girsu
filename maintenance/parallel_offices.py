"""Use the adopted supervisory code for an explicitly qualified parallel office."""
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index
from .office_codes import marked


def decisions():
    return decisions_for("parallel_offices", key="id")


def binding(ix, ev, step):
    q = ix[step["assessment"]]
    titles = [ix[step[key]] for key in ("id", "parallel")]
    objects = [*titles, *(ix[t["subject_id"]] for t in titles), q, ix[q["reasoning_ref"]]]
    refs = {ref for obj in objects for key in ("evidence", "evidence_refs")
            for ref in obj.get(key, [])}
    return digest(encode([objects, [[ix[ref], ev[ref]] for ref in sorted(refs)]]))


def repair(record, plan, original):
    ix = local_index(record)
    ev, _ = _witness(record["document"], original)
    steps = []
    for step in plan:
        key = step["id"]
        title, other = ix[key], ix[step["parallel"]]
        q = ix[step["assessment"]]
        term = title["value"]["native_term"]
        require(binding(ix, ev, step) == step["binding"]
                and q["support"] == "well_supported" and "alternatives" not in q
                and {"record_id": key, "field": "/value/code"} in q["targets"]
                and all(x["record_id"] == key and x["field"] in {"/value/code", "/subject_id"}
                        for x in q["targets"])
                and title["subject_id"] != other["subject_id"] and other["type"] == "title"
                and other["value"] == {"code": "overseer",
                                       "native_term": term.translate(str.maketrans("", "", "[]#"))}
                and term in {"[nu]-banda3", "[nu-banda3", "[nu-banda3]", "[nu]-banda3#-gu4",
                             "[nu-banda3-gu4]", "nu-banda3#-[gu4]"}
                and len(title["evidence"]) == len(other["evidence"]) == 1
                and ev[title["evidence"][0]] == term
                and ev[other["evidence"][0]] == other["value"]["native_term"],
                f"{key}: changed accepted office or parallel")
        steps.append([key, "unclassified", "overseer", term, title["subject_id"],
                      {ref: ev[ref] for ref in title["evidence"]}, step["reason"]])
    edits = marked(record, steps, original)
    for step, edit in zip(plan, edits, strict=True):
        q = ix[step["assessment"]]
        reason = ix[q["reasoning_ref"]]
        target = ix[step["id"]]
        control = ix[step["parallel"]]
        refs = dict.fromkeys(reason["evidence_refs"])
        marks = list(q.get("reading_marks", []))
        for obj in (target, control):
            refs.update(dict.fromkeys(obj["evidence"] + ix[obj["subject_id"]]["evidence"]))
        for obj in (target, ix[target["subject_id"]]):
            for ref in obj["evidence"]:
                for flag, condition in (("[", "restored"), ("#", "damaged")):
                    if flag in ev[ref]:
                        mark = dict(evidence_ref=ref, condition=condition)
                        if mark not in marks:
                            marks.append(mark)
        q["reading_marks"] = marks
        reason.update(text=step["reason"], evidence_refs=list(refs))
        edit.update(assessment=q["id"], parallel=control["id"])
    return edits
