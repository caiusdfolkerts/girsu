"""Join supporting evidence only by exact witness binding and ordered spans."""
from .connected import citation, parse


def documentary(rows):
    by_source = {row["source_id"]: row for row in rows}
    citations, bridges, unresolved = [], [], []
    for row in rows:
        record = parse(row)
        version = row["version_hash"]
        for i, support in enumerate(record.get("supporting_sources", [])):
            pointer = f"/supporting_sources/{i}"
            target = by_source.get(support["source_id"])
            witness = support["source_version"]
            destination = None
            if target is None:
                resolution = "no_selected_canonical_record"
            elif witness != parse(target)["document"]["source_version"]:
                resolution = "canonical_head_version_mismatch"
            else:
                resolution = "exact_original_version"
                destination = target["version_hash"]
            citations.append({"from": [version, pointer], "to_record_version": destination,
                              "citation": citation(pointer, support), "resolution": resolution,
                              "relationship": "documentary_support_not_identity"})
            if destination is None:
                reason = "source_version_not_identical" if target else resolution
                unresolved.append({"record_version": version, "pointer": pointer, "reason": reason})
                continue
            anchors = parse(target)["document"]["evidence"]
            for j, evidence in enumerate(support["evidence"]):
                for k, anchor in enumerate(anchors):
                    if evidence["spans"] == anchor["spans"]:
                        bridges.append({
                            "from": {"version_hash": version, "json_pointer": f"{pointer}/evidence/{j}"},
                            "to": {"version_hash": destination, "json_pointer": f"/document/evidence/{k}"},
                            "kind": "same_documentary_anchor",
                            "rule": "exact_source_version_and_ordered_span_equality",
                            "premise_pointer": pointer + "/source_version",
                            "source_version": witness, "identity_or_event_equivalence": False,
                        })
    order = {row["version_hash"]: row["source_id"] for row in rows}
    citations.sort(key=lambda c: order[c["from"][0]])
    return {"cross_record_citations": citations, "documentary_bridges": bridges,
            "unresolved_documentary_citations": unresolved}
