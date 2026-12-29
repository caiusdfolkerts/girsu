"""Reassess specific printed readings and limit proposed extensions of local captions."""

from .author import RecordBuilder
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, extract_evidence, line_tokens, local_index, resolve_target, source_lines


def decisions():
    return decisions_for("proposed_readings", key="claim")


def _pin(record, ix, step):
    q = ix[step["claim"]]
    objects = [ix[t["record_id"]] for t in q["targets"]]
    context = [ix[k] for obj in objects for k in obj.get("scope_refs", [])]
    if "host" in step:
        context.append(ix[step["host"]])
    claims = [z for z in record["qualifications"] if any(t in q["targets"] for t in z["targets"])]
    notes = [ix[z["reasoning_ref"]] for z in claims]
    refs = [ix[k] for obj in objects + context + notes
            for field in ("evidence", "designation", "evidence_refs") for k in obj.get(field) or []]
    return digest(encode([record["document"]["source_version"], objects, context, claims, notes, refs,
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, step, lines):
    q = ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    mode, n = step["mode"], step["line"]
    require(q["support"] in {"unresolved", "ambiguous"} and "alternatives" not in q
            and not note["premise_refs"] and not note.get("supporting_evidence_refs")
            and not any(q["id"] in a["premise_refs"] for a in record["reasoning"])
            and [a for a in record["qualifications"] if a["reasoning_ref"] == note["id"]] == [q]
            and step["pin"] == _pin(record, ix, step) and step["text"].strip()
            and n in step["lines"] and len(step["lines"]) > 1
            and all(line_tokens(lines[k - 1]) for k in step["lines"]),
            "changed proposed reading")
    target = step["target"]
    obj = ix[target["record_id"]]
    anchors = obj.get("designation") or obj["evidence"]
    require(target in q["targets"] and resolve_target(ix, target) == step["prior"]
            and any(s["line"] == n for k in anchors for s in ix[k]["spans"])
            and all(a == q or a["support"] == "well_supported" or target not in a["targets"]
                    for a in record["qualifications"]), "changed or competing target")
    if mode == "scope":
        prior, keep = step["prior"], step["host"]
        host = ix[keep]
        options = step["options"]
        require(target["field"] == "/scope_refs" and obj in record["relations"]
                and obj["type"] == "unclassified" and obj["subject_id"] == keep
                and host in record["entries"] and prior != [keep]
                and all(ix[k] in record["entries"] for k in prior)
                and (any(s["line"] == n for k in host["evidence"] for s in ix[k]["spans"])
                     or (keep in prior and all(keep in opt for opt in options)))
                and options and all(opt and opt == [k for k in prior if k in opt] for opt in options)
                and set(prior) == set().union(*options), "changed caption extent")
    else:
        require(mode in {"adopt", "hold"} and target == q["targets"][0]
                and target["field"] in {"/type_id", "/day"}
                and not q.get("null_reason") and step["marks"]
                and all(t["field"] in {"/day", "/type_id", "/attributes/quality",
                                        "/attributes/quality/value", "/attributes/sex/value", "/value/code"}
                        and resolve_target(ix, t) is not None for t in q["targets"])
                and (mode != "hold" or (q["targets"] == [target] and target["field"] == "/type_id")),
                "changed item or reference day")
    for condition, spans, word in step.get("marks", ()):
        symbol = {"damaged": "#", "queried": "?", "restored": "["}
        require(condition in symbol and symbol[condition] in word
                and all(s["line"] == n for s in spans)
                and extract_evidence(dict(spans=spans), lines) == word, "changed marked sign")
    if "peer" in step:
        sid, version, readings = step["peer"]
        raw = _sources()[sid, version["sha256"]]
        other = source_lines(raw)
        require(target["field"] == "/day" and mode == "adopt"
                and sid != record["document"]["source_id"] and digest(raw) == version["sha256"]
                and readings and all(line_tokens(other[k - 1]) == words for k, words in readings),
                "changed comparative day labels")
    return q, note, obj


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({s["claim"] for s in plan}), "empty or duplicate proposals")
    ready = [_check(record, ix, s, lines) for s in plan]
    ed = RecordBuilder._for_edit(record, original, namespace="proposed")
    edits = []
    for step, (q, note, obj) in zip(plan, ready, strict=True):
        target, mode = step["target"], step["mode"]
        # A held alternative masks every target on the qualification in the
        # effective view. Isolate scope from the reading of the caption.
        if mode == "scope" and len(q["targets"]) > 1:
            q["targets"].remove(target)
            qid = ed.qualify([target.copy()], "ambiguous", list(q["impact"]),
                             step["text"], list(note["evidence_refs"]))
            q = record["qualifications"][-1]
            note = record["reasoning"][-1]
            require(q["id"] == qid and note["id"] == q["reasoning_ref"], "unexpected new scope")
        refs = [ed.anchor(k, 0, len(line_tokens(lines[k - 1]))) for k in step["lines"]]
        note.update(text=step["text"], evidence_refs=list(dict.fromkeys(note["evidence_refs"] + refs)))
        if "peer" in step:
            sid, version, readings = step["peer"]
            spans = [dict(line=k, token_start=0, token_end=len(words)) for k, words in readings]
            ref = ed.supporting_anchor(sid, version, spans, original=_sources()[sid, version["sha256"]])
            note["supporting_evidence_refs"] = [ref]
        for condition, spans, _ in step.get("marks", ()):
            mark = dict(condition=condition, evidence_ref=ed.anchors(spans))
            if mark not in q.setdefault("reading_marks", []):
                q["reading_marks"].append(mark)
        q["impact"] = list(dict.fromkeys(q["impact"] + ["meaning", "evidence_dependence", "permitted_use"]))
        if mode == "adopt":
            q["support"] = "well_supported"
        else:
            if mode == "hold":
                obj["type_id"] = None
                q["null_reason"] = "unresolved"
                options = [step["prior"]]
            else:
                obj["scope_refs"] = [step["host"]]
                options = step["options"]
            q["support"] = "ambiguous"
            q["alternatives"] = dict(exhaustive=False, options=[
                dict(id=ed.new_id("option"), assignments=[dict(target=target.copy(), value=value)])
                for value in options])
        edits.append(dict(claim=step["claim"], assessment=q["id"], target=target, mode=mode,
                          prior=step["prior"], result=resolve_target(ix, target)))
    ed.refresh()
    return edits
