"""Preserve local lexical keys while distinguishing a personnel role from a name."""
from .author import RecordBuilder
from .registry import comparison_witnesses
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("role_designations", key="mention", group="steps")


# Each decision includes its exact prior, comparison, and local wording.
_REVIEWED = {
    "P109952": "4158ddaae2217f215c64d533de5a3145c4339faf87b341c8c42bde0096f47abd",
    "P113584": "2db175576f0eee1c87e13016696579adf5c891e416e4ed639c1132c996c6931a",
    "P114776": "36050118d2eb9d9e8eb02e0ab2a59f26bca3b2e9839a4b00b55dd3b7eb588170",
    "P131517": "29ab60dfcb94a0f7b564c7625c67b80d1c724a37363ea4c42f6a3d7cafd650a6",
    "P135748": "fb42165a896687c99d1558fbaa4401a413c38bd959c87e0a24b5d4e802e51001",
    "P210018": "f382916b51339e2f5ddb71a2eb5608a9c4302148f4ce8b2393d846929429f448",
    "P315900": "dcb8c21ba36e086d85366eeded7ae6f45eb344136bd2c789a4ee11f00d620b6f",
    "P318560": "bacff9748aa79427738609d773878ea56fd8e7bed588a536d788ef731f514453",
}


def _context(record, ix, text, lines, step):
    key, n, words = step["mention"], step["line"], step["words"]
    m, rel = ix[key], ix[step["relation"]]
    ev, = m["evidence"]
    start = len(words) - 2
    end = start + 1 if key == "m11" else len(words)
    require(line_tokens(lines[n - 1]) == words and start > 0
            and words[start] in ("geme2", "geme2]") and words[-1].startswith("kar-")
            and m in record["mentions"] and m["kind"] == "person"
            and m["literal"] == text[ev] == " ".join(words[start:end])
            and m["search_form"] == conservative_search_form(m["literal"])
            and ix[ev]["spans"] == [dict(line=n, token_start=start, token_end=end)],
            "changed personnel designation")
    claims = [q for q in record["qualifications"]
              if any(t["record_id"] == key for t in q["targets"])]
    require(rel in record["relations"] and not any(
        key in (r.get("members") or []) for r in record["relations"]),
        "changed local reference")
    if step["reason"] is None:
        q = ix["q34"]
        require(words == ["<x>", "geme2", "kar-ke3{ke4}"]
                and rel["type"] == "title" and rel["subject_id"] == key
                and rel["value"] == dict(code="unclassified", native_term="geme2")
                and claims == [q] and q["support"] == "well_supported"
                and dict(record_id=key, field="/kind") in q["targets"]
                and "without adding a personal name" in ix[q["reasoning_ref"]]["text"],
                "different assessed title")
        return []
    require(words[start - 1] in ("dumu", "[dumu?") and rel["type"] == "child_of"
            and rel["object_id"] == key and ix[rel["subject_id"]] in record["mentions"]
            and claims == ([ix["q195"]] if words[start] == "geme2]" else [])
            and any(text[k] == " ".join(words) for k in rel["evidence"]),
            "changed parent or competing reading")
    if end == start + 1:
        label = ix["rel12"]
        require(label["type"] == "unclassified" and label["subject_id"] == key
                and label["native_label"] == words[-1] == "kar-ke4",
                "different companion label")
    refs = [ev, *rel["evidence"]]
    if words[-1] == "kar-ke4{ke3}" or words[start] == "geme2]":
        require(text["ev618"] == "dumu geme2 kar-{ke3}ke4", "different local parallel")
        refs.append("ev618")
    return refs


def _parallel(plan, raw):
    version = plan["version"]
    require(raw and digest(raw) == version["sha256"] and len(raw) == version["bytes"],
            "different comparison witness")
    lines = source_lines(raw)
    spans = []
    for n, words in plan["parallel"]:
        require(line_tokens(lines[n - 1]) == words, "different comparison wording")
        spans.append(dict(line=n, token_start=0, token_end=len(words)))
    return spans


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(digest(encode(plan)) == _REVIEWED.get(sid) and digest(encode(record)) == plan["prior"],
            "different source, decision or predecessor")
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    checks = [_context(record, ix, text, lines, s) for s in plan["steps"]]
    editor = RecordBuilder._for_edit(record, original, namespace="designation")
    if "peer" in plan:
        peer, version = plan["peer"], plan["version"]
        raw = comparison_witnesses().get((peer, version["sha256"]))
        anchor = editor.supporting_anchor(peer, version, _parallel(plan, raw), original=raw)
    edits = []
    for step, refs in zip(plan["steps"], checks, strict=True):
        key = step["mention"]
        q = "q34"
        if refs:
            marks = {}
            if key == "m192":
                marks["reading_marks"] = [dict(condition=c, evidence_ref="ev507")
                                          for c in ("restored", "queried")]
            q = editor.qualify([dict(record_id=key, field="/kind")], "well_supported",
                               ["meaning", "evidence_dependence", "permitted_use"],
                               step["reason"], refs, supporting_evidence_refs=[anchor], **marks)
        ix[key]["kind"] = "unnamed_role_holder"
        edits.append(dict(id=key, prior="person", result="unnamed_role_holder", assessment=q))
    return edits
