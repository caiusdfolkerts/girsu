"""Supply reviewed source spans missing from the evidence of a native caption."""

from collections import defaultdict
from functools import cache
from pathlib import Path

from .storage import digest, encode, require
from .validator import _witness
from .validator.common import extract_evidence, local_index
from .validator.labels import _objects
from .validator.native import attested


@cache
def _selections():
    result = defaultdict(dict)
    path = Path(__file__).with_name("evidence") / "captions.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, oid, pin, line, first, stop = row.split("\t")
        require(oid not in result[sid], f"{sid}/{oid}: repeated caption decision")
        result[sid][oid] = pin, dict(line=int(line), token_start=int(first), token_end=int(stop))
    return result


def supplement(record, original):
    """Add the specified context to an unchanged assertion on the same witness."""
    doc = record["document"]
    decisions = _selections().get(doc["source_id"])
    if not decisions:
        return [], []
    selected, lines = _witness(doc, original)
    index = local_index(record)
    extensions, captions = [], []
    for path, obj in _objects(record):
        key = obj["id"]
        if key not in decisions:
            continue
        pin, span = decisions[key]
        refs = obj["evidence"]
        spans = [index[k]["spans"] for k in refs]
        if pin != digest(encode([doc["source_version"], obj, spans])):
            continue
        text = extract_evidence({"spans": [span]}, lines)
        anchor = next((e for e in doc["evidence"] if e["spans"] == [span]), None)
        if not anchor:
            new_id = "context_" + key
            require(new_id not in index, f"{key}: evidence ID collision")
            anchor = dict(id=new_id, spans=[span])
            doc["evidence"].append(anchor)
            index[new_id] = anchor
            selected[new_id] = text
        require(anchor["id"] not in refs, f"{key}: repeated evidence")
        obj["evidence"] = refs + [anchor["id"]]
        extensions.append(dict(id=key, path=path, evidence=anchor))
        caption = obj["native_label"]
        if not attested(caption, [selected[k] for k in obj["evidence"]]):
            captions.append((path + "/native_label", caption, text,
                             "Use the supplied wording of the scoped caption."))
            obj["native_label"] = text
    return extensions, captions
