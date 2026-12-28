"""Exact V1 year designations in paired, continued, embedded and period clauses."""
import re
from copy import deepcopy

from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, walk


def decisions():
    return decisions_for("year_extensions", key="id")


def _line(index, lines, evidence):
    span, = index[evidence]["spans"]
    n = span["line"]
    words = line_tokens(lines[n - 1])
    require(re.match(r"^\s*\d+[A-Za-z'′]*\.", lines[n - 1])
            and span == dict(line=n, token_start=0, token_end=len(words)),
            "expected one complete numbered line")
    return n, " ".join(words)


def _period(doc, index, lines, step, date, label, n):
    interval = index[step["period"]]
    require(interval in doc["dates"] and interval["kind"] == "interval"
            and date["id"] in (interval["start_ref"], interval["end_ref"])
            and step["evidence"][0] in interval["evidence"], "changed interval")
    start = index[interval["start_ref"]]
    end = index[interval["end_ref"]]
    if step["mode"] == "end":
        require(date == end and date["evidence"] == interval["evidence"][-2:]
                and start["evidence"] == interval["evidence"][:2]
                and _line(index, lines, start["evidence"][-1])[1].endswith("-ta")
                and _line(index, lines, end["evidence"][0])[0] == n - 1,
                "changed distinct endpoint")
        return
    a, b, y = interval["evidence"]
    first, left = _line(index, lines, a)
    second, right = _line(index, lines, b)
    require(start["evidence"] == [a, y] and end["evidence"] == [b, y]
            and start["year_formula"] == end["year_formula"] == label
            and first < second < n and left == "iti " + start["month_name"] + "-ta"
            and right in ("iti " + end["month_name"] + "-sze3", end["month_name"] + "-sze3")
            and all(line.lstrip().startswith("#") for k, line in enumerate(lines, 1)
                    if first < k < n and k != second), "changed month range")


def _check(record, index, lines, step):
    doc = record["document"]
    key, mode = step["id"], step["mode"]
    date = index[key]
    old = step["prior"]
    anchors = step["evidence"]
    require(date in doc["dates"] and date["kind"] == "calendar"
            and date["year_formula"] == old and "occurrence" not in date
            and anchors and len(set(anchors)) == len(anchors)
            and all(a in date["evidence"] for a in anchors), "changed calendar evidence")
    spans = [_line(index, lines, a) for a in anchors]
    require([n for n, _ in spans] == step["lines"], "changed written occurrence")
    texts = [text for _, text in spans]
    new = step["new"]
    require((re.fullmatch(r"mu [A-Za-z0-9{}-]+(?: [A-Za-z0-9{}-]+)*", new)
             or new == "mu {d}nanna kar-zi-da e2-a ba-a-kux(KWU147)")
            and not new.startswith("mu mu ") and not new.endswith(("-ta", "-sze3"))
            and not re.search(r"(?<!\w)[xn](?!\w)", new), "uncertain or inflected year")
    require(new == "mu " + old or mode == "heading", "changed year wording")
    for q in record["qualifications"]:
        if any(t["record_id"] == key for t in q["targets"]):
            require(mode in ("heading", "split", "range") and q["support"] == "well_supported"
                    and "alternatives" not in q and
                    set(anchors) <= set(index[q["reasoning_ref"]]["evidence_refs"]),
                    "qualified year")
        require(not any(a["target"]["record_id"] == key or a["value"] == key
                        for option in q.get("alternatives", {}).get("options", [])
                        for a in option["assignments"]), "alternative year")
    periods = [d["id"] for d in doc["dates"] if key in (d.get("start_ref"), d.get("end_ref"))]
    require(periods == ([step["period"]] if mode in ("range", "end") else []),
            "changed interval membership")
    if mode == "paired":
        require(texts == [new, new] and spans[0][0] < spans[1][0], "different paired years")
        for (n, _), kind in zip(spans, ("tablet", "envelope")):
            require(any(p["kind"] == kind and any(r["start"] <= n < r["end"]
                        for r in p["line_ranges"]) for p in doc["parts"]), "changed witness part")
    elif mode == "split":
        require(len(spans) in (2, 4) and step["lines"] == list(range(spans[0][0],
                    spans[0][0] + len(spans))) and " ".join(texts) == new
                and all("mu" not in text.split() for text in texts[1:]), "changed continuation")
    elif mode == "heading":
        require(texts == [old] and old in [prefix + " " + new
                for prefix in ("sze", "sze nig2-gal2-la", "nig2-ka9")],
                "changed account heading")
    elif mode == "embedded":
        require(texts in [["nig2-ka9 " + new], ["la2-ia3 " + new]], "changed embedded label")
    else:
        require(mode in ("range", "end") and texts == [new], "changed endpoint wording")
        _period(doc, index, lines, step, date, old, spans[0][0])
    return date


