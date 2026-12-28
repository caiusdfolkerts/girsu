"""Recode reviewed naming clauses without inferring ownership or control.

The dispatcher verifies the exact predecessor. Each existing binary link
identifies both written occurrences. Keep its ID, evidence and local scope.
"""
import re
from urllib.parse import unquote

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("nominal_links", key="relation")


_HEADS = {"ma2", "e2", "i3-dub", "GAN2", "GAN2-gu4", "a-sza3", "{gesz}kiri6"}
_REVERSE = {"/subject_id": "/object_id", "/object_id": "/subject_id"}


def _spans(index, refs):
    return [span for key in refs for span in index[key]["spans"]]


def binding(record, index, step):
    keys = {step[k] for k in ("relation", "actor", "thing")}
    objects = [index[k] for k in sorted(keys)]
    anchors = [index[a] for obj in objects for a in obj.get("evidence", obj.get("designation"))]
    claims = [[q, index[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    doc = record["document"]
    return digest(encode([doc["source_id"], doc["source_version"], objects, anchors, claims,
                          {k: v for k, v in step.items() if k != "binding"}]))


def _check(record, index, lines, step):
    key, actor, thing = (step[k] for k in ("relation", "actor", "thing"))
    edge, person, obj = index[key], index[actor], index[thing]
    prior = [thing, actor] if step["reverse"] else [actor, thing]
    require(edge in record["relations"] and edge["type"] == "unclassified"
            and [edge["subject_id"], edge["object_id"]] == prior
            and edge["native_label"] == step["label"] and step["reason"].strip()
            and binding(record, index, step) == step["binding"],
            f"{key}: changed naming clause")
    require(not any(r is not edge and {r.get("subject_id"), r.get("object_id")} == {actor, thing}
                    for r in record["relations"]), f"{key}: competing relation")
    n, start, head, name = (step[k] for k in ("line", "start", "head", "name"))
    words = line_tokens(lines[n - 1])
    require(n >= 1 and 0 <= start < len(words) - 1 and words == step["text"].split()
            and head in _HEADS and words[start] == head
            and words[start + 1] in {name, name + "-ta", name + "-sze3"}
            and step["label"].split() in ([head], [head, words[start + 1]], [head, name])
            and not re.search(r"[!?#<>\[\]]|\bx\b", name)
            and name not in {"a-ab-ba", "nig2-u2-rum", "ARAD2-ta", "ARAD2-mu"},
            f"{key}: missing or equivocal name caption")
    require(any(z["line"] == n and z["token_start"] <= start
                and z["token_end"] >= start + 2 and "character_start" not in z
                for z in _spans(index, edge["evidence"])), f"{key}: detached association")
    spans = _spans(index, person["evidence"])
    require(person in record["mentions"] and person["kind"] == "person"
            and person["literal"] == name and person["search_form"]
            and len(spans) == 1 and spans[0]["line"] == n
            and spans[0]["token_start"] == start + 1 and spans[0]["token_end"] == start + 2
            and spans[0].get("character_start", 0) == 0
            and spans[0].get("character_end", len(name)) == len(name),
            f"{key}: changed person")
    if obj in record["mentions"]:
        require(obj["kind"] in {"place", "institution"}
                and obj["part_id"] == person["part_id"], f"{key}: changed facility")
        refs, text = obj["evidence"], obj["literal"]
    else:
        owners = [e for e in record["entries"] if obj in (e.get("items") or [])]
        require(len(owners) == 1 and owners[0]["part_id"] == person["part_id"],
                f"{key}: changed item")
        refs, text = obj["designation"], unquote(obj["native_term_id"].removeprefix("atf:"))
    first = _spans(index, refs)[0]
    require(text == step["designation"] and text.split()[0] == head
            and first["line"] == n and first["token_start"] == start
            and "character_start" not in first, f"{key}: detached object")
    targets = []
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in {key, actor, thing}
                        for a in option["assignments"]), f"{key}: competing reading")
        for t in q["targets"]:
            if t["record_id"] not in {key, actor, thing}:
                continue
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    f"{key}: contested attachment")
            if t["record_id"] == key:
                require(t["field"] in {*_REVERSE, "/scope_refs"}, f"{key}: contested predicate")
                if step["reverse"] and t["field"] in _REVERSE:
                    targets.append((q["id"], t))
    return edge, targets


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["relation"] for s in plan}), "empty or duplicate naming link")
    checked = [_check(record, index, lines, step) for step in plan]
    changes = []
    for step, (edge, targets) in zip(plan, checked, strict=True):
        prior = edge.copy()
        del edge["native_label"]
        edge.update(type="nominal_association", subject_id=step["actor"], object_id=step["thing"])
        moved = []
        for claim, target in targets:
            moved.append([claim, target["field"]])
            target["field"] = _REVERSE[target["field"]]
        changes.append(dict(id=edge["id"], prior=prior, result=edge.copy(),
                            retargeted=moved, line=step["line"], reason=step["reason"]))
    return changes
