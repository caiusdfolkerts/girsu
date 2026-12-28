"""Distinguish source-written summaries from the details they summarize."""

from functools import cache
from pathlib import Path

from .accounts import _axis
from .author import RecordBuilder
from .storage import digest, require
from .validator import _witness, line_tokens, local_index, source_lines


_MARKERS = {"szunigin", "szunigin2", "szu-nigin", "szu-nigin2"}


def _row_order(record, measurements, members):
    """Return the physical order only for disjoint, single-line member anchors."""
    anchors = {a["id"]: a["spans"] for a in record["document"]["evidence"]}
    rows = []
    for key in members:
        m = measurements[key]
        if m.get("derivation") or not m["evidence"]:
            return None
        spans = [s for a in m["evidence"] for s in anchors[a]]
        lines = {s["line"] for s in spans}
        if len(lines) != 1:
            return None
        line, = lines
        left = min(s["token_start"] for s in spans)
        right = max(s["token_end"] for s in spans)
        if m["expression"]:
            first = anchors[m["expression"]["terms"][0]["evidence"][0]][0]
            if first["line"] != line or not left <= first["token_start"] < right:
                return None
        rows.append((line, left, right, key))
    rows.sort()
    if any((line, end) > (next_line, start)
           for (line, _, end, _), (next_line, start, _, _) in zip(rows, rows[1:])):
        return None
    return [key for _, _, _, key in rows]


def _unwritten_positions(record):
    """Check mixed lists for which term positions alone leave gaps."""
    measures = None
    for entry in record["entries"]:
        group = entry.get("membership")
        if not group or not (members := group["member_measurement_ids"]):
            continue
        if measures is None:
            measures = {m["id"]: m for e in record["entries"] for m in e.get("measurements") or ()}
        if all(measures[k]["expression"] for k in members):
            continue
        ordered = _row_order(record, measures, members)
        if ordered is not None and ordered != members:
            yield f"member_order {group['id']}"


def _partial_operands(entries):
    """A known part of an amount cannot be a rate without its multiplier."""
    measures = None
    for entry in entries:
        group = entry.get("membership")
        if not group or group["state"] != "partial":
            continue
        if measures is None:
            measures = {m["id"]: m for e in entries for m in e.get("measurements") or []}
        if measures[group["target_measurement_ref"]]["function"] == "amount":
            for key in group["member_measurement_ids"]:
                if measures[key]["function"] == "rate":
                    yield f"{group['id']}: rate {key} cannot be a partial amount operand"


def errors(record, original):
    """Check selected operands and distinguish written summaries from details."""
    yield from _unwritten_positions(record)
    yield from _partial_operands(record["entries"])
    if b"nigin" not in original:
        return
    lines = source_lines(original)
    markers = {i for i, line in enumerate(lines, 1)
               if "nigin" in line and (tokens := line_tokens(line)) and tokens[0] in _MARKERS}
    spans = {ev["id"]: ev["spans"] for ev in record["document"]["evidence"]}
    for entry in record["entries"]:
        if entry["kind"] != "detail":
            continue
        for measure in entry.get("measurements") or ():
            terms = (measure.get("expression") or {}).get("terms")
            if not terms or measure["function"] not in {"amount", "relative_work"} or terms[0].get("deleted"):
                continue
            if any(s["line"] in markers and s["token_start"] == 1
                   for key in terms[0]["evidence"] for s in spans[key]):
                yield f"{entry['id']}/kind: detail on written szunigin amount {measure['id']}"


@cache
def decisions():
    pins = {}
    path = Path(__file__).with_name("evidence") / "recaps.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, version, entry, line, kind, reason = row.split("\t")
        prior, edits = pins.setdefault(sid, (version, {}))
        require(version == prior and entry not in edits and reason.strip()
                and kind in {"subtotal", "total", "balance"}, f"{sid}/{entry}: invalid recap decision")
        edits[entry] = (int(line), kind, reason)
    return pins


def repair(record, raw, original):
    """Retype only individually assessed postings. Leave membership and values intact."""
    doc = record["document"]
    sid = doc["source_id"]
    plan = decisions().get(sid)
    if not plan or digest(raw) != plan[0]:
        return []
    _, lines = _witness(doc, original)
    locations = {ev["id"]: {s["line"] for s in ev["spans"]} for ev in doc["evidence"]}
    changes = []
    for i, entry in enumerate(record["entries"]):
        key = entry["id"]
        if key not in plan[1]:
            continue
        line, kind, reason = plan[1][key]
        require(entry["kind"] == "detail" and line_tokens(lines[line - 1])[:1] == ["szunigin"]
                and any(line in locations[ev] for m in entry["measurements"]
                        if m["function"] == "amount" for ev in m["evidence"]),
                f"{sid}/{key}: expected a marked summary")
        entry["kind"] = kind
        changes.append(dict(id=key, path=f"/entries/{i}/kind", line=line, prior="detail",
                            result=kind, reason=reason))
    require(len(changes) == len(plan[1]), f"{sid}: missing summary entry")
    return changes


