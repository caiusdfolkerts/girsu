"""Bind a written office's complement to its title, preserving entry scopes.

These are reviewed, version-pinned pairs. The shared bearer alone never
licenses a link: one person may hold several offices in the same inscription.
"""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("jurisdictions", key="affiliation")


def _held(record, spelling=None):
    held = set()
    for q in record["qualifications"]:
        if q["support"] == "well_supported" and "alternatives" not in q:
            continue
        if spelling and q.get("id") == spelling:
            # Search-key uncertainty need not dispute the inscribed office.
            target, = q["targets"]
            require(target["field"] == "/search_form"
                    and all(a["target"] == target for op in q["alternatives"]["options"]
                            for a in op["assignments"]), "not restricted to spelling")
            continue
        for target in q["targets"]:
            # An unnamed office holder can lack a name key without
            # uncertainty about the occurrence or its written office.
            if q["support"] == "unresolved" and target["field"] == "/search_form":
                continue
            held.add(target["record_id"])
        for option in q.get("alternatives", {}).get("options", []):
            held.update(a["target"]["record_id"] for a in option["assignments"])
    return held


def _check_phrase(step, office, place, lines, index):
    first, last = step["lines"]
    require(1 <= first <= last <= len(lines) and last - first <= 2,
            "invalid jurisdiction span")
    if last - first == 2:
        require(lines[first].strip().startswith(("#tr.en", ">>Q")),
                "intervening office text")
    words = line_tokens(lines[first - 1])
    if first != last:
        words += line_tokens(lines[last - 1])
    phrase = step["phrase"].split()
    start = step["start"]
    require(start >= 0 and words[start:start + len(phrase)] == phrase
            and phrase[:len(office.split())] == office.split(),
            "changed jurisdiction phrase")
    if "coordinated" in step:
        peer = index[step["coordinated"]]
        require(peer["type"] == "affiliation" and peer["object_id"] == step["place"]
                and peer["subject_id"] != step["bearer"] and phrase[len(office.split())] == "u3",
                "different coordinated office")
        written = phrase[-1]
    else:
        # Some titles include the complement in their native wording.
        start = 1 if phrase == office.split() else len(office.split())
        written = " ".join(phrase[start:])
    require(written in {place, place + "-ta", place + "-sze3", place + "-ma", place + "-ma-ke4"},
            "wrong office complement")


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    index = local_index(record)
    entries = {e["id"] for e in record["entries"]}
    edits = []
    for step in plan:
        key, title_id = step["affiliation"], step["title"]
        link, title = index[key], index[title_id]
        bearer, place = index[step["bearer"]], index[step["place"]]
        held = _held(record, step.get("spelling"))
        if "spelling" in step:
            require(index[step["spelling"]]["targets"] == [
                dict(record_id=bearer["id"], field="/search_form")], "different spelling claim")
        if "coordinated" in step:
            require(any(t["affiliation"] == step["coordinated"]
                        and step["phrase"] == step["office"] + " u3 " + t["phrase"]
                        and t["lines"] == step["lines"] for t in plan), "missing paired office")
        prior = link.get("scope_refs", [])
        require(link["type"] == "affiliation" and title["type"] == "title"
                and link["subject_id"] == title["subject_id"] == bearer["id"]
                and link["object_id"] == place["id"]
                and bearer["kind"] in {"person", "unnamed_role_holder", "collective"}
                and place["kind"] in {"place", "institution", "person", "unnamed_role_holder", "collective"}
                and title["value"]["native_term"] == step["office"]
                and title["value"]["code"] and bearer["literal"] == step["name"]
                and place["literal"] == step["complement"]
                and prior == step["scope"] and set(prior) <= entries
                and not held.intersection({key, title_id, bearer["id"], place["id"]}),
                f"{key}: changed or disputed office affiliation")
        first, last = step["lines"]
        for obj, line in ((title, first), (place, last)):
            require(any(span["line"] == line for ref in obj["evidence"]
                        for span in index[ref]["spans"]), f"{key}: unbound office phrase")
        _check_phrase(step, step["office"], place["literal"], lines, index)
        edits.append(dict(id=key, field="scope_refs", prior=prior, result=[*prior, title_id],
                          lines=step["lines"], phrase=step["phrase"]))
    for edit in edits:
        index[edit["id"]]["scope_refs"] = edit["result"]
    return edits
