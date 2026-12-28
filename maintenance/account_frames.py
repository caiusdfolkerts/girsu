"""Preserve accepted partitive panels and written closing balances."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("account_frames", key="base")


def _prepare(record, original, step):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(digest(encode(record)) == step["prior"] and
            digest(encode({k: v for k, v in step.items() if k != "pin"})) == step["pin"],
            "changed predecessor or account decision")
    entries = {e["id"]: e for e in record["entries"]}
    base, close = (entries[k] for k in (step["base"], step["close"]))
    cue, ending = step["cue"], step["issue"]
    require(text[cue] == "sza3-bi-ta" and text[ending] == "zi-ga", "changed panel cues")
    def position(key):
        span, = ix[key]["spans"]
        n = span["line"]
        require(line_tokens(lines[n - 1]) == [text[key]], "changed caption line")
        return n
    start, stop = position(cue), position(ending)
    require(base["kind"] == "total" and start < stop and
            base["part_id"] == close["part_id"], "changed account frame")
    grounds = [ix[k] for k in step["grounds"]]
    require(all(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q for q in grounds), "changed review")
    notes = [ix[q["reasoning_ref"]] for q in grounds]
    refs = list(dict.fromkeys([*base["evidence"], cue, *close["evidence"], ending]))
    require(any(cue in note["evidence_refs"] for note in notes) or
            any(z["type"] == "unclassified" and z.get("subject_id") == base["id"] and
                z.get("native_label") == text[cue] and cue in z["evidence"] and
                close["id"] in z.get("scope_refs", []) for z in record["relations"]),
            "unassessed transition")
    if "balance" not in step:
        members = close["membership"]
        require(close["kind"] == "total" and members["state"] == "complete"
                and members["member_measurement_ids"] and any(
                    dict(record_id=members["id"], field="/member_measurement_ids") in q["targets"]
                    for q in grounds), "changed outflow membership")
        by_measure = {m["id"]: e for e in entries.values() for m in e.get("measurements", [])}
        panel = [by_measure[k] for k in members["member_measurement_ids"]]
        scope = [base["id"], *(e["id"] for e in panel), close["id"]]
        require(scope == step["scope"] and len(set(scope)) == len(scope)
                and all(e["part_id"] == base["part_id"] for e in panel)
                and not any(cue in rel["evidence"] and rel["type"] == "unclassified"
                            for rel in record["relations"]),
                "changed panel or existing relationship")
        for e in panel:
            local = [k for k in e["evidence"] if any(start < p["line"] < stop
                                                      for p in ix[k]["spans"])]
            require(local, "posting outside accepted panel")
            refs.extend(local)
        return refs, notes

    balance = entries[step["balance"]]
    native = ix[step["native"]]
    require(balance["kind"] == "total" and balance["part_id"] == base["part_id"]
            and "membership" not in balance and "group_members" not in balance
            and native in record["relations"] and native["subject_id"] == balance["id"]
            and not any(z["type"] == "balance_of" and z["subject_id"] == balance["id"]
                        for z in record["relations"])
            and not any(t["record_id"] == balance["id"] and t["field"] == "/kind"
                        for q in record["qualifications"] for t in q["targets"]),
            "changed or competing balance")
    rows = [base, close, balance]
    amounts = [e["measurements"][0] for e in rows]
    require(all(len(e["measurements"]) == 1 for e in rows)
            and all(m["adopted"] and m.get("expression") and "derivation" not in m for m in amounts)
            and len({m["adopted"]["dimension"] for m in amounts}) == 1
            and len({ix[m["subject_ref"]]["type_id"] for m in amounts}) == 1
            and any(dict(record_id=amounts[-1]["id"], field="/adopted") in q["targets"]
                    for q in grounds), "different subject, value or review")
    key, = native["evidence"]
    n = ix[key]["spans"][0]["line"]
    words = line_tokens(lines[n - 1])
    require(n == stop + 1 and any(p["line"] == n for k in balance["evidence"]
                                  for p in ix[k]["spans"]), "different closing caption")
    if "restored" in step:
        require(words == ["[la2-i3", "1(u)", "4(asz)]", "3(barig)", "gur"]
                and native["native_label"] == text[key] == " ".join(words)
                and base["action"]["type"] == "receipt" and close["action"]["type"] == "issue"
                and base["membership"]["state"] == "unresolved"
                and step["restored"] == n, "different restored beer account")
        refs.extend(base["action"]["evidence"])
    else:
        require(words[0] == text[key] == native["native_label"] == "la2-ia3"
                and native["scope_refs"] == [base["id"], close["id"]]
                and close["action"]["type"] == "issue" and base["action"]["type"] == "assessment"
                and all(m["function"] == "relative_work" for m in amounts)
                and any(dict(record_id=native["id"], field="/value") in q["targets"]
                        for q in grounds), "different labor account")
    refs.extend([*balance["evidence"], key])
    return refs, notes


def repair(record, plan, original):
    step, = plan
    refs, notes = _prepare(record, original, step)
    editor = RecordBuilder._for_edit(record, original, namespace="frame")
    base, cue = step["base"], step["cue"]
    impact = ["meaning", "permitted_use"]
    extra = {}
    if "balance" in step:
        key = step["balance"]
        local_index(record)[key]["kind"] = "balance"
        rid = editor.add("relations", dict(type="balance_of", subject_id=key, object_id=base,
                                          evidence=list(dict.fromkeys(refs))), "rel")
        targets = [dict(record_id=key, field="/kind"),
                   dict(record_id=rid, field="/subject_id"), dict(record_id=rid, field="/object_id")]
        if "restored" in step:
            mark = editor.anchor(step["restored"], 0, 3)
            refs.append(mark)
            extra["reading_marks"] = [dict(condition="restored", evidence_ref=mark)]
            impact.append("evidence_dependence")
            targets.append(dict(record_id=local_index(record)[key]["measurements"][0]["id"],
                                field="/adopted"))
    else:
        label = "sza3-bi-ta"
        rid = editor.add("relations", dict(type="unclassified", subject_id=base, native_label=label,
                                          value=dict(code="unclassified", native_term=label),
                                          scope_refs=step["scope"], evidence=[cue]), "rel")
        targets = [dict(record_id=rid, field="/scope_refs")]
    qid = editor.qualify(targets, "well_supported", impact, step["text"], list(dict.fromkeys(refs)),
                         [n["id"] for n in notes], **extra)
    return [dict(id=rid, assessment=qid, balance=step.get("balance"))]
