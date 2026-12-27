"""Distinguish source-written summaries from the details they summarize."""

from functools import cache
from pathlib import Path

from .storage import digest, require
from .validator import _witness, line_tokens, source_lines


def errors(record, original):
    """The amount immediately after an intact szunigin cannot be ordinary detail."""
    if b"szunigin" not in original:
        return
    lines = source_lines(original)
    markers = {i for i, line in enumerate(lines, 1)
               if "szunigin" in line and line_tokens(line)[:1] == ["szunigin"]}
    spans = {ev["id"]: ev["spans"] for ev in record["document"]["evidence"]}
    for entry in record["entries"]:
        if entry["kind"] != "detail":
            continue
        for measure in entry.get("measurements") or ():
            terms = (measure.get("expression") or {}).get("terms")
            if not terms or measure["function"] != "amount" or terms[0].get("deleted"):
                continue
            if any(s["line"] in markers and s["token_start"] == 1
                   for key in terms[0]["evidence"] for s in spans[key]):
                yield f"{entry['id']}/kind: detail on written szunigin amount {measure['id']}"


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "recaps.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, version, entry, line, kind, reason = row.split("\t")
        prior, edits = pins.setdefault(sid, (version, {}))
        require(version == prior and entry not in edits and reason.strip()
                and kind in {"subtotal", "total", "balance"}, f"{sid}/{entry}: invalid recap decision")
        edits[entry] = (int(line), kind, reason)
    return pins


def repair(record, raw, original):
    """Retype only individually assessed postings. Leave membership and values intact."""
    doc = record["document"]
    sid = doc["source_id"]
    plan = decisions().get(sid)
    if not plan or digest(raw) != plan[0]:
        return []
    _, lines = _witness(doc, original)
    locations = {ev["id"]: {s["line"] for s in ev["spans"]} for ev in doc["evidence"]}
    changes = []
    for i, entry in enumerate(record["entries"]):
        key = entry["id"]
        if key not in plan[1]:
            continue
        line, kind, reason = plan[1][key]
        require(entry["kind"] == "detail" and line_tokens(lines[line - 1])[:1] == ["szunigin"]
                and any(line in locations[ev] for m in entry["measurements"]
                        if m["function"] == "amount" for ev in m["evidence"]),
                f"{sid}/{key}: expected a marked summary")
        entry["kind"] = kind
        changes.append(dict(id=key, path=f"/entries/{i}/kind", line=line, prior="detail",
                            result=kind, reason=reason))
    require(len(changes) == len(plan[1]), f"{sid}: missing summary entry")
    return changes
