"""Reassess marked lexical proposals with separate, bound textual comparisons.

Local attachment has its own assessment. A supplied case ending or damaged
title needs evidence distinct from the spelling of the preceding name.
"""

from copy import deepcopy

from .author import RecordBuilder
from .key_conditions import _conditioned
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("parallel_spellings", group="readings", key="claim")


def binding(record, index, plan):
    ids = [k for step in plan["readings"] for k in (step["claim"], *step.get("refs", {}))]
    claims = [index[k] for k in ids]
    notes = [index[q["reasoning_ref"]] for q in claims]
    names = {step["mention"] for step in plan["readings"]}
    objects = {t["record_id"] for q in claims for t in q["targets"]}
    owners = [(e["id"], e.get("kind"), e.get("evidence", []), p["id"])
              for e in record["entries"] for p in e.get("participants") or [] if p.get("ref") in names]
    objects.update(k for _, _, _, k in owners)
    objects.update(r["id"] for r in record["relations"]
                   if names.intersection((r.get("subject_id"), r.get("object_id"))))
    refs = {ref for n in notes for ref in n["evidence_refs"]}
    refs.update(ref for k in objects for ref in index[k].get("evidence", []))
    refs.update(ref for _, _, evidence, _ in owners for ref in evidence)
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], claims, notes, owners,
                          [index[k] for k in sorted(objects | refs)],
                          {k: v for k, v in plan.items() if k != "pin"}]))


def _panel(lines, panel):
    numbers, checksum = panel
    require(len(numbers) >= 2 and sorted(set(numbers)) == numbers
            and 1 <= numbers[0] and numbers[-1] <= len(lines), "invalid comparison bounds")
    rows = [line_tokens(lines[n - 1]) for n in numbers]
    require(all(rows) and digest(encode(rows)) == checksum, "changed comparison context")
    spans = [dict(line=n, token_start=0, token_end=len(tokens))
             for n, tokens in zip(numbers, rows, strict=True)]
    return [word for row in rows for word in row], spans


def _ordered(words, landmarks):
    # Match written phrases in order, allowing intervening postings.
    start = 0
    for term in landmarks:
        tokens = term.split()
        match = next((i for i in range(start, len(words)) if words[i:i + len(tokens)] == tokens), None)
        require(tokens and match is not None, "different ordered context")
        start = match + len(tokens)


def _peers(record, plan, local):
    sid = record["document"]["source_id"]
    used = {sid, *(x["source_id"] for x in record.get("supporting_sources", []))}
    seen = {tuple(local)}
    peers = []
    order = plan["order"]
    for step in plan["readings"]:
        phrase = step["key"] + step.get("ending", "")
        require(len(order) >= 3 and any(f" {phrase} " in f" {part} " for part in order),
                "missing contextual spelling")
    _ordered([w if "<<" in w or ">>" in w else conservative_search_form(w) for w in local], order)
    for name, version, panel in plan["peers"]:
        raw = _sources().get((name, version["sha256"]))
        require(name not in used and raw and digest(raw) == version["sha256"]
                and len(raw) == version["bytes"] and version["encoding"] == "utf-8"
                and raw.split(maxsplit=1)[0] == ("&" + name).encode(), "missing or repeated witness")
        words, spans = _panel(source_lines(raw), panel)
        require(tuple(words) not in seen, "duplicate comparison")
        seen.add(tuple(words))
        used.add(name)
        if name == "P111299":
            require(sid == "P112992" and peers, "unrelated reversed pair")
            _ordered(words, ["ba-zi-ir", "ki# ur#-szu-ga-lam-ma-ta", "na-ba-sa6 szu ba-ti"])
        else:
            _ordered(words, order)
            if sid == "P206226" and name == "P340509":
                _ordered(words, ["lu2-{d}nin-gir2-su ug3-IL2 e2-udu#"])
            for step in plan["readings"]:
                _ordered(words, [step["key"] + step.get("ending", "")])
        peers.append((name, version, spans, raw))
    require(peers and (sid != "P112992" or "P111299" in used), "missing comparison")
    return peers


