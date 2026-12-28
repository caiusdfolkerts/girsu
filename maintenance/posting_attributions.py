"""Retain the present kiszib3 party on an envelope recap or silver withdrawal."""

from . import documentary
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("posting_attributions", key="link")


def repair(record, plan, original):
    require(len(plan) == 1, "expected one attribution")
    step, = plan
    doc = record["document"]
    ix = local_index(record)
    ev, lines = _witness(doc, original)
    entry, link = ix[step["entry"]], ix[step["link"]]
    m = ix[link["ref"]]
    n = step["line"]
    name = m["literal"]

    def row(i):
        return " ".join(line_tokens(lines[i - 1]))

    require(entry in record["entries"] and link in entry["participants"]
            and m in record["mentions"] and m["kind"] == "person"
            and entry["part_id"] == m["part_id"] and name == m["search_form"]
            and link["role"] == "unclassified" and link.get("native_label") == "kiszib3"
            and row(n) == "kiszib3 " + name
            and ix[m["evidence"][0]]["spans"] == [dict(line=n, token_start=1, token_end=2)]
            and digest(encode([entry, m, record["qualifications"], record["reasoning"]])) == step["pin"],
            "changed party or assessment")
    target = dict(record_id=link["id"], field="/role")
    existing = [q for q in record["qualifications"] if target in q["targets"]]
    if name == "gu2-gu2":
        require(ix[m["part_id"]]["kind"] == "envelope" and entry["kind"] == "total"
                and doc["coverage"]["status"] == "partial" and row(n - 1) == "ki sanga {d}nin-mar{ki}-ta"
                and row(n + 1) == "iti amar-a-a-si" and existing == [ix["q4"]]
                and existing[0]["support"] == "well_supported" and "alternatives" not in existing[0]
                and "documentary kiszib3 party" in ix[existing[0]["reasoning_ref"]]["text"]
                and any(r["type"] == "seal_owner" and ix[r["subject_id"]]["literal"] == "ur-{d}lamma"
                        for r in record["relations"]), "changed envelope or distinct legend")
    else:
        require(name == "na-ni" and ix[m["part_id"]]["kind"] == "tablet" and not existing
                and [row(i) for i in range(n - 4, n + 1)] == [
                    "5(disz) gin2 ku3-babbar", "masz a-sza3-ga", "e2-kiszib3-ba-ta",
                    "zi-zi-dam", "kiszib3 na-ni"]
                and [line.strip() for line in lines[n:] if line.strip()] == ["@reverse", "$ blank"]
                and entry["action"]["state"] in {"intended", "owed"}
                and ev[entry["action"]["evidence"][0]] == "zi-zi-dam",
                "changed prospective withdrawal or caption")
    require(not any(t["record_id"] == link["id"] and t != target
                    or t == dict(record_id=entry["id"], field="/participants")
                    for q in record["qualifications"] for t in q["targets"]),
            "separate participant assessment")
    prior = link.copy()
    link.pop("native_label")
    link["role"] = "document_party"
    marker, = documentary.attribute(record, original)
    require(marker["links"] == [link["id"]] and marker["prior"] is None
            and marker["cue"] == [n, 0, "kiszib3"]
            and marker["inherited"] == [q["id"] for q in existing], "changed marker scope")
    if existing:
        claim = existing[0]["id"]
    else:
        editor = RecordBuilder._for_edit(record, original, namespace="posting_attribution")
        claim = editor.qualify([target, dict(record_id=marker["id"], field="/scope_refs")],
                               "well_supported", ["meaning", "permitted_use"],
                               "The separate kiszib3 clause names Na-ni after the prospective "
                               "withdrawal from the store. It identifies the documentary party "
                               "for this silver posting. The text establishes neither a completed "
                               "withdrawal nor a physical seal impression or receipt by Na-ni.",
                               entry["action"]["evidence"] + link["evidence"])
    return [dict(id=link["id"], prior=prior, result=link["role"], claim=claim), marker]
