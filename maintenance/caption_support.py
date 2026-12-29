"""Expose editorial dependence of retained coarse links separately from exact readings."""

from .author import RecordBuilder
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("caption_support", key="actor")


def _pin(record, ix, step):
    keys = [step["actor"], *[key for key, _ in step["postings"]], *step["context"]]
    claims = [ix[key] for key in step["claims"]]
    return digest(encode([record["document"]["source_version"], [ix[k] for k in keys],
                          claims, [ix[q["reasoning_ref"]] for q in claims],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(len(plan) == 1, "expected a single reviewed caption")
    step, = plan
    key, n, role = step["actor"], step["line"], step["role"]
    m = ix[key]
    words = line_tokens(lines[n - 1])
    require(step["pin"] == _pin(record, ix, step) and m in record["mentions"]
            and m["search_form"] is None and step["text"].strip()
            and any(s["line"] == n for k in m["evidence"] for s in ix[k]["spans"])
            and any(ix[k]["support"] != "well_supported" and
                    dict(record_id=key, field="/search_form") in ix[k]["targets"]
                    for k in step["claims"]), "different source, caption or reading status")
    pairs = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
             if p["ref"] == key]
    require(pairs and [[e["id"], p["id"]] for e, p in pairs] == step["postings"]
            and all(p["role"] == role and e["part_id"] == m["part_id"]
                    and any(s["line"] == n and s["token_start"] == 0 and s["token_end"] >= 2
                            for k in p["evidence"] for s in ix[k]["spans"]) for e, p in pairs),
            "different posting or caption scope")
    if role == "referenced_document_party":
        require(m["kind"] == "person" and words[0] == "kiszib3#?" and words[1] == m["literal"]
                and all(e["action"]["state"] == "referenced" for e, _ in pairs)
                and any(ix[k]["subject_id"] == key and ix[k]["native_label"] == "kiszib3"
                        and set(ix[k]["scope_refs"]) == {e["id"] for e, _ in pairs}
                        for k in step["context"]), "different documentary scope")
        targets = [dict(record_id=p["id"], field="/role") for _, p in pairs]
        marks = [(0, 1, "queried"), (0, 1, "damaged")]
    else:
        require(m["kind"] == "institution" and m["literal"] == " ".join(words)
                == literal[m["evidence"][0]] and words[-1].endswith("]")
                and ((role == "associated_person" and words[0] == "[e2")
                     or (role == "unclassified" and words[0] == "[i3-dub" and step["peers"]
                         and all(p["native_label"] == "i3-dub" for _, p in pairs))),
                "different institutional caption")
        targets = [dict(record_id=key, field="/kind")]
        targets.extend(dict(record_id=p["id"], field=f)
                       for _, p in pairs for f in ("/ref", "/role"))
        marks = [(0, len(words), "restored")]
    require(not any(t in targets or (t["field"] == "/participants" and
                    t["record_id"] in {e["id"] for e, _ in pairs})
                    for q in record["qualifications"] for t in q["targets"]),
            "existing assessment")
    require(any(k == n for k, _ in step["readings"])
            and all(line_tokens(lines[k - 1]) == tokens and tokens for k, tokens in step["readings"]),
            "changed context")
    peers = []
    for sid, version, readings in step["peers"]:
        raw = _sources()[sid, version["sha256"]]
        other = source_lines(raw)
        require(sid != record["document"]["source_id"] and readings
                and version == dict(sha256=digest(raw), bytes=len(raw), encoding="utf-8")
                and all(line_tokens(other[k - 1]) == words and words for k, words in readings)
                and not any(s["source_id"] == sid for s in record.get("supporting_sources", [])),
                "changed comparison source")
        peers.append((sid, version, [dict(line=k, token_start=0, token_end=len(tokens))
                                     for k, tokens in readings], raw))
    editor = RecordBuilder._for_edit(record, original, namespace="caption_support")
    refs = [editor.anchor(k, 0, len(tokens)) for k, tokens in step["readings"]]
    conditions = [dict(evidence_ref=editor.anchor(n, a, b), condition=c) for a, b, c in marks]
    refs.extend(mark["evidence_ref"] for mark in conditions)
    comparisons = [editor.supporting_anchor(sid, version, spans, original=raw)
                   for sid, version, spans, raw in peers]
    qid = editor.qualify(targets, "well_supported", ["evidence_dependence", "permitted_use"],
                         step["text"], list(dict.fromkeys(refs)), reading_marks=conditions,
                         supporting_evidence_refs=comparisons or None)
    return [dict(actor=key, assessment=qid, targets=targets, comparisons=comparisons)]
