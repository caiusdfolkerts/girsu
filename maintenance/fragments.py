"""Preserve a lacuna's place without turning it into an administrative predicate."""

from functools import cache
from pathlib import Path
import re

from .storage import digest, require
from .validator import _witness
from .validator.common import line_tokens, local_index, resolve_target


_LOSS = re.compile(r"[ .x#?\[\]()-]+")


def _unsupported(record, original):
    entries = [(i, e) for i, e in enumerate(record["entries"])
               if e.get("action", {}).get("type") == "reference" and e["action"]["state"] == "stated"]
    if not entries:
        return
    doc = record["document"]
    _, lines = _witness(doc, original)
    locations = {a["id"]: [s["line"] for s in a["spans"]] for a in doc["evidence"]}
    for i, entry in entries:
        # Use the entire physical line. A broken name can still have a title,
        # filiation or role marker outside the exact name span.
        if all(_LOSS.fullmatch(" ".join(line_tokens(lines[n - 1])))
               for ref in entry["action"]["evidence"] for n in locations[ref]):
            yield i, entry


def errors(record, original):
    for _, entry in _unsupported(record, original):
        yield f"{entry['id']}/action: stated reference anchored only to unreadable lines"


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "fragments.tsv"
    for line in path.read_text(encoding="utf-8").splitlines():
        sid, version, count, extend = line.split("\t")
        require(sid not in pins and int(count) > 0, f"{sid}: invalid fragment inventory")
        pins[sid] = version, int(count), extend
    return pins


def _qualify(record, removed):
    """Keep local uncertainty on the fragment. Limit shared claims to surviving predicates."""
    by_action = {action["id"]: key for key, action in removed.items()}
    index = None
    for q in record["qualifications"]:
        keep = []
        for target in q["targets"]:
            key = target["record_id"]
            if key in by_action:
                key = by_action[key]
            elif key not in removed or target["field"].split("/")[1] != "action":
                keep.append(target)
                continue
            require("alternatives" not in q, f"{q['id']}: cannot remove a candidate predicate")
            if len(q["targets"]) == 1 or q["support"] != "well_supported":
                keep.append(dict(record_id=key, field="/kind"))
                if q.get("null_reason") == "unreadable":
                    marks = q.setdefault("reading_marks", [])
                    for ref in removed[key]["evidence"]:
                        mark = dict(evidence_ref=ref, condition="unreadable")
                        if mark not in marks:
                            marks.append(mark)
        if keep != q["targets"]:
            require(keep, f"{q['id']}: lost every qualification target")
            q["targets"] = keep
            if q.get("null_reason"):
                if index is None:
                    index = local_index(record)
                if all(resolve_target(index, t) is not None for t in keep):
                    del q["null_reason"]


def repair(record, raw, original):
    """Apply the inspected dispositions only to the exact input versions."""
    sid = record["document"]["source_id"]
    plan = decisions().get(sid)
    if not plan or digest(raw) != plan[0]:
        return []
    _, count, extend = plan
    matches = list(_unsupported(record, original))
    require(len(matches) == count, f"{sid}: fragment inventory mismatch")
    removed, changes = {}, []
    for i, entry in matches:
        key = entry["id"]
        action = entry["action"]
        if key == extend:
            # These entries retain independent captions on subsequent lines.
            action["evidence"] = entry["evidence"].copy()
        else:
            removed[key] = entry.pop("action")
        changes.append(dict(id=action["id"], path=f"/entries/{i}/action",
                            result=entry.get("action")))
    require(extend == "-" or len(removed) == count - 1, f"{sid}: missing surviving caption")
    _qualify(record, removed)
    return changes
