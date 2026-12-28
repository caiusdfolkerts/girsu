"""Supply omitted person-to-object links in reviewed nominal captions.

Identify the written designation only. Entry links, participant roles and
accounting scope are independent and are left intact. The amendment
dispatcher checks the predecessor before calling this module.
"""
import re

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, native_term_id


def decisions():
    return decisions_for("named_objects", key="person")


def binding(record, index, step):
    doc = record["document"]
    keys = [step["person"], step["object"], step["anchor"], *step["links"]]
    claims = [[q, index[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    return digest(encode([doc["source_id"], doc["source_version"], [index[k] for k in keys],
                          claims, {k: v for k, v in step.items() if k != "binding"}]))


def _check(record, index, lines, literals, step):
    pid, oid, key = step["person"], step["object"], step["anchor"]
    person, obj = index[pid], index[oid]
    line, start = step["line"], step["start"]
    head, name = step["head"], step["name"]
    words = line_tokens(lines[line - 1])
    require(step["binding"] == binding(record, index, step) and step["reason"].strip()
            and line > 0 and 0 <= start < len(words) - 1 and words == step["words"]
            and head in {"ma2", "GAN2-gu4", "GAN2", "e2", "a-sza3", "{gesz}kiri6"}
            and words[start] == head and words[start + 1] in (name, name + "-ta", name + "-sze3")
            and name not in {"a-ab-ba", "nig2-u2-rum", "ARAD2"}
            and not re.search(r"[!?#<>\[\]]|\bx\b", name),
            f"{pid}: changed or equivocal name caption")
    require(person in record["mentions"] and person["kind"] == "person"
            and person["literal"] == name and person["search_form"]
            and len(person["evidence"]) == 1, f"{pid}: unsupported person")
    span, = index[person["evidence"][0]]["spans"]
    require(span["line"] == line and span["token_start"] == start + 1
            and span["token_end"] == start + 2 and span.get("character_start", 0) == 0
            and span.get("character_end", len(name)) == len(name),
            f"{pid}: changed person span")
    anchor, = index[key]["spans"]
    require(anchor["line"] == line and anchor["token_start"] == start
            and anchor["token_end"] >= start + 2 and "character_start" not in anchor
            and literals[key].split()[:2] == words[start:start + 2],
            f"{pid}: detached caption")
    if step["entry"]:
        entry = index[step["entry"]]
        links = [p for p in entry.get("participants") or [] if p["ref"] == pid]
        require(entry in record["entries"] and entry["part_id"] == person["part_id"]
                and obj in entry["items"] and head in {"ma2", "GAN2", "GAN2-gu4"}
                and words[:start] in ([], ["u3"]) and len(links) == 1
                and links[0]["role"] in {"associated_person", "unclassified"}
                and [links[0]["id"]] == step["links"]
                and not any(m.get("subject_ref") == oid for m in entry.get("measurements") or [])
                and obj["native_term_id"] == native_term_id(obj["designation"], literals)
                and obj["type_id"] == ("unclassified" if head == "ma2" else "land"),
                f"{pid}: measured object, changed role or unsupported posting")
        refs = obj["designation"]
    else:
        require(obj in record["mentions"] and obj["part_id"] == person["part_id"]
                and obj["kind"] in {"place", "institution"}
                and obj["literal"].split()[:2] == words[start:start + 2]
                and not step["links"], f"{pid}: changed facility name")
        refs = obj["evidence"]
    obj_span, = [z for ref in refs for z in index[ref]["spans"]]
    require(obj_span["line"] == line and obj_span["token_start"] == start
            and "character_start" not in obj_span, f"{pid}: changed object span")
    protected = {pid, oid, *step["links"]}
    for q in record["qualifications"]:
        if any(t["record_id"] in protected for t in q["targets"]):
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    f"{pid}: contested designation")
        for opt in q.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in protected for a in opt["assignments"]),
                    f"{pid}: competing designation")
    require("named_" + pid not in index and not any(
        {z.get("subject_id"), z.get("object_id")} == {pid, oid}
        or (pid in {z.get("subject_id"), z.get("object_id")}
            and z["type"] == "nominal_association") for z in record["relations"]),
        f"{pid}: duplicate or competing relation")


def repair(record, plan, original):
    index = local_index(record)
    literals, lines = _witness(record["document"], original)
    require(plan and all(len({s[k] for s in plan}) == len(plan) for k in ("person", "object")),
            "empty or duplicate object caption")
    for step in plan:
        _check(record, index, lines, literals, step)
    edits = []
    for step in plan:
        pid = step["person"]
        rel = dict(id="named_" + pid, type="nominal_association",
                   subject_id=pid, object_id=step["object"], evidence=[step["anchor"]])
        record["relations"].append(rel)
        edits.append(dict(id=rel["id"], result=rel.copy(), line=step["line"], reason=step["reason"]))
    return edits