def _common_year(record, index, lines):
    """P207674 has one closing year for the whole month range, not a second start date."""
    a, b, y = "ev3", "ev14", "ev4"
    start, end, period = (index[k] for k in ("date1", "date2", "date3"))
    entry = index["entry1"]
    require(record["document"]["source_id"] == "P207674"
            and [_line(index, lines, ev) for ev in (a, b, y)] ==
            [(11, "iti ezem-{d}ba-ba6-ta"), (12, "diri sze-sag11-ku5-sze3"),
             (13, "mu si-ma-num2{ki} ba-hul")]
            and start["evidence"] == [a, y] and end["evidence"] == [b]
            and "year_formula" not in end and start["year_formula"] == "si-ma-num2{ki} ba-hul"
            and period == dict(id="date3", kind="interval", start_ref="date1",
                               end_ref="date2", evidence=[a, b])
            and entry["dates"] == [dict(id="link5", ref="date3", role="document_date",
                                       evidence=[a, b]),
                                   dict(id="link6", ref="date1", role="reference_date", evidence=[y])]
            and [link["id"] for e in record["entries"] for link in e.get("dates", [])
                 if link["ref"] in ("date1", "date2", "date3")] == ["link5", "link6"]
            and not any("link6" in obj.values() for _, obj in walk(record) if obj != index["link6"])
            and not {"q_common_year", "reason_common_year"} & index.keys(),
            "changed P207674 caption or attachment")
    end["year_formula"] = start["year_formula"]
    end["evidence"].append(y)
    period["evidence"].append(y)
    entry["dates"][0]["evidence"].append(y)
    entry["dates"].pop()
    record["reasoning"].append(dict(id="reason_common_year", evidence_refs=[a, b, y],
        premise_refs=[], text="The start month and intercalary end month form one range. "
        "The single year follows both on the same reverse. It belongs to that range, "
        "so only the interval link carries the closing caption. No separate start-month "
        "transaction or exact day of receipt is established."))
    record["qualifications"].append(dict(id="q_common_year", support="well_supported",
        impact=["meaning", "permitted_use"], reasoning_ref="reason_common_year",
        targets=[dict(record_id=k, field="/year_formula") for k in ("date1", "date2")]
        + [dict(record_id="link5", field="/ref")]))


def repair(record, plan, original):
    working = deepcopy(record)
    _, lines = _witness(working["document"], original)
    index = local_index(working)
    ids = {step["id"] for step in plan}
    require(plan and len(ids) == len(plan), "empty or duplicate years")
    if working["document"]["source_id"] == "P207674":
        require(ids == {"date1", "date2"}, "incomplete closing year")
        require(all(step["mode"] == "range" and step["period"] == "date3"
                    and step["evidence"] == ["ev4"] for step in plan), "changed common caption")
        end_step, = [step for step in plan if step["id"] == "date2"]
        require(end_step["prior"] is None, "previously adopted end year")
        _common_year(working, index, lines)
        index = local_index(working)
        steps = [dict(step, prior=index["date1"]["year_formula"]) if step == end_step
                 else step for step in plan]
    else:
        steps = plan
    changes = [(_check(working, index, lines, step), step) for step in steps]
    for date, step in changes:
        if step["mode"] == "range":
            period = index[step["period"]]
            require({period["start_ref"], period["end_ref"]} <= ids, "partial range")
        if step["mode"] == "embedded":
            require(all(other["id"] in ids for other in working["document"]["dates"]
                        if other.get("year_formula") == step["prior"]
                        and step["evidence"][0] in other["evidence"]), "partial shared heading")
    for date, step in changes:
        date["year_formula"] = step["new"]
    record.update(working)
    return [dict(step) for step in plan]
