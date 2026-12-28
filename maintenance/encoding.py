"""Bounded V1 encoding repairs. Each changed record needs its own revision."""

from . import designations, determinatives, documentary, fragments, populations, recaps, relationships
from .annotations import date_notes, day_evidence, expression_targets, operand_order, year_evidence
from .attachments import share
from .cattle import repair_cattle
from .context import supplement
from .storage import canonical, digest, encode, require
from .validator import _witness
from .validator.common import local_index
from .validator.labels import repair_labels
from .validator.native import restore
from .validator.search import repair_search, repair_ambiguous_search
from .validator.titles import repair_titles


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


_ROYAL_NOTE = ("The actual native royal lugal label governs this provision vector in its "
               "source-specific row. Preserve the native standard and scope without inventing "
               "a written gur or converting native units.")


def royal_notes(record, original):
    """Correct a stock explanation only where its own posting actually writes gur."""
    positions = {r["id"]: i for i, r in enumerate(record["reasoning"]) if r["text"] == _ROYAL_NOTE}
    if not positions:
        return []
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    changes = []
    for q in record["qualifications"]:
        key = q["reasoning_ref"]
        if key not in positions or q["support"] != "well_supported" or len(q["targets"]) != 1:
            continue
        target, = q["targets"]
        if target["field"] != "/adopted/native_standard":
            continue
        m = index[target["record_id"]]
        value = m["adopted"] or {}
        native = value.get("native_standard", {}).get("native_term_id")
        phrase = {"atf:lugal": "gur lugal", "atf:lugal%23": "gur# lugal#"}.get(native)
        reason = index[key]
        local = set(reason["evidence_refs"]).intersection(m["evidence"])
        if value.get("dimension") != "capacity" or not phrase or not any(
                " " + phrase + " " in " " + evidence[e] + " " for e in local):
            continue
        require(sum(t["reasoning_ref"] == key for t in record["qualifications"]) == 1,
                f"{key}: inspect shared royal standard explanation")
        reason["text"] = (f"The written {phrase} phrase supplies the royal measure on this posting. "
                          "Retain the local lugal designation with its exact evidence and preserve "
                          "the native components without conversion.")
        changes.append((f"/reasoning/{positions[key]}/text", _ROYAL_NOTE, reason["text"],
                        f"The evidence of {m['id']} explicitly includes {phrase}."))
    return changes


def successor(raw, original):
    """Derive a single change set. Return None if all encodings are already stable."""
    record = canonical(raw)
    rate_populations = populations.repair(record, raw, original)
    lost_predicates = fragments.repair(record, raw, original)
    connections = divine_connections(record, original)
    context, captions = supplement(record, original)
    captions.extend(repair_labels(record, original))
    captions.extend(restore(record, original))
    searches = repair_search(record, original)
    searches.extend(repair_ambiguous_search(record, original))
    edits = dict(connections=connections, context=context, captions=captions, searches=searches,
                 titles=repair_titles(record, original), targets=expression_targets(record),
                 operand_order=operand_order(record),
                 reasons=royal_notes(record, original) + date_notes(record, original),
                 dates=year_evidence(record, original) + day_evidence(record),
                 attachments=share(record),
                 cattle=repair_cattle(record, original),
                 relationships=relationships.repair(record, original),
                 legends=relationships.legends(record),
                 attributions=documentary.attribute(record, original))
    if edits["attributions"]:
        documentary.check_dependencies(record, digest(raw), edits["attributions"])
    summaries = recaps.repair(record, raw, original)
    if summaries:
        edits["recaps"] = summaries
    composite = documentary.composite(record, original)
    if composite:
        edits["composites"] = [composite]
    if rate_populations:
        edits["populations"] = rate_populations
    if lost_predicates:
        edits["fragments"] = lost_predicates
    searches.extend(determinatives.repair(record, raw, original))
    words = designations.repair(record, raw, original)
    if words:
        edits["designations"] = words
    if not any(edits.values()):
        return None
    d = record["document"]
    d["supersedes"] = dict(source_id=d["source_id"], revision=d["revision"],
                           bytes=len(raw), sha256=digest(raw))
    d["revision"] += 1
    return encode(record), edits
