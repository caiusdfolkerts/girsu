"""Preserve reviewed barley allotment wording at its existing posting scope."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("allotment_captions", key="line")


def binding(record, step):
    return digest(encode([record, {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, step, ix, text, lines):
    require(binding(record, step) == step["pin"], "changed record or allotment decision")
    cue, n, start = step["cue"], step["line"], step["start"]
    require(1 <= n <= len(lines) and start >= 0, "missing allotment position")
    words = line_tokens(lines[n - 1])
    require(text[cue] == " ".join(words) and ix[cue]["spans"] == [
        dict(line=n, token_start=0, token_end=len(words))], "different allotment source")
    phrase = " ".join(words[start:])
    mode = step["mode"]
    require(phrase == step["phrase"] and step["reason"].strip() and mode in {
        "field", "shared", "untaken", "issued"}, "changed allotment wording")
    q = ix[step["basis"]]
    require(q in record["qualifications"] and q["support"] == "well_supported"
            and "alternatives" not in q and cue in ix[q["reasoning_ref"]]["evidence_refs"],
            "missing local assessment")
    hosts = step["entries"]
    require(len(hosts) == (6 if mode == "shared" else 1)
            and len(set(hosts)) == len(hosts), "changed allotment cohort")
    if mode == "shared":
        require(phrase == "sze szuku [...]" and hosts == [e["id"] for e in record["entries"] if e["kind"] == "detail"],
                "different closing caption or posting list")
    elif mode == "field":
        require(phrase in {"sze szuku-ra engar", "sze szuku engar", "sze szuku-ra engar#",
                           "sze szuku-ra engar]", "sze szuku-ra engar sza3 la2-ia3-ta"}
                and text.get(step["parallel"]) == "sze szuku-ra engar"
                and any(z.get("native_label") == text[step["parallel"]]
                        and z["evidence"] == [step["parallel"]] and z["type"] == "unclassified"
                        for z in record["relations"]), "missing local farmer allotment parallel")
        if phrase.endswith("]"):
            require(start and words[start - 1] == "[gur", "changed extent of restoration")
    elif mode == "untaken":
        require(phrase == "sze szuku-ra" and line_tokens(lines[n]) == ["nu", "dab-ba", "ur3-re-ba-du7"],
                "missing untaken allowance context")
    else:
        require(phrase == "sze szuku-ra ba-zi", "missing issue clause")
    for host in hosts:
        e = ix[host]
        grain = [item for item in e.get("items") or [] if item["type_id"] == "barley"]
        require(e in record["entries"] and len(grain) == 1 and grain[0]["native_term_id"] == "atf:sze"
                and "status" not in grain[0].get("attributes", {})
                and not any("szuku" in (rel.get("native_label") or "")
                            and (host == rel.get("subject_id") or host in rel.get("scope_refs", []))
                            for rel in record["relations"]), "changed or already classified posting")
        amounts = [m for m in e.get("measurements") or [] if m.get("subject_ref") == grain[0]["id"]
                   and m["function"] == "amount" and (m.get("adopted") or {}).get("dimension") == "capacity"]
        require(len(amounts) == 1 and (mode != "shared" or
                amounts[0]["adopted"]["components"] == {"gur": "3"}), "changed barley amount")
        action = e.get("action") or {}
        require((action.get("type"), action.get("state")) == {
            "field": ("assessment", "stated"), "shared": ("allocation", "stated"),
            "untaken": ("other", "stated"), "issued": ("issue", "source_asserts_completed")
        }[mode] and cue in (e["evidence"] if mode == "untaken" else action.get("evidence", []))
                and (mode != "untaken" or action.get("native_label") == "nu dab-ba"),
                "different action or allocation scope")


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["line"] for s in plan}), "duplicate allotment decision")
    for step in plan:
        _check(record, step, ix, text, lines)
    editor = RecordBuilder._for_edit(record, original, namespace="allotment")
    edits = []
    for step in plan:
        n, start, hosts = step["line"], step["start"], step["entries"]
        end = len(line_tokens(lines[n - 1]))
        phrase = step["phrase"]
        anchor = editor.anchor(n, start, end)
        key = editor.entry_attribute(hosts[0], phrase, [anchor], code="unclassified")
        fields = ["/subject_id", "/native_label", "/value"]
        if len(hosts) > 1:
            record["relations"][-1]["scope_refs"] = list(hosts)
            fields.append("/scope_refs")
        refs = [step["cue"], anchor]
        if "parallel" in step:
            refs.append(step["parallel"])
        for host in hosts:
            refs.extend(ix[host]["evidence"])
        options = {}
        if step["mode"] == "field" and phrase.endswith(("#", "]")):
            restored = phrase.endswith("]")
            mark = editor.anchor(n, start - 1 if restored else end - 1, end)
            refs.append(mark)
            options["reading_marks"] = [dict(condition="restored" if restored else "damaged",
                                              evidence_ref=mark)]
        claim = editor.qualify([dict(record_id=key, field=f) for f in fields], "well_supported",
                               ["meaning", "evidence_dependence"], step["reason"],
                               list(dict.fromkeys(refs)), premise_refs=[ix[step["basis"]]["reasoning_ref"]],
                               **options)
        edits.append(dict(id=key, assessment=claim, entries=hosts, line=n))
    return edits
