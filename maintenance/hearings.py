"""Bind a standalone legal heading and, separately, a first hearing's closing office."""

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("hearings", key="relation")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    entries = record["entries"]
    heading = ix[plan[0]["entry"]]

    def lines(obj):
        return {s["line"] for ref in obj["evidence"] for s in ix[ref]["spans"]}

    require(record["document"]["document_type"] == "legal_record" and len(plan) in (1, 2)
            and heading in entries and not heading.get("participants")
            and all(e["part_id"] == heading["part_id"] for e in entries),
            "changed legal record or heading")
    body = [e for e in entries if e != heading]
    pending = []
    for pos, step in enumerate(plan):
        rel, entry = ix[step["relation"]], ix[step["entry"]]
        n, term = step["line"], step["term"]
        require(rel in record["relations"] and "scope_refs" not in rel
                and rel["value"]["native_term"] == term
                and lines(rel) == lines(entry) == {n}
                and term in [text[k] for k in rel["evidence"]]
                and step["text"].strip()
                and not any(t["record_id"] == rel["id"] for q in record["qualifications"]
                            if q["support"] != "well_supported" or "alternatives" in q
                            for t in q["targets"]), "changed or contested caption")
        if pos == 0:
            require(rel["type"] == "unclassified" and rel["subject_id"] == heading["id"]
                    and rel["native_label"] == term and term.translate(str.maketrans("", "", "[]#")) == "di til-la"
                    and all(min(lines(e)) > n for e in body), "changed documentary extent")
            targets = body
        else:
            require(rel["type"] == "title" and term in ("maszkim", "maszkim#")
                    and entry in body and entry["action"]["type"] == "reference"
                    and len(entry["participants"]) == 1
                    and entry["participants"][0]["ref"] == rel["subject_id"]
                    and ix[rel["subject_id"]]["kind"] == "person",
                    "changed commissioner")
            targets = body[:body.index(entry)]
            later = body[body.index(entry) + 1:]
            require(later and all(max(lines(e)) < n for e in targets)
                    and all(min(lines(e)) > n for e in later)
                    and any("maszkim" in a.get("native_label", "")
                            and a.get("subject_id") in {e["id"] for e in later}
                            and min(lines(a)) > n for a in record["relations"]),
                    "changed first hearing boundary")
        require(targets and [e["id"] for e in targets] == step["scope"], "changed legal scope")
        refs = list(dict.fromkeys(k for obj in [rel, entry, *targets] for k in obj["evidence"]))
        pending.append((rel, step, refs))
    editor = RecordBuilder._for_edit(record, original, namespace="hearing")
    edits = []
    for rel, step, refs in pending:
        rel["scope_refs"] = list(step["scope"])
        claim = editor.qualify([dict(record_id=rel["id"], field="/scope_refs")],
                               "well_supported", ["meaning", "permitted_use"], step["text"], refs)
        edits.append(dict(id=rel["id"], line=step["line"], scope=rel["scope_refs"], assessment=claim))
    return edits
