"""Retire ambiguous local keys on new revisions only. Historical references retain their version."""

import re

from girsu import resolve_pointer
from .storage import canonical, decisions_for, decode, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return {sid: (version, dict(prior=version, moves=moves))
            for sid, (version, moves) in decisions_for("occurrence_ids", key="id").items()}


# Only V1 definition and reference fields. Never search and replace in literals or prose.
_SCALAR = {"id", "ref", "record_id", "reasoning_ref", "subject_id", "object_id", "subject_ref",
           "population_ref", "base_ref", "time_basis_ref", "membership_id", "measurement_ref",
           "start_ref", "end_ref", "part_id", "parent_id", "evidence_ref",
           "target_measurement_ref", "left_item_id", "right_item_id"}
_ARRAY = {"important_uncertainty", "premise_refs", "scope_refs", "members", "group_members",
          "evidence", "unit_evidence", "designation", "evidence_refs", "supporting_evidence_refs",
          "entity_refs", "member_measurement_ids", "input_measurement_ids", "context_relation_refs"}


def rekey(record, mapping):
    """Simultaneously substitute typed slots. Only the generated uncertainty set is sorted."""
    def visit(obj, field=None):
        if isinstance(obj, dict):
            if field == "unit_evidence":
                return {k: visit(v, "evidence") for k, v in obj.items()}
            pointer = obj.get("target", {}).get("field", "")
            target = "unit_evidence" if "/unit_evidence/" in pointer else pointer.rsplit("/", 1)[-1]
            return {k: visit(v, target if k == "value" else k) for k, v in obj.items()}
        if isinstance(obj, list):
            if field in _ARRAY and all(isinstance(k, str) for k in obj):
                keys = [mapping.get(key, key) for key in obj]
                return sorted(keys) if field == "important_uncertainty" else keys
            return [visit(v) for v in obj]
        if field in _SCALAR and isinstance(obj, str):
            return mapping.get(obj, obj)
        return obj

    return visit(record)


def repair(record, plan, original):
    """Last, separate step on a pinned head. Keep an explicit old-to-new audit trail."""
    _witness(record["document"], original)
    raw = encode(record)
    require(digest(raw) == plan["prior"], "occurrence IDs need a separate pinned revision")
    current = local_index(record)
    moves = plan["moves"]
    mapping = {}
    for step in moves:
        key, fresh = step["id"], step["fresh"]
        require(key not in mapping and key in current
                and resolve_pointer(record, step["pointer"]) is current[key],
                f"{key}: wrong local occurrence")
        require(re.fullmatch(re.escape(key) + r"_r[1-9][0-9]*", fresh)
                and fresh not in current and fresh not in mapping.values(),
                f"{key}: replacement ID is not fresh")
        require(re.fullmatch(r"[a-f0-9]{64}#/[^#]+", step["ancestor"])
                and step["ancestor"].split("#")[0] != plan["prior"] and step["basis"].strip(),
                f"{key}: missing earlier occurrence or distinction")
        mapping[key] = fresh
    require(mapping, "empty local ID review")
    revised = rekey(record, mapping)
    require(set(local_index(revised)) == (current.keys() - mapping.keys()) | set(mapping.values()),
            "unexpected local identity changes")
    require(encode(rekey(revised, {v: k for k, v in mapping.items()})) == raw,
            "non-reversible identity substitution")
    record.update(revised)
    return moves


def check_history(previous, versions, moves):
    """Check all renamed occurrences on this actual predecessor path, excluding side drafts."""
    pending = {(m["id"], m["ancestor"]) for m in moves}
    fresh = {m["fresh"] for m in moves}
    sid = versions[previous]["source_id"]
    cursor = previous
    while cursor:
        require(cursor in versions, f"{sid}: missing occurrence ancestor")
        raw = versions[cursor]["record_json"].encode()
        record = canonical(raw)
        doc = record["document"]
        require(digest(raw) == cursor and doc["source_id"] == sid,
                f"{sid}: misbound occurrence ancestor")
        index = local_index(record)
        require(fresh.isdisjoint(index), f"{sid}: replacement ID was previously occupied")
        if cursor != previous:
            for key, binding in tuple(pending):
                version, pointer = binding.split("#", 1)
                if cursor == version:
                    require(key in index and resolve_pointer(record, pointer) is index[key],
                            f"{sid}/{key}: wrong historical occurrence")
                    pending.remove((key, binding))
        cursor = (doc["supersedes"] or {}).get("sha256")
    require(not pending, f"{sid}: occurrence outside the selected history")


def check_additions(old, new, archive, *, historical_returns=()):
    """Check added IDs against the available selected chain, excluding side drafts."""
    sid = old["source_id"]
    before = decode(old["record_json"].encode())
    after = decode(new["record_json"].encode())
    added = local_index(after).keys() - local_index(before).keys() - set(historical_returns)
    link = before["document"]["supersedes"]
    while added and link:
        cursor = link["sha256"]
        prior = archive.get(cursor)
        if prior is None:
            return cursor  # Some inherited paths end at an unavailable predecessor.
        raw = prior["record_json"].encode()
        record = decode(raw)
        require(digest(raw) == cursor and record["document"]["source_id"] == sid,
                f"{sid}: misbound occurrence ancestor")
        occupied = added.intersection(local_index(record))
        require(not occupied,
                f"{sid}: retired ID in {cursor}, review before reuse: {sorted(occupied)}")
        link = record["document"]["supersedes"]
    return None
