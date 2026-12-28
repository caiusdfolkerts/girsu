"""Remove a party assertion supported only by a seal owner's filiation.

Each decision concerns one written parent occurrence in a reviewed legend.
An office of the parent and a namesake addressed by the owner are separate
claims. Neither the title nor a matching name licenses a second party link.
"""

from .storage import decisions_for, encode, require
from .validator import _witness, local_index
from .validator.common import line_tokens


def decisions():
    return decisions_for("legend_parents", key=0)


def repair(record, plan, original):
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    entries = {e["id"]: e for e in record["entries"]}
    relations = {r["id"]: r for r in record["relations"]}
    mentions = {m["id"]: m for m in record["mentions"]}
    raw = encode(record)
    edits = []
    for key, host, parent, child, kin, owner, line, clause in plan:
        entry = entries[host]
        part = entry["part_id"]
        link = index[key]
        people = entry["participants"]
        require(index[part]["kind"] in {"seal", "composite_seal_legend"}
                and entry["action"]["type"] == "reference" and entry["action"]["state"] == "stated"
                and link in people and link["role"] == "document_party" and link["ref"] == parent
                and any(p["ref"] == child and p["role"] == "document_party" for p in people),
                f"{key}: changed legend parties")
        require(parent != child
                and all(mentions[k]["part_id"] == part and mentions[k]["kind"] == "person"
                        for k in (parent, child))
                and all((relations[k]["type"], relations[k]["subject_id"], relations[k]["object_id"])
                        == (predicate, child, endpoint) for k, predicate, endpoint in
                        [(kin, "child_of", parent), (owner, "seal_owner", part)]),
                f"{key}: changed owner or filiation")
        require(all(r["id"] == kin or r["type"] == "title"
                    for r in record["relations"] if parent in (r.get("subject_id"), r.get("object_id"))
                    or parent in (r.get("members") or [])),
                f"{key}: another relationship involves the parent")
        words = line_tokens(lines[line - 1])
        name = mentions[parent]
        anchor, = name["evidence"]
        require(" ".join(words) == clause and words[0] in {"dumu", "dumu#"}
                and index[anchor]["spans"] == [dict(line=line, token_start=1, token_end=2)]
                and text[anchor] == words[1] == name["literal"]
                and all(any(span["line"] == line for ref in obj["evidence"]
                            for span in index[ref]["spans"]) for obj in (link, relations[kin])),
                f"{key}: changed parent occurrence")
        require(raw.count(encode(key).rstrip()) == 1
                and not any(t["record_id"] == host and t["field"] == "/participants"
                            for q in record["qualifications"] for t in q["targets"]),
                f"{key}: dependent or qualified participant")
        people.remove(link)
        edits.append(dict(id=key, entry=host, prior=link, filiation=kin, line=line,
                          reason="The dumu phrase identifies the owner's parent. "
                                 "It gives this occurrence no independent documentary role."))
    return edits
