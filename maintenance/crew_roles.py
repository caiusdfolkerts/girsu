"""Index the supervisor of an already scoped, individually assessed ugula group."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("crew_roles", key="link")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    entries = {e["id"]: e for e in record["entries"]}
    blocked = {t["record_id"] for q in record["qualifications"]
               if q["support"] != "well_supported" or "alternatives" in q
               for t in q["targets"]}
    pending = []
    for step in plan:
        e, link = entries[step["entry"]], ix[step["link"]]
        m, title = ix[link["ref"]], ix[step["title"]]
        caption, q = ix[step["caption"]], ix[step["claim"]]
        n, label = step["line"], caption["native_label"]
        require(e["kind"] == "group" and e["participants"] == [link]
                and e["action"]["type"] == "reference" and link["role"] == "unclassified"
                and link["native_label"] in ("ugula", label)
                and link["evidence"] == caption["evidence"] and len(link["evidence"]) == 1
                and text[link["evidence"][0]] == label
                and m in record["mentions"] and m["kind"] == "person" and m["search_form"]
                and m["part_id"] == e["part_id"] and title in record["relations"]
                and title["type"] == "title" and title["subject_id"] == m["id"]
                and title["value"] == dict(code="overseer", native_term="ugula")
                and not blocked.intersection(z["id"] for z in (e, link, m, title, caption)),
                f"{n}: changed supervisor or contested caption")
        require(caption in record["relations"] and caption["type"] == "unclassified"
                and caption["subject_id"] == e["id"] and caption["scope_refs"]
                and all(k != e["id"] and entries[k]["part_id"] == e["part_id"]
                        for k in caption["scope_refs"])
                and q in record["qualifications"] and q["support"] == "well_supported"
                and dict(record_id=caption["id"], field="/scope_refs") in q["targets"]
                and digest(encode([link, m, title, caption, q])) == step["pin"]
                and step["text"].strip(), f"{n}: changed group scope or assessment")
        # Require the governed name in the very next token. A title alone
        # (for instance within kiszib3 or dumu) supplies no participant role.
        def span(obj):
            return [s for k in obj["evidence"] for s in ix[k]["spans"]]
        cap, = span(caption)
        marker, = span(title)
        bearer, = span(m)
        require(cap["line"] == marker["line"] == bearer["line"] == n
                and cap["token_start"] <= marker["token_start"]
                and marker["token_end"] == bearer["token_start"]
                and bearer["token_end"] <= cap["token_end"]
                and text[title["evidence"][0]] == "ugula" and text[m["evidence"][0]] == m["literal"],
                f"{n}: missing contiguous office and bearer")
        pending.append((link, step, list(dict.fromkeys(caption["evidence"] + title["evidence"] + m["evidence"]))))
    editor = RecordBuilder._for_edit(record, original, namespace="crew")
    edits = []
    for link, step, refs in pending:
        del link["native_label"]
        link["role"] = "supervisor"
        assessment = editor.qualify([dict(record_id=link["id"], field="/role")],
                                    "well_supported", ["meaning", "permitted_use"], step["text"], refs)
        edits.append(dict(id=link["id"], line=step["line"], caption=step["caption"], assessment=assessment))
    return edits
