"""Reproduce the reviewed V1 direction and predicate corrections."""

from collections import defaultdict
from functools import cache
from pathlib import Path

from .storage import digest, encode, require
from .validator import _witness
from .validator.common import local_index


@cache
def decisions():
    result = defaultdict(dict)
    path = Path(__file__).with_name("evidence") / "relationships.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, key, action, pin = row.split("\t")
        require(key not in result[sid], f"{sid}/{key}: repeated relationship decision")
        require(action in {"name", "native", "roster"}, f"{sid}/{key}: unknown correction")
        result[sid][key] = action, pin
    return result


def binding(record, index, relation):
    """Include the original spans, both endpoints and dependent choices."""
    keys = {relation["id"], relation["subject_id"], relation["object_id"]}
    ends = [[key, index[key].get("kind"), index[key].get("literal"),
             index[key].get("designation")] for key in sorted(keys - {None, relation["id"]})]
    choices = [q for q in record["qualifications"]
               if any(t["record_id"] in keys and t["field"] in
                      {"/type", "/kind", "/subject_id", "/object_id"} for t in q["targets"])]
    return digest(encode([record["document"]["source_version"], relation, ends,
                          [index[k]["spans"] for k in relation["evidence"]], choices]))


def _reverse(record, relation):
    relation["subject_id"], relation["object_id"] = relation["object_id"], relation["subject_id"]
    fields = {"/subject_id": "/object_id", "/object_id": "/subject_id"}
    for q in record["qualifications"]:
        targets = list(q["targets"])
        for option in q.get("alternatives", {}).get("options", []):
            targets.extend(a["target"] for a in option["assignments"])
        for target in targets:
            if target["record_id"] == relation["id"] and target["field"] in fields:
                target["field"] = fields[target["field"]]


def repair(record, original):
    doc = record["document"]
    plan = decisions().get(doc["source_id"])
    if not plan:
        return []
    index = local_index(record)
    text, _ = _witness(doc, original)
    edits = []
    for i, rel in enumerate(record["relations"]):
        key = rel["id"]
        if key not in plan or rel["type"] not in {"affiliation", "nominal_association"}:
            continue
        action, pin = plan[key]
        if binding(record, index, rel) != pin:
            continue
        old = rel.copy()
        if action == "name":
            # The person is the subject of the nominal association, even
            # when the source writes the house or field first.
            _reverse(record, rel)
            rel["type"] = "nominal_association"
        elif action == "roster":
            rel["type"] = "affiliation"
        else:
            label = " ".join(" ".join(text[k].split()) for k in rel["evidence"])
            rel.update(type="unclassified", native_label=label)
        edits.append(dict(id=key, path=f"/relations/{i}", action=action, prior=old, result=rel.copy()))
    return edits
