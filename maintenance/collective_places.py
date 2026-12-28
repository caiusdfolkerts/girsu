"""Index geographic complements of the reviewed elam group captions.

This records the group's local designation. No location or movement of
goods or people follows from the affiliation. The amendment dispatcher
checks the predecessor and the witness before replay.
"""
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("collective_places", key="group")


def _covers(index, obj, line, position):
    return any(s["line"] == line and s["token_start"] <= position < s["token_end"]
               for k in obj["evidence"] for s in index[k]["spans"])


def _asserted(record, protected, edge):
    for q in record["qualifications"]:
        for opt in q.get("alternatives", {}).get("options", []):
            require(not any(a["target"]["record_id"] in protected for a in opt["assignments"]),
                    "competing place assignment")
        for t in q["targets"]:
            if t["record_id"] in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and not (t["record_id"] == edge and t["field"] == "/native_label"),
                        "held or disputed group caption")


def binding(record, index, step):
    doc = record["document"]
    keys = [step["group"], *step["links"]]
    keys.extend(step[k] for k in ("place", "edge") if step[k])
    claims = [[q, index[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    return digest(encode([doc["source_id"], doc["source_version"], [index[k] for k in keys],
                          claims, {k: v for k, v in step.items() if k != "binding"}]))


def _check(record, index, lines, step):
    gid, pid, rid = (step[k] for k in ("group", "place", "edge"))
    line, word = step["line"], step["word"]
    words = line_tokens(lines[line - 1])
    pos = len(words) - 2
    caption = "elam " + word
    require(1 <= line <= len(lines) and words == step["words"] and words[-2:] == ["elam", word]
            and words.count("elam") == 1 and words[:pos][-1:] != ["u3"]
            and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\{ki\}(?:-me)?", word)
            and not re.search(r"\bx\b", word) and step["reason"].strip()
            and binding(record, index, step) == step["binding"],
            f"{gid}: changed or marked geographic caption")
    group = index[gid]
    require(group in record["mentions"] and group["kind"] == "collective"
            and group["literal"] in {caption, "elam"} and group["search_form"]
            and len(group["evidence"]) == 1, f"{gid}: changed group")
    span, = index[group["evidence"][0]]["spans"]
    require(span == dict(line=line, token_start=pos,
                         token_end=pos + len(group["literal"].split())),
            f"{gid}: detached group")
    links = [p for entry in record["entries"] for p in entry.get("participants") or []
             if p["ref"] == gid and p["role"] in {"beneficiary", "recipient"}]
    require(links and [p["id"] for p in links] == step["links"]
            and any(_covers(index, p, line, pos) for p in links),
            f"{gid}: missing group provision")
    overlaps = [m for m in record["mentions"] if m["id"] != gid
                and _covers(index, m, line, pos + 1)]
    if pid:
        place = index[pid]
        require(overlaps == [place] and place["kind"] == "place"
                and place["part_id"] == group["part_id"] and place["literal"] == word
                and place["search_form"] and len(place["evidence"]) == 1
                and index[place["evidence"][0]]["spans"] == [
                    dict(line=line, token_start=pos + 1, token_end=pos + 2)],
                f"{gid}: changed place")
    else:
        require(not overlaps and group["literal"] == caption,
                f"{gid}: another place occurrence or incomplete designation")
    existing = [z for z in record["relations"] if
                (z.get("subject_id") == gid and z["type"] in {"affiliation", "nominal_association"})
                or (pid and {gid, pid} == {z.get("subject_id"), z.get("object_id")})]
    if rid:
        edge = index[rid]
        # A word-only anchor is sufficient here only if the group itself
        # spans the whole caption and this exact predicate was assessed.
        nested = (group["literal"] == caption and edge["evidence"] == index[pid]["evidence"]
                  and edge.get("native_label") == word
                  and any(dict(record_id=rid, field="/type") in q["targets"]
                          for q in record["qualifications"]))
        require(pid and existing == [edge] and edge["subject_id"] == gid
                and edge["object_id"] == pid and edge["type"] == "unclassified"
                and edge["native_label"] in {caption, word}
                and (nested or any(z == dict(line=line, token_start=pos, token_end=pos + 2)
                                   for ref in edge["evidence"] for z in index[ref]["spans"])),
                f"{gid}: changed geographic link")
    else:
        require(not existing, f"{gid}: existing affiliation")
    _asserted(record, {k for k in (gid, pid, rid, *step["links"]) if k}, rid)


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and all(len({s[k] for s in plan}) == len(plan) for k in ("line", "group")),
            "empty or duplicate geographic caption")
    for step in plan:
        _check(record, index, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="region")
    edits = []
    for step in plan:
        gid, pid, rid = (step[k] for k in ("group", "place", "edge"))
        line, word, reason = step["line"], step["word"], step["reason"]
        pos = len(step["words"]) - 2
        if rid:
            edge = index[rid]
            prior = edge.copy()
            del edge["native_label"]
            edge["type"] = "affiliation"
            edits.append(dict(id=rid, prior=prior, line=line, reason=reason))
            continue
        caption = editor.anchor(line, pos, pos + 2)
        targets = []
        if not pid:
            anchor = editor.anchor(line, pos + 1, pos + 2)
            pid = editor.mention("place", [anchor], index[gid]["part_id"], word.removesuffix("-me"))
            if word.endswith("-me"):
                targets.append(dict(record_id=pid, field="/search_form"))
        rid = editor.add("relations", dict(type="affiliation", subject_id=gid,
                                           object_id=pid, evidence=[caption]), "rel")
        targets.extend(dict(record_id=rid, field=f) for f in ("/type", "/subject_id", "/object_id"))
        note = editor.add("reasoning", dict(text=reason, evidence_refs=[caption], premise_refs=[]), "note")
        q = editor.add("qualifications", dict(support="well_supported", targets=targets,
                       impact=["meaning", "evidence_dependence", "permitted_use"], reasoning_ref=note), "q")
        edits.append(dict(id=rid, prior=None, mention=pid if not step["place"] else None,
                          qualification=q, note=note, line=line, reason=reason))
    return edits
