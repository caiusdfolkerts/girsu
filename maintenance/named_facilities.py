"""Retain the written personal names of houses and boats without assigning offices."""
from .nominal_links import binding
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("named_facilities", key="relation")


def _span(index, obj):
    spans = [s for e in obj["evidence"] for s in index[e]["spans"]]
    require(len(spans) == 1 and "character_start" not in spans[0],
            f"{obj['id']}: expected a single whole-token span")
    s = spans[0]
    return s["line"], s["token_start"], s["token_end"]


def _check(record, index, lines, step):
    key, actor, thing = keys = [step[k] for k in ("relation", "actor", "thing")]
    link, name, obj = [index[k] for k in keys]
    before = [thing, actor] if step["reverse"] else [actor, thing]
    require(link in record["relations"] and link["type"] in {"affiliation", "unclassified"}
            and [link["subject_id"], link["object_id"]] == before
            and (not step["reverse"] or link["type"] == "unclassified")
            and name in record["mentions"] and name["kind"] == "person" and name["search_form"]
            and obj in record["mentions"] and obj["kind"] in {"institution", "place"}
            and obj["part_id"] == name["part_id"] and obj["search_form"]
            and step["reason"].strip() and binding(record, index, step) == step["binding"],
            f"{key}: changed name or relation")
    require(all(index[k] in record["entries"] for k in link.get("scope_refs", []))
            and not any(r is not link and actor in [r.get("subject_id"), r.get("object_id"),
                                                     *r.get("members", [])]
                        for r in record["relations"]), f"{key}: independent role or scope")
    for q in record["qualifications"]:
        for target in q["targets"]:
            k = target["record_id"]
            if k in keys:
                field = "/object_id" if k == key else "/search_form"
                require(target["field"] == field and q["support"] == "well_supported"
                        and "alternatives" not in q and (k != key or not step["reverse"]),
                        f"{key}: protected assessment")
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in keys and a["value"] not in keys
                        for a in option["assignments"]), f"{key}: competing reading")
    n, start = step["line"], step["start"]
    require(1 <= n <= len(lines) and start >= 0, f"{key}: invalid position")
    words = line_tokens(lines[n - 1])
    head = step["head"]
    end = start + 2
    require(head in {"e2", "e2!", "e2#", "ma2"} and words == step["text"].split()
            and words[start:end] == [head, name["literal"]]
            and name["literal"] not in {"a-ab-ba", "nig2-u2-rum", "ARAD2-ta"}
            and _span(index, name) == (n, start + 1, end),
            f"{key}: unexpected name")
    size = 1 if obj["literal"] == "ma2" else 2
    line, lo, hi = _span(index, link)
    require(obj["literal"] == " ".join(words[start:start + size])
            and _span(index, obj) == (n, start, start + size)
            and line == n and lo <= start and hi >= end, f"{key}: detached designation")
    return link


def repair(record, plan, original):
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["relation"] for s in plan}), "empty or duplicate plan")
    links = [_check(record, index, lines, step) for step in plan]
    changes = []
    for step, link in zip(plan, links, strict=True):
        prior = link.copy()
        link.pop("native_label", None)
        link.update(type="nominal_association", subject_id=step["actor"], object_id=step["thing"])
        changes.append(dict(id=link["id"], prior=prior, result=link.copy(),
                            line=step["line"], reason=step["reason"]))
    return changes
