"""Classify explicit geographic complements of written kingship and governor titles.

Each pair already has an office assertion and a binary person-to-place relation.
Preserve any narrower posting contexts and the original evidence on both.
"""
import re

from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("territories", key="relation")


def binding(ix, step):
    return digest(encode([ix[step[key]] for key in ("relation", "title", "bearer", "place")]))


def _check(record, ix, lines, step, entries, disputed, labels):
    key, office_id, x, y = (step[k] for k in ("relation", "title", "bearer", "place"))
    edge, title, ruler, place = ix[key], ix[office_id], ix[x], ix[y]
    require(binding(ix, step) == step["binding"] and not disputed.intersection({x, y, key, office_id})
            and key not in labels and edge in record["relations"] and title in record["relations"]
            and edge["type"] == "unclassified" and title["type"] == "title"
            and edge["subject_id"] == title["subject_id"] == x and edge["object_id"] == y
            and ruler in record["mentions"] and place in record["mentions"]
            and ruler["kind"] == "person" and place["kind"] == "place"
            and ruler["part_id"] == place["part_id"] and ruler["search_form"] and place["search_form"]
            and not any(a is not edge and a.get("subject_id") == x and a.get("object_id") == y
                        for a in record["relations"]), f"{key}: changed or disputed affiliation")
    prior = edge.get("scope_refs", [])
    require(set(prior) <= entries | {office_id}, f"{key}: competing title scope")
    start, end = step["lines"]
    phrase = step["phrase"].split()
    office, complement = phrase[0], place["literal"]
    terms = title["value"]["native_term"].splitlines()
    forms = {office, step["phrase"], office + " " + complement}
    if step["phrase"] in {"lugal uri5{ki}-ma", "lugal uri5{ki}-ma-ke4"}:
        forms.add("lugal uri5{ki}")
    require(1 <= start <= end <= len(lines) and end - start <= 2
            and (end < start + 2 or lines[start].lstrip().startswith("#tr.en"))
            and office in ("lugal", "ensi2") and title["value"]["code"] ==
            ("governor" if office == "ensi2" else "unclassified")
            and (terms == [office] or step["phrase"] in terms)
            and edge["native_label"].replace("\n", " ") in forms
            and not re.search(r"[?#<>!\[\]]|\bx\b", ruler["literal"] + " " + step["phrase"]),
            f"{key}: changed title or supplied wording")
    pair = phrase == ["lugal", "ki-en-gi", "ki-uri-ke4"]
    require((pair and complement in ("ki-en-gi", "ki-uri-ke4", "ki-en-gi ki-uri-ke4"))
            or (not pair and phrase[1:] == [complement] and ("{ki}" in complement
                or (complement == "sa-bu-um" and office == "ensi2" and office_id in prior))),
            f"{key}: unsupported geographic wording")
    seq = [(n, j, t) for n in sorted({start, end}) for j, t in enumerate(line_tokens(lines[n - 1]))]
    offset = step["start"]
    seq = seq[offset:offset + len(phrase)]
    require(offset >= 0 and [t for n, j, t in seq] == phrase and seq[0][0] == start
            and seq[-1][0] == end, f"{key}: changed territorial phrase")

    def positions(obj):
        return {(s["line"], p) for ref in obj["evidence"] for s in ix[ref]["spans"]
                if "character_start" not in s for p in range(s["token_start"], s["token_end"])}
    required = {(n, j) for n, j, word in seq[1:] if not pair or word in complement.split()}
    require(positions(place) == required and seq[0][:2] in positions(title)
            and {z[:2] for z in seq} <= positions(edge) and positions(ruler)
            and max(positions(ruler)) < seq[0][:2] and ruler["literal"] != office,
            f"{key}: detached office or geographic endpoint")
    return edge, list(dict.fromkeys([*prior, office_id]))


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    entries = {e["id"] for e in record["entries"]}
    disputed, labels = set(), set()
    for q in record["qualifications"]:
        for t in q["targets"]:
            if q["support"] != "well_supported" or "alternatives" in q:
                disputed.add(t["record_id"])
            if t["field"] == "/native_label":
                labels.add(t["record_id"])
        for opt in q.get("alternatives", {}).get("options", []):
            disputed.update(a["target"]["record_id"] for a in opt["assignments"])
    require(plan and len(plan) == len({s["relation"] for s in plan}), "duplicate or empty jurisdiction")
    edits = []
    pending = [_check(record, ix, lines, step, entries, disputed, labels) for step in plan]
    for step, (edge, scope) in zip(plan, pending, strict=True):
        prior = edge.copy()
        del edge["native_label"]
        edge.update(type="affiliation", scope_refs=scope)
        edits.append(dict(id=edge["id"], prior=prior, result=edge.copy(), lines=step["lines"],
                          phrase=step["phrase"]))
    return edits
