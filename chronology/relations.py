"""Conditional consequences of explicit source-local links, independent of catalogues."""

from collections import defaultdict, deque
from fractions import Fraction
from itertools import combinations
from typing import NamedTuple


class Constraint(NamedTuple):
    left: str
    right: str
    relation: str
    unit: str | None
    gap: Fraction | None
    rule: str
    proof: tuple[str, ...]


def signed_offset(date):
    """Signed displacement from the stated base, if before/after is quantified."""
    offset = date.get("offset")
    if not offset or date.get("relation") not in {"before", "after"}:
        return None
    value = Fraction(offset["value"])
    if value < 0:
        raise ValueError("A relative offset must be unsigned")
    return -value if date["relation"] == "before" else value


def constraints(dates):
    """Yield directed inequalities, paths and exact differences on a common origin."""
    arcs = defaultdict(list)
    origins = defaultdict(list)
    for key, d in dates.items():
        if d.get("kind") == "interval":
            a, b = d["start_ref"], d["end_ref"]
            if a in dates and b in dates:
                arcs[a].append((b, False, key))
                yield Constraint(a, b, "<=", None, None, "interval", (key,))
        elif d.get("kind") == "relative" and d.get("relation") in {"before", "after"}:
            base = d["base_ref"]
            if base not in dates:  # Includes null and event/entry anchors.
                continue
            a, b = (base, key) if d["relation"] == "after" else (key, base)
            offset = signed_offset(d)
            if offset == 0:
                continue  # Keep a contradictory zero on the object, withhold arithmetic.
            unit = None
            if offset is not None:
                unit = d["offset"]["unit"]
                origins[base, unit].append((offset, key))
            arcs[a].append((b, True, key))
            yield Constraint(a, b, "<", unit, None if offset is None else abs(offset),
                             "relative", (key,))

    # Check sibling inequalities as well, without presenting them as extra
    # premises in the historical transitive-order comparison.
    siblings = []
    for (_, unit), group in origins.items():
        for (u, a), (v, b) in combinations(sorted(group), 2):
            siblings.append((a, b, u != v))
            yield Constraint(a, b, "=" if u == v else "<", unit, v - u,
                             "same_unit_offset_closure", (a, b))

    if siblings:
        edges = [(a, b, strict) for a, group in arcs.items() for b, strict, _ in group]
        edges += siblings + [(b, a, False) for a, b, strict in siblings if not strict]
        # Label relaxation detects a cycle containing a strict inequality.
        ranks = dict.fromkeys(dates, 0)
        for _ in dates:
            changed = False
            for a, b, strict in edges:
                if ranks[b] < ranks[a] + strict:
                    ranks[b] = ranks[a] + strict
                    changed = True
            if not changed:
                break
        else:
            raise ValueError("Offset differences contradict temporal order")

    # A path is strict if it contains a strict step. Keep a strongest witness.
    for start, direct in arcs.items():
        todo = deque((b, strict, (key,)) for b, strict, key in direct)
        best = {}
        while todo:
            b, strict, proof = todo.popleft()
            if b == start:
                if strict:
                    raise ValueError(f"Inconsistent temporal order at {start}")
                continue
            if b in best and best[b][0] >= strict:
                continue
            best[b] = strict, proof
            for c, stronger, key in arcs.get(b, ()):
                todo.append((c, strict or stronger, proof + (key,)))
        for b, (strict, proof) in best.items():
            if len(proof) > 1:
                yield Constraint(start, b, "<" if strict else "<=", None, None,
                                 "transitive_order", proof)