def _check(record, ix, step, literal, spans):
    q = ix[step["claim"]]
    k = step["mention"]
    m = ix[k]
    key = step["key"]
    ending = step.get("ending", "")
    require(m in record["mentions"] and len(m["evidence"]) == 1 and ending in ("", "-ta")
            and m["search_form"] == key and m["literal"] == literal[m["evidence"][0]]
            and conservative_search_form(m["literal"]) == key + ending, "changed lexical proposal")
    ref = m["evidence"][0]
    points = ix[ref]["spans"]
    require(len(points) == 1 and points[0]["line"] in {p["line"] for p in spans}
            and "character_start" not in points[0], "changed local selection")
    # Keep the bracket in na-[ba-sa6-ta] while removing only the grammatical ending.
    word = m["literal"]
    if ending:
        stem, _, suffix = word.rpartition("-")
        require(suffix in ("ta", "ta#", "ta]"), "changed source ending")
        word = stem + ("]" if suffix == "ta]" else "")
    marks = _conditioned(word, key)
    require(marks and step["reason"].strip() and q["targets"][0] ==
            dict(record_id=k, field="/search_form"), "different marked lexical target")
    require(not q.get("reading_marks") or (record["document"]["source_id"] == "P136204"
            and q["id"] == "q16" and q["reading_marks"] == [
                dict(evidence_ref="ev95", condition="editorial_correction")]),
            "unreviewed earlier conditions")
    local, dependent = [], []
    for t in q["targets"][1:]:
        obj, field = ix[t["record_id"]], t["field"]
        if ((field == "/ref" and obj.get("ref") == k)
                or (field == "/kind" and obj is m and m["kind"] == "person")
                or (field == "/subject_id" and obj.get("subject_id") == k and obj["type"] == "title")):
            local.append(t)
        else:
            require((field == "/role" and obj.get("role") == "source" and obj["ref"] == k)
                    or (field == "/value" and obj.get("type") == "title" and obj["subject_id"] == k),
                    "unreviewed attachment")
            dependent.append(t)
    require(bool(local) == bool(step.get("local")) and bool(dependent) == bool(step.get("dependent")),
            "missing local assessment")
    for cid in (q["id"], *step.get("refs", {})):
        c = ix[cid]
        note = ix[c["reasoning_ref"]]
        ids = {cid, note["id"]}
        require(c in record["qualifications"] and c["support"] == "ambiguous"
                and not ({"alternatives", "null_reason", "branch_evidence"} & c.keys())
                and not note["premise_refs"] and not note.get("supporting_evidence_refs")
                and not any(ids.intersection(n["premise_refs"]) for n in record["reasoning"])
                and not any(a != c and (a["reasoning_ref"] == note["id"]
                            or any(t in c["targets"] for t in a["targets"]))
                            for a in record["qualifications"])
                and not any(a["target"] in c["targets"] for other in record["qualifications"]
                            for o in other.get("alternatives", {}).get("options", [])
                            for a in o["assignments"]), "changed or competing assessment")
        if c is not q:
            require(len(c["targets"]) == 1 and c["targets"][0]["field"] == "/ref"
                    and ix[c["targets"][0]["record_id"]].get("ref") == k
                    and step["refs"][cid].strip() and not c.get("reading_marks"),
                    "different local reference")
    return q, ref, marks, local, dependent


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    work = deepcopy(record)
    ix = local_index(work)
    steps = plan["readings"]
    claims = [k for step in steps for k in (step["claim"], *step.get("refs", {}))]
    require(steps and len({s["mention"] for s in steps}) == len(steps)
            and len(set(claims)) == len(claims)
            and binding(work, ix, plan) == plan["pin"], "changed spelling decision")
    words, spans = _panel(lines, plan["context"])
    checked = [_check(work, ix, step, literal, spans) for step in steps]
    peers = _peers(work, plan, words)
    editor = RecordBuilder._for_edit(work, original, namespace="parallel")
    anchor = editor.anchors(spans)
    witnesses = [editor.supporting_anchor(sid, v, panel, original=raw)
                 for sid, v, panel, raw in peers]
    edits = []
    for step, (q, ref, marks, local, dependent) in zip(steps, checked, strict=True):
        note = ix[q["reasoning_ref"]]
        refs = list(dict.fromkeys([*note["evidence_refs"], ref, anchor]))
        note.update(text=step["reason"], evidence_refs=refs, supporting_evidence_refs=list(witnesses))
        q.update(targets=q["targets"][:1], support="well_supported",
                 reading_marks=[dict(condition=c, evidence_ref=ref) for c in marks])
        if "evidence_dependence" not in q["impact"]:
            q["impact"].append("evidence_dependence")
        attachments = []
        for targets, key in ((local, "local"), (dependent, "dependent")):
            if targets:
                evidence = [e for t in targets for e in ix[t["record_id"]].get("evidence", [])]
                options = {}
                if key == "dependent":
                    fields = {t["field"] for t in targets}
                    if fields == {"/role"}:
                        require(literal[ref].endswith("-ta]") and step.get("ending") == "-ta"
                                and "ki " + step["key"] + "-ta" in plan["order"],
                                "changed source qualification")
                        mark = dict(condition="restored", evidence_ref=ref)
                    else:
                        require(fields == {"/value"} and len(evidence) == 1
                                and literal[evidence[0]] == "ug3#-IL2"
                                and ix[targets[0]["record_id"]]["value"] ==
                                dict(code="unclassified", native_term="ug3-IL2"),
                                "changed title condition")
                        require(any(name == "P340509" for name, *_ in peers),
                                "no matching title in comparison")
                        mark = dict(condition="damaged", evidence_ref=evidence[0])
                    options.update(reading_marks=[mark], supporting_evidence_refs=witnesses)
                attachments.append(editor.qualify(targets, "well_supported", list(q["impact"]), step[key],
                                                  list(dict.fromkeys(refs + evidence)), **options))
        for cid, reason in step.get("refs", {}).items():
            c = ix[cid]
            n = ix[c["reasoning_ref"]]
            c["support"] = "well_supported"
            n.update(text=reason, evidence_refs=list(dict.fromkeys([*n["evidence_refs"], ref, anchor])))
            attachments.append(cid)
        edits.append(dict(claim=q["id"], mention=step["mention"], witnesses=list(witnesses),
                          attachments=attachments))
    editor.refresh()
    record.update(work)
    return edits
