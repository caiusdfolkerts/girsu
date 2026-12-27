"""Replay assessed item readings without changing their quantities or types."""

from functools import cache
from pathlib import Path

from .storage import canonical, digest, require
from .validator import _witness, extract_evidence, local_index, native_term_id


@cache
def decisions(filename="designations.jsonl"):
    pins = {}
    path = Path(__file__).with_name("evidence") / filename
    with path.open("rb") as stream:
        for raw in stream:
            row = canonical(raw)
            sid = row["source_id"]
            items = {d["id"]: d for d in row["items"]}
            require(sid not in pins and items and len(items) == len(row["items"]),
                    f"{sid}: missing or duplicate designation decision")
            pins[sid] = row["version_hash"], items
    return pins


def _select(decision, anchors, literals, lines, index):
    spans = decision["spans"]
    if not spans:
        require(decision["literal"] is None, "implicit item has a lexical reading")
        return None, None
    text = extract_evidence(decision, lines)
    require(text == decision["literal"], f"{decision['id']}: different source wording")
    key = next((e["id"] for e in anchors if e["spans"] == spans), None)
    if key is None:
        key = "word_" + decision["id"]
        require(key not in index, f"{key}: evidence ID collision")
        anchors.append(dict(id=key, spans=spans))
        literals[key] = text
    return [key], native_term_id([key], literals)


def repair(record, raw, original):
    plan = decisions().get(record["document"]["source_id"])
    if not plan or digest(raw) != plan[0]:
        return []
    return apply(record, plan[1], original, prior=local_index(canonical(raw)))


def apply(record, items, original, *, prior=None):
    """Apply one selection per item on an already authenticated precursor."""
    doc = record["document"]
    sid = doc["source_id"]
    literals, lines = _witness(doc, original)
    index = local_index(record)
    if prior is None:
        prior = index
    changes = []
    for i, entry in enumerate(record["entries"]):
        for j, item in enumerate(entry.get("items") or []):
            key = item["id"]
            d = items.get(key)
            if not d:
                continue
            old = item["designation"]
            require(item == prior.get(key) and old and d["reason"].strip()
                    and item["native_term_id"] == native_term_id(old, literals),
                    f"{sid}/{key}: changed or missing item reading")
            selected, native = _select(d, doc["evidence"], literals, lines, index)
            require(old != selected, f"{sid}/{key}: unchanged designation")
            item.update(designation=selected, native_term_id=native)
            if "reason_id" in d:
                note = d["reason_id"]
                claims = [q["targets"] for q in record["qualifications"] if q["reasoning_ref"] == note]
                require(index[note] == prior[note] and d["text"].strip()
                        and claims == [[dict(record_id=key, field="/type_id")]],
                        f"{sid}/{key}: expected one dedicated classification note")
                index[note]["text"] = d["text"]
            changes.append(dict(id=key, path=f"/entries/{i}/items/{j}", prior=old, result=selected,
                                reason=d["reason"], reason_id=d.get("reason_id")))
    require(len(changes) == len(items), f"{sid}: missing item decision")
    return changes
