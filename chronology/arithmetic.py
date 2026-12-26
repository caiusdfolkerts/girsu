"""Differences of stated coordinates. Nothing here converts calendar units."""

from fractions import Fraction


def compare(left, right):
    """Compare two complete query objects at common resolution, or return None.

    Only unqualified single readings can establish order. Zero means equal
    coordinates at the same precision, never identity of events.
    """
    if len(left["readings"]) != 1 or len(right["readings"]) != 1:
        return None
    a, b = left["readings"][0], right["readings"][0]
    if any(r.get("match_certainty", r["certainty"]) != "definite" for r in (a, b)):
        return None
    if not a["position"] or not b["position"]:
        return None
    if a["position"] != b["position"]:
        return -1 if a["position"] < b["position"] else 1
    if a["precision"] == b["precision"] == "year":
        return 0
    if not a["calendar"] or a["calendar"] != b["calendar"]:
        return None
    if any(d["month"] is None or d["intercalary"] is None for d in (a, b)):
        return None
    x, y = (a["month"], a["intercalary"]), (b["month"], b["intercalary"])
    if x != y:
        return -1 if x < y else 1
    if a["precision"] != b["precision"]:
        return None
    if left["day"] == right["day"]:
        return 0
    return -1 if left["day"] < right["day"] else 1


def endpoint_gap(start, end, facts):
    """Prefer a stated common scale to a difference of calendar labels."""
    if not start or not end:
        return None
    if any("coordinate_conflict" in d["issues"] for d in (start, end)):
        return None
    left, right = start["date_id"], end["date_id"]
    for fact in facts:
        if fact["gap"] is None or {left, right} != {fact["earlier"], fact["later"]}:
            continue
        value = Fraction(fact["gap"])
        if left != fact["earlier"]:
            value = -value
        return dict(unit=fact["unit"], value=str(value), basis=fact["rule"],
                    qualified=bool(fact["qualified"]))
    if any(d["kind"] != "calendar" for d in (start, end)):
        return None
    a, b = start["raw"], end["raw"]
    qualified = any(r["certainty"] != "definite" for d in (start, end) for r in d["readings"])
    # Omission supplies no conflicting context. A written, unresolved or
    # different year cannot silently share the other endpoint's scale.
    def compatible(field):
        return (field not in a and field not in b) or (a.get(field) is not None and a[field] == b.get(field))

    same_year = compatible("year_formula") and compatible("year_number")
    if same_year and compatible("month_number") and a.get("day") and b.get("day"):
        # Require the same adopted month with shared evidence (sometimes
        # the endpoints are together in a single phrase).
        if (a.get("month_name") and a["month_name"] == b.get("month_name")
                and set(a["evidence"]) & set(b["evidence"])
                and 1 <= a["day"] <= b["day"] <= 30):
            return dict(unit="day", value=str(b["day"] - a["day"]),
                        basis="shared_month_ordinals", qualified=qualified)
    if (same_year and a.get("month_number") and b.get("month_number")
            and a["month_number"] <= b["month_number"]):
        return dict(unit="month", value=str(b["month_number"] - a["month_number"]),
                    basis="written_month_ordinals", qualified=qualified)
    if all(len(d["readings"]) == 1 for d in (start, end)):
        x, y = start["readings"][0], end["readings"][0]
        if x["position"] and y["position"] and x["position"] < y["position"]:
            return dict(unit="year", value=str(y["position"] - x["position"]),
                        basis="regnal_positions",
                        qualified=any(r["certainty"] != "definite" for r in (x, y)))
    return None
