"""Bind a written office's complement to its title, preserving entry scopes.

These are reviewed, version-pinned pairs. The shared bearer alone never
licenses a link: one person may hold several offices in the same inscription.
"""

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("jurisdictions", key="affiliation")


def _held(record):
    held = set()
    for q in record["qualifications"]:
        if q["support"] == "well_supported" and "alternatives" not in q:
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
    written = " ".join(phrase[1:])
    require(written in {place, place + "-ta", place + "-sze3", place + "-ma", place + "-ma-ke4"},
            "wrong office complement")


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    index = local_index(record)
    held = _held(record)
    entries = {e["id"] for e in record["entries"]}
    edits = []
    for step in plan:
        key, title_id = step["affiliation"], step["title"]
        link, title = index[key], index[title_id]
        bearer, place = index[step["bearer"]], index[step["place"]]
        prior = link.get("scope_refs", [])
        require(link["type"] == "affiliation" and title["type"] == "title"
                and link["subject_id"] == title["subject_id"] == bearer["id"]
                and link["object_id"] == place["id"]
                and bearer["kind"] in {"person", "unnamed_role_holder", "collective"}
                and place["kind"] in {"place", "institution"}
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
