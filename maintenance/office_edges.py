"""Preserve the title dependency of an already adopted office affiliation."""
from . import jurisdictions
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("office_edges", key="affiliation")


def _positions(index, obj):
    return {(sp["line"], pos) for ref in obj["evidence"]
            for sp in index[ref]["spans"] if "character_start" not in sp
            for pos in range(sp["token_start"], sp["token_end"])}


def _check(record, index, lines, step):
    keys = [step[k] for k in ("affiliation", "title", "bearer", "place")]
    link, title, bearer, target = objects = [index[k] for k in keys]
    key = link["id"]
    require(digest(encode(objects)) == step["pin"]
            and bearer in record["mentions"] and target in record["mentions"]
            and bearer["part_id"] == target["part_id"]
            and [r for r in record["relations"] if r["type"] == "title"
                 and r["subject_id"] == bearer["id"]] == [title]
            and [r for r in record["relations"] if r["type"] == "affiliation"
                 and r["subject_id"] == bearer["id"] and r["object_id"] == target["id"]] == [link],
            f"{key}: changed or competing office")
    for q in record["qualifications"]:
        for option in q.get("alternatives", {}).get("options", []):
            require(all(a["value"] not in keys for a in option["assignments"]),
                    f"{key}: alternative endpoint")
    first, last = step["lines"]
    phrase = step["office"] + " " + step["complement"]
    require(step["phrase"] == phrase and 1 <= first <= last <= len(lines)
            and last - first <= 1 and step["start"] >= 0,
            f"{key}: changed phrase")
    tokens = [(n, j, word) for n in range(first, last + 1)
              for j, word in enumerate(line_tokens(lines[n - 1]))]
    start = step["start"]
    written = tokens[start:start + len(phrase.split())]
    require([word for _, _, word in written] == phrase.split(), f"{key}: detached phrase")
    split = len(step["office"].split())
    positions = [(n, j) for n, j, _ in written]
    head = set(positions[:split])
    complement = set(positions[split:])
    covered = _positions(index, link)
    require(head <= _positions(index, title) and complement == _positions(index, target)
            and complement <= covered, f"{key}: detached evidence")
    if step["family"] == "captions":
        # Separate anchors for the title and institution in a closing caption.
        require(phrase in {"gudu4-me e2 {d}nin-szubur-me", "kisal-luh iri ku3-ga-me"}
                and _positions(index, bearer) <= covered, f"{key}: changed caption")
    else:
        require(head <= covered, f"{key}: office outside affiliation evidence")


def repair(record, plan, original):
    require(plan and len({step["affiliation"] for step in plan}) == len(plan),
            "Empty or repeated office scope")
    index = local_index(record)
    _, lines = _witness(record["document"], original)
    for step in plan:
        _check(record, index, lines, step)
    # The jurisdiction replay checks the adopted office, endpoints, held
    # claims and existing entry scopes, then commits the whole set together.
    return jurisdictions.repair(record, plan, original)
