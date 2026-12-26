"""Source-local date links and conditional consequences in native units."""
from collections import defaultdict, deque
from fractions import Fraction
from itertools import combinations


def context(record, row, source):
    version = row["version_hash"]
    return {
        "qualification_envelope": [f"{version}#/qualifications/{i}"
                                   for i in range(len(record["qualifications"]))],
        "qualification_policy": "all record qualifications; not an applicability claim",
        "status": "conditional_on_canonical_premises", "record_hash": version,
        "origin": row["origin"], "source_id": row["source_id"], "is_current": row["current"],
        "canonical_state": source["canonical_state"], "coverage_status": source["coverage_status"],
        "gp_binding": row["gp_binding"],
        "authority_policy": "inherit exact canonical record authority; no new acceptance",
    }


def order_closure(order):
    """Deduce indirect order only, retaining the ordered chain of premises."""
    adjacency = defaultdict(list)
    for left, right, premise in order:
        adjacency[left].append((right, premise))
    for start in adjacency:
        seen = {start, *(right for right, _ in adjacency[start])}
        queue = deque((right, [premise]) for right, premise in adjacency[start])
        while queue:
            middle, proof = queue.popleft()
            for end, premise in adjacency.get(middle, ()):
                if end in seen:
                    continue
                seen.add(end)
                chain = proof + [premise]
                queue.append((end, chain))
                yield {"rule": "transitive_order", "from": start, "to": end,
                       "relation": "before", "proof": chain}


def offset_closure(offsets):
    for (_, unit), values in offsets.items():
        for (start, a), (end, b) in combinations(values, 2):
            yield {"rule": "same_unit_offset_closure", "from": start, "to": end,
                   "offset": str(b - a), "unit": unit, "proof": [start, end]}


def temporal(record, row, source):
    dates = record["document"]["dates"]
    if not dates:
        return None
    prefix = row["version_hash"] + "#"
    nodes = [{"key": f"{prefix}/document/dates/{i}", "value": date}
             for i, date in enumerate(dates)]
    date_lookup = {n["value"]["id"]: n["value"] for n in nodes}
    pointers = {n["value"]["id"]: n["key"] for n in nodes}
    measurements = {}
    for i, entry in enumerate(record["entries"]):
        pointers[entry["id"]] = f"{prefix}/entries/{i}"
        for j, measurement in enumerate(entry.get("measurements") or []):
            pointers[measurement["id"]] = f"{prefix}/entries/{i}/measurements/{j}"
            measurements[measurement["id"]] = measurement
    edges, residuals, order, offsets = [], [], [], defaultdict(list)

    def edge(origin, target, relation, **extra):
        edges.append({"from": origin, "to": pointers[target], "relation": relation,
                      "premise": origin, **extra})

    def residual(pointer, reason):
        residuals.append({"pointer": pointer, "reason": reason})

    for node in nodes:
        pointer, date = node["key"], node["value"]
        kind = date["kind"]
        if kind == "calendar":
            residual(pointer, "calendar components retained; no era/calendar identity or calendar arithmetic assumed")
        elif kind == "duration":
            ref = date["measurement_ref"]
            if ref:
                edge(pointer, ref, "duration_measurement")
                amount = measurements[ref].get("adopted") or {}
                if any(Fraction(v) < 0 for v in amount.get("components", {}).values()):
                    residual(pointer, "negative duration component inconsistent with nonnegative duration interpretation")
            residual(pointer, "duration is not attached to an interval by this date object; do not infer endpoint difference")
        elif kind == "interval":
            for boundary in ("start", "end"):
                ref = date[boundary + "_ref"]
                if ref:
                    edge(pointer, ref, "interval_" + boundary)
                else:
                    residual(pointer, "unresolved interval_" + boundary)
            if date["start_ref"] and date["end_ref"]:
                order.append((pointers[date["start_ref"]], pointers[date["end_ref"]], pointer))
        elif kind == "relative":
            ref, relation = date["base_ref"], date["relation"]
            offset = date.get("offset")
            if ref:
                extra = {"offset": offset} if ref in date_lookup else {}
                edge(pointer, ref, "relative_" + relation, **extra)
            if ref not in date_lookup:
                residual(pointer, "base is absent or not a date; event time not invented")
                continue
            base = date_lookup[ref]
            if relation in {"before", "after"}:
                left, right = (pointer, pointers[ref]) if relation == "before" else (pointers[ref], pointer)
                order.append((left, right, pointer))
                if offset:
                    value = Fraction(offset["value"])
                    offsets[ref, offset["unit"]].append((pointer, value if relation == "after" else -value))
            elif relation == "during":
                if base["kind"] != "interval" or not base["start_ref"] or not base["end_ref"]:
                    residual(pointer, "during retained; base has no explicit interval boundaries")
            else:
                if offset:
                    residual(pointer, "offset with boundary relation not interpreted")
                elif base["kind"] != "interval" or not base[relation[3:] + "_ref"]:
                    residual(pointer, "boundary of base has no explicit endpoint date")
    for i, entry in enumerate(record["entries"]):
        for j, link in enumerate(entry.get("dates") or []):
            if link["ref"]:
                edge(f"{prefix}/entries/{i}/dates/{j}", link["ref"], "date_role", role=link["role"])
    deductions = list(order_closure(order)) + list(offset_closure(offsets))
    return {"context": context(record, row, source), "nodes": nodes, "edges": edges,
            "deductions": deductions, "residuals": residuals}
