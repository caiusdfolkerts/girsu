"""Record when an adopted party or place role depends on a supplied case sign."""

from .author import RecordBuilder
from .registry import comparison_witnesses
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("direction_signs", key="line")


_ROLES = {"ta": {"origin", "source"}, "sze3": {"destination", "beneficiary"},
          "ra": {"recipient", "beneficiary"}}


def _context(lines, clauses):
    require(clauses and [n for n, _ in clauses] == sorted(set(n for n, _ in clauses))
            and all(0 < n <= len(lines) and words and line_tokens(lines[n - 1]) == words
                    for n, words in clauses), "changed directional context")
    return [dict(line=n, token_start=0, token_end=len(words)) for n, words in clauses]


def _check(record, x, lines, step):
    n, i, sign, role = (step[k] for k in ("line", "index", "sign", "role"))
    spans = _context(lines, step["context"])
    words = dict(step["context"]).get(n, [])
    require(step["text"].strip() and role in _ROLES.get(sign, set())
            and 0 <= i < len(words) and words[i] == step["token"], "changed direction sign")
    word = words[i]
    if word.endswith("-<" + sign + ">"):
        condition = "editorial_correction"
    else:
        prefix = " ".join(words[:i + 1])[:-len(sign) - 1]
        require(word.endswith(("-[" + sign + "]", "-" + sign + "]"))
                and prefix.count("[") == prefix.count("]") + 1, "ending outside restoration")
        condition = "restored"

    key = "places" if role in {"origin", "destination"} else "participants"
    m = x[step["mention"]]
    links = [(e, p) for e in record["entries"] for p in (e.get(key) or [])
             if p["ref"] == m["id"] and p["role"] == role]
    require(m in record["mentions"] and (key != "places" or m["kind"] == "place")
            and links and [p["id"] for e, p in links] == step["links"]
            and any(s["line"] == n for ev in m["evidence"] for s in x[ev]["spans"])
            and all(any(s["line"] == n and s["token_start"] <= i < s["token_end"]
                        and "character_end" not in s
                        for ev in p["evidence"] for s in x[ev]["spans"]) for e, p in links),
            "changed directional attachment")
    targets = [dict(record_id=p["id"], field="/role") for e, p in links]
    scopes = [*targets, *(dict(record_id=e["id"], field="/" + key) for e, p in links)]
    require(not any(t in scopes for q in record["qualifications"] for t in q["targets"]),
            "already assessed role")
    peers = []
    for sid, version, context in step["peers"]:
        raw = comparison_witnesses().get((sid, version["sha256"]))
        require(raw and sid != record["document"]["source_id"]
                and version == dict(sha256=digest(raw), bytes=len(raw), encoding="utf-8")
                and not any(s["source_id"] == sid for s in record.get("supporting_sources", [])),
                "changed comparison witness")
        peers.append((sid, version, _context(source_lines(raw), context), raw))
    return targets, condition, spans, peers


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    x = local_index(record)
    prior = digest(encode(record))
    require(plan and len(plan) == len({s["line"] for s in plan})
            and all(s["pin"] == digest(encode([prior, {k: v for k, v in s.items() if k != "pin"}]))
                    for s in plan), "changed directional review or predecessor")
    checked = [_check(record, x, lines, s) for s in plan]
    ids = [t["record_id"] for targets, *_ in checked for t in targets]
    require(len(ids) == len(set(ids)), "duplicate role target")
    editor = RecordBuilder._for_edit(record, original, namespace="direction_sign")
    events = []
    for step, (targets, condition, spans, peers) in zip(plan, checked, strict=True):
        n, i = step["line"], step["index"]
        # Restoration marks require the opening bracket. Also bind the
        # precise ending token if the bracket begins on an earlier word.
        start = i
        if condition == "restored":
            words = dict(step["context"])[n]
            start = max(j for j in range(i + 1) if "[" in words[j])
        mark = editor.anchor(n, start, i + 1)
        ending = editor.anchor(n, i, i + 1)
        refs = list(dict.fromkeys([mark, ending, *(editor.anchors([span]) for span in spans)]))
        comparisons = [editor.supporting_anchor(sid, version, selections, original=raw)
                       for sid, version, selections, raw in peers]
        q = editor.qualify(targets, "well_supported", ["evidence_dependence"], step["text"], refs,
                           reading_marks=[dict(evidence_ref=mark, condition=condition)],
                           supporting_evidence_refs=comparisons or None)
        events.append(dict(id=step["mention"], assessment=q, targets=targets,
                           mark=mark, comparisons=comparisons))
    return events
