"""Bounded V1 encoding repairs. Each changed record needs its own revision."""

from .storage import canonical, digest, encode, require
from .validator import _witness
from .validator.common import local_index
from .validator.labels import repair_labels
from .validator.search import repair_search


def invalid_affiliations(record):
    """The V1 endpoint list has no deity category. Never infer a temple."""
    deities = {m["id"] for m in record["mentions"] if m["kind"] == "deity"}
    for i, t in enumerate(record["relations"]):
        if t["type"] == "affiliation" and t["object_id"] in deities:
            yield i, t


def _evidence_phrase(relation, evidence):
    return " ".join(" ".join(evidence[key].split()) for key in relation["evidence"])


def divine_connections(record, original):
    """Keep adopted occurrences, direction, evidence and dependent options together."""
    changes = []
    matches = list(invalid_affiliations(record))
    if not matches:
        return changes
    index = local_index(record)
    evidence, _ = _witness(record["document"], original)
    assignments = {(a["target"]["record_id"], a["target"]["field"])
                   for q in record["qualifications"]
                   for option in q.get("alternatives", {}).get("options", [])
                   for a in option["assignments"]}
    for i, relation in matches:
        key = relation["id"]
        require((key, "/type") not in assignments and (key, "/object_id") not in assignments,
                f"{key}: adjudicate the branch-dependent predicate separately")
        label = _evidence_phrase(relation, evidence)
        subject = relation["subject_id"]
        obj = index[relation["object_id"]]
        literal = " ".join(obj["literal"].split())
        if label == literal:
            # Early versions sometimes anchor only the second half of a phrase.
            # Extend with the already selected same-occurrence office or house.
            titles = [t for t in record["relations"] if t["type"] == "title"
                      and t["subject_id"] == subject]
            scoped = [t for t in titles if t["id"] in relation.get("scope_refs", ())]
            candidates = scoped or titles
            parent = index.get(subject, {})
            if len(candidates) == 1:
                parent = candidates[0]
            if parent.get("type") == "title" or parent.get("kind") == "institution":
                prefix = _evidence_phrase(parent, evidence)
                label = prefix if literal in prefix else prefix + " " + literal
                relation["evidence"] = list(dict.fromkeys(parent["evidence"] + relation["evidence"]))
        require(label, f"{key}: empty native connection")
        relation.update(type="unclassified", native_label=label)
        changes.append(dict(id=key, path=f"/relations/{i}", label=label))
    return changes


def successor(raw, original):
    """Derive a single change set. Return None if all encodings are already stable."""
    record = canonical(raw)
    connections = divine_connections(record, original)
    captions = repair_labels(record, original)
    searches = repair_search(record, original)
    if not (connections or captions or searches):
        return None
    d = record["document"]
    d["supersedes"] = dict(source_id=d["source_id"], revision=d["revision"],
                           bytes=len(raw), sha256=digest(raw))
    d["revision"] += 1
    return encode(record), dict(connections=connections, captions=captions, searches=searches)