def reclassify(record, plan, original):
    """Use a reviewed spelling and location, including worker-day recaps."""
    _, lines = _witness(record["document"], original)
    entries = {entry["id"]: entry for entry in record["entries"]}
    spans = {ev["id"]: ev["spans"] for ev in record["document"]["evidence"]}
    edits = []
    for key, line, marker, mid, kind, reason in plan:
        entry = entries[key]
        require(entry["kind"] == "detail" and kind in {"subtotal", "total"} and reason.strip()
                and marker in {"szunigin", "szu-nigin2", "szunigin2", "[szunigin]", "szunigin#"}
                and 1 <= line <= len(lines) and line_tokens(lines[line - 1])[:1] == [marker],
                f"{key}: changed recap reading")
        measure = next((m for m in entry.get("measurements") or () if m["id"] == mid), None)
        require(measure and measure["adopted"] and measure["function"] in {"amount", "relative_work"}
                and any(s["line"] == line for ref in measure["evidence"] for s in spans[ref]),
                f"{key}: expected a quantified summary")
        entry["kind"] = kind
        edits.append(dict(id=key, line=line, marker=marker, measurement=mid,
                          prior="detail", result=kind, reason=reason))
    return edits


def _survey(lines, order, measures, step):
    """Match the assessed field heading through the last parcel and grain caption."""
    start = step["line"]
    members = [point[0] for point in order[:-1]]
    last = members[-1]
    require(start == order[-1][0] and start < members[0]
            and all(m["adopted"]["dimension"] == "area" for m in measures)
            and step["kind"] in {"total", "subtotal"}, "expected an area heading")
    def rows():
        for i in range(start, len(lines) + 1):
            line = lines[i - 1]
            if not line.startswith(("@column ", "@reverse", "@obverse")):
                yield i, line_tokens(line)
    physical = rows()
    _, heading = next(physical)
    require(heading and heading[0] in {"a-sza3", "a#-sza3"}, "missing field heading")
    for line in members:
        i, tokens = next(physical, (None, []))
        require(i == line and tokens and (tokens[-1] in {"su3", "su3#"}) == (i == last),
                "missing or extra parcel in survey")
    _, grain = next(physical, (None, []))
    require(grain and grain[0] in {"sze-bi", "sze#-bi#", "sze#-bi"}, "missing grain caption")


def surveys(record, plan, original):
    return bind_members(record, plan, original, survey=True)


def bind_members(record, plan, original, *, survey=False):
    """Attach the assessed additive panel, independently of numerical agreement."""
    editor = RecordBuilder._for_edit(record, original)
    index = local_index(record)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or []}
    claimed = {e["membership"]["target_measurement_ref"] for e in record["entries"] if e.get("membership")}
    edits = []
    for step in plan:
        key, members = step["target"], step["members"]
        host = owners[key]
        kinds = {"detail"} if survey else {"total", "subtotal"}
        require(key not in claimed and host["kind"] in kinds and "membership" not in host,
                f"{key}: changed or already assigned summary")
        minimum = 2 if survey else 1
        require(len(set(members)) == len(members) >= minimum and key not in members
                and all(owners[m]["part_id"] == host["part_id"]
                        and owners[m]["kind"] in {"detail", "subtotal"} for m in members),
                f"{key}: invalid or cross-part members")
        measures = [index[m] for m in [*members, key]]
        require(all(m.get("expression") and m["adopted"] and m["function"] == "amount" for m in measures)
                and len({_axis(m["adopted"]) for m in measures}) == 1,
                f"{key}: missing value or incompatible accounting axes")
        starts = [index[m["expression"]["terms"][0]["evidence"][0]]["spans"][0] for m in measures]
        order = [(s["line"], s["token_start"], s.get("character_start", 0)) for s in starts]
        if survey:
            _survey(editor.lines, order, measures, step)
            require(all(owners[m]["kind"] == "detail" for m in members),
                    f"{key}: expected individual parcels")
            host["kind"] = step["kind"]
        else:
            require(order == sorted(order) and order[-2] < order[-1], f"{key}: wrong panel order")
        membership = editor.new_id("membership")
        host["membership"] = dict(id=membership, target_measurement_ref=key,
                                  state="complete", member_measurement_ids=members)
        claimed.add(key)
        targets = [dict(record_id=membership, field=path) for path in ("/state", "/member_measurement_ids")]
        if survey:
            targets.append(dict(record_id=host["id"], field="/kind"))
        refs = [ref for m in measures for ref in m["evidence"]]
        refs.extend(step["refs"])
        claim = editor.qualify(targets, "well_supported", ["evidence_dependence", "permitted_use"],
                               step["text"], list(dict.fromkeys(refs)), step["premises"])
        edit = dict(id=host["id"], target=key, membership=membership, assessment=claim)
        if survey:
            edit.update(prior="detail", result=host["kind"])
        edits.append(edit)
    return edits
