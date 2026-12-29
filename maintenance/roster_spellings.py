"""Reassess only the spelling of marked names in corresponding roster sequences."""

from .author import RecordBuilder
from .key_conditions import _conditioned
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("roster_spellings", key="claim", group="readings")


def binding(record, ix, plan):
    claims = [ix[row["claim"]] for row in plan["readings"]]
    claims.extend(ix[row["relation_claim"]] for row in plan["readings"] if "relation_claim" in row)
    notes = [ix[q["reasoning_ref"]] for q in claims]
    names = {q["targets"][0]["record_id"] for q in claims}
    anchors = {a for note in notes for a in note["evidence_refs"]}
    anchors.update(a for key in names for a in ix[key]["evidence"])
    links = [p for e in record["entries"] for p in e.get("participants") or []
             if p.get("ref") in names]
    links.extend(r for r in record["relations"] if names.intersection(
        (r.get("subject_id"), r.get("object_id"))))
    return digest(encode([record["document"]["source_id"], record["document"]["source_version"],
                          [ix[k] for k in sorted(anchors | names)], claims, notes, links,
                          {k: v for k, v in plan.items() if k != "pin"}]))


def _context(lines, numbers):
    require(numbers and sorted(set(numbers)) == numbers
            and 1 <= numbers[0] <= numbers[-1] <= len(lines), "invalid roster interval")
    spans, phrases = [], []
    for n in numbers:
        words = line_tokens(lines[n - 1])
        spans.append(dict(line=n, token_start=0, token_end=len(words)))
        phrases.append(" ".join(words))
    return spans, phrases


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    sid, version = plan["source"], plan["version"]
    raw = _sources().get((sid, version["sha256"]))
    require(sid != record["document"]["source_id"] and raw and digest(raw) == version["sha256"]
            and len(raw) == version["bytes"] and version["encoding"] == "utf-8"
            and not record.get("supporting_sources") and plan["readings"]
            and binding(record, ix, plan) == plan["pin"], "changed comparison or assessment")
    other = source_lines(raw)
    seen, pending = set(), []
    for step in plan["readings"]:
        key, qid = step["mention"], step["claim"]
        q, m = ix[qid], ix[key]
        note = ix[q["reasoning_ref"]]
        slot = dict(record_id=key, field="/search_form")
        require(m in record["mentions"] and m["kind"] == "person" and len(m["evidence"]) == 1
                and q["targets"] == [slot] and key not in seen and step["text"].strip()
                and [c for c in record["qualifications"] if slot in c["targets"]
                     or c["reasoning_ref"] == note["id"]] == [q]
                and not note["premise_refs"] and not note.get("supporting_evidence_refs")
                and not any(note["id"] in n["premise_refs"] for n in record["reasoning"]),
                f"{key}: competing or dependent claim")
        seen.add(key)
        ref, = m["evidence"]
        span, = ix[ref]["spans"]
        n, pos = span["line"], span["token_start"]
        value = conservative_search_form(m["literal"])
        local, peer, matches = plan["panels"][step["panel"]]
        here, words = _context(lines, local)
        there, parallel = _context(other, peer)
        j = step["parallel_line"]
        require(n in local and j in peer and span["token_end"] == pos + 1
                and literal[ref] == m["literal"] != value
                and line_tokens(other[j - 1])[pos:pos + 1] == [value]
                and len(set(matches)) >= 2 and all(
                    term and any(f" {term} " in f" {line} " for line in words)
                    and any(f" {term} " in f" {line} " for line in parallel) for term in matches),
                f"{key}: missing exact name or roster context")
        if m["search_form"] is None:
            options = q.get("alternatives", {}).get("options", [])
            require(q["support"] in {"ambiguous", "unresolved"}
                    and q.get("null_reason") == "unresolved" and len(options) == 1
                    and q["alternatives"]["exhaustive"] is False
                    and options[0] == dict(id=options[0]["id"],
                                          assignments=[dict(target=slot, value=value)]),
                    f"{key}: different candidate")
        else:
            require(m["search_form"] == value and q["support"] == "ambiguous"
                    and "alternatives" not in q and "null_reason" not in q,
                    f"{key}: changed active reading")
        # A supplied sign may share a restoration bracket with the preceding dumu.
        if m["literal"].count("]") > m["literal"].count("["):
            marks = q.get("reading_marks", [])
            require(len(marks) == 1 and marks[0]["condition"] == "restored"
                    and "[dumu " + m["literal"] in literal[marks[0]["evidence_ref"]],
                    f"{key}: missing parent restoration")
        else:
            conditions = _conditioned(m["literal"], value)
            marks = q.get("reading_marks", [dict(condition=c, evidence_ref=ref)
                                            for c in conditions or []])
            require([mark["condition"] for mark in marks] == conditions
                    and all(m["literal"] in literal[mark["evidence_ref"]].split() for mark in marks),
                    f"{key}: changed sign conditions")
        require(marks, f"{key}: missing sign condition")
        # A local dumu explanation may refer to a spelling hold retired here.
        companion = None
        if "relation_claim" in step:
            relq = ix[step["relation_claim"]]
            target, = relq["targets"]
            rel = ix[target["record_id"]]
            companion = ix[relq["reasoning_ref"]]
            require(relq["support"] == "well_supported" and target["field"] == "/type"
                    and rel["type"] == "child_of" and rel["object_id"] == key
                    and m["search_form"] is None
                    and companion["text"].endswith("with the supplied parent name separately held."),
                    f"{key}: changed reference to held spelling")
        pending.append((m, value, q, note, marks, here, there, step, companion))

    editor = RecordBuilder._for_edit(record, original, namespace="roster")
    changes = []
    for m, value, q, note, marks, here, there, step, companion in pending:
        evidence = editor.supporting_anchor(sid, version, there, original=raw)
        changes.append(dict(id=m["id"], prior=m["search_form"], result=value,
                            claim=q["id"], comparison=evidence))
        if companion:
            companion["text"] = companion["text"].removesuffix(
                "with the supplied parent name separately held.") + "with the parent spelling assessed separately."
            changes[-1]["updated_note"] = companion["id"]
        m["search_form"] = value
        q.pop("alternatives", None)
        q.pop("null_reason", None)
        q.update(support="well_supported", reading_marks=marks)
        if "evidence_dependence" not in q["impact"]:
            q["impact"].append("evidence_dependence")
        local = [*note["evidence_refs"], *m["evidence"], editor.anchors(here)]
        note.update(text=step["text"], evidence_refs=list(dict.fromkeys(local)),
                    supporting_evidence_refs=[evidence])
    editor.refresh()
    return changes
