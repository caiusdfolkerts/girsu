"""Supply the same documentary context on independently indexed parts of a posting."""

from collections import defaultdict

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import local_index
from .validator.common import NUMBERED, source_lines


def decisions():
    return decisions_for("document_contexts", key="entry")


_BASES = {
    "population": "The dated rate expressly points to this group as its population.",
    "subject": "The measured statement refers directly to this entry as its subject.",
    "scope": "The source clause is explicitly associated with the measured posting in the same witness.",
    "joint": "The dated posting includes this same clause and its participant and place.",
    "member": "The dated posting includes the group clause and its named participants.",
}


def contexts(record, original):
    """Reconstruct the documentary link from a direct referent, scope or shared clause."""
    index = local_index(record)
    numbered = {n for n, line in enumerate(source_lines(original), 1) if NUMBERED.match(line)}
    disputed = defaultdict(set)
    relations = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            if q["support"] != "well_supported" or target["field"].startswith("/dates"):
                disputed[target["record_id"]].add(target["field"].split("/")[1])
    for rel in record["relations"]:
        if rel.get("scope_refs") and rel.get("native_label"):
            relations[rel.get("subject_id")].append(rel)

    def clear(obj, *fields):
        return not disputed[obj["id"]].intersection(fields)

    def positions(obj):
        result = set()
        for key in obj.get("evidence") or ():
            for span in index[key]["spans"]:
                if set(span) != {"line", "token_start", "token_end"}:
                    return set()
                result.update((span["line"], n)
                              for n in range(span["token_start"], span["token_end"]))
        return result

    def links(e, key):
        return {a["ref"] for a in e.get(key) or ()
                if a.get("ref") and clear(a, "ref") and clear(e, key)}

    d = record["document"]
    for part in d["parts"]:
        if part["kind"] not in {"tablet", "envelope"}:
            continue
        entries = {e["id"]: e for e in record["entries"]
                   if e["part_id"] == part["id"] and e["kind"] != "calculation"}
        dates = [(i, a) for i, e in entries.items() for a in e.get("dates") or ()
                 if a.get("role") == "document_date"]
        used = {a.get("ref") for _, a in dates}
        if len(used) != 1 or None in used:
            continue
        ref = next(iter(used))
        date = index[ref]
        if date["kind"] != "calendar" or not clear(date, "kind"):
            continue
        if not any(date.get(f) for f in ("year_formula", "month_name", "month_number", "day")):
            continue
        local = {n for n in numbered if any(a["start"] <= n < a["end"]
                                            for a in part["line_ranges"])}

        def lines(obj):
            return {n for n, _ in positions(obj)}

        closing = lines(date)
        if not closing or not closing <= local or max(closing) != max(local):
            continue
        earlier = set().union(*(positions(other) for other in d["dates"]
                                if other["id"] != ref
                                and other["kind"] in {"calendar", "interval", "relative"}))
        sole = not any(n in local for n, _ in earlier)
        documented = {i: a for i, a in dates
                      if clear(a, "ref", "role") and clear(entries[i], "dates")
                      and lines(a) & closing and lines(a) <= local}
        anchors = {i: positions(e) for i, e in entries.items()}
        hosts = {i: entries[i] for i in documented
                 if entries[i].get("measurements") and lines(entries[i])
                 and lines(entries[i]) <= local and min(lines(entries[i])) <= min(closing)}

        uniform = all(i in documented for i, e in entries.items() if e.get("measurements"))

        def basis(e, loc):
            key = e["id"]
            for i, h in hosts.items():
                for m in h["measurements"]:
                    if (m.get("function") == "rate" and (m.get("adopted") or {}).get("population_ref") == key
                            and clear(m, "adopted", "function")):
                        return "population", i, m["id"]
                    if m.get("subject_ref") == key and clear(m, "subject_ref"):
                        return "subject", i, m["id"]
            for rel in relations[key]:
                scope = set(rel["scope_refs"]) - {key}
                if (scope and scope <= documented.keys() and positions(rel) & loc
                        and lines(rel) <= local and clear(rel, "subject_id", "scope_refs")):
                    for i in sorted(scope.intersection(hosts)):
                        if sole or uniform or loc <= anchors[i]:
                            return "scope", i, rel["id"]
            members = set(e.get("group_members") or ())
            for i, h in hosts.items():
                if not loc <= anchors[i]:
                    continue
                people = links(h, "participants")
                if (people & links(e, "participants") and links(h, "places") & links(e, "places")):
                    return "joint", i, i
                if members and members <= people and clear(e, "group_members"):
                    return "member", i, i
            return None

        for key, e in entries.items():
            loc = anchors[key]
            if ("dates" in e or e.get("measurements") or e["kind"] not in {"group", "detail"}
                    or not loc or earlier & loc or not lines(e) <= local or max(lines(e)) > min(closing)
                    or not clear(e, "dates", "part_id", "kind")):
                continue
            action = e.get("action")
            if action:
                if (not lines(action) or not lines(action) <= local or max(lines(action)) > min(closing)
                        or positions(action) & earlier):
                    continue
                if action.get("type") not in {None, "other", "reference"} and any(
                        h.get("action") and h["action"].get("type") == action["type"]
                        and positions(h["action"]) & positions(action) for h in hosts.values()):
                    continue
            hit = basis(e, loc)
            if hit:
                via, host, path = hit
                yield dict(entry=key, ref=ref, via=via, host=host, path=path,
                           date_link=documented[host]["id"], clause=sorted(lines(e)), closing=sorted(closing))


def repair(record, plan, original):
    """Bind only the documentary date. Preserve every date component and temporal role."""
    editor = RecordBuilder._for_edit(record, original, namespace="context")
    idx = local_index(record)
    possible = {step["entry"]: step for step in contexts(record, original)}
    require(plan and len({step["entry"] for step in plan}) == len(plan)
            and all(step == possible.get(step["entry"]) for step in plan),
            "changed or disputed documentary context")
    changes = []
    for step in plan:
        key, ref, via = step["entry"], step["ref"], step["via"]
        entry, date = idx[key], idx[ref]
        host = idx[step["host"]]
        link = editor.new_id("link")
        entry["dates"] = [dict(id=link, role="document_date", ref=ref, evidence=list(date["evidence"]))]
        evidence = list(dict.fromkeys(entry["evidence"] + idx[step["path"]]["evidence"]
                                      + host["evidence"] + date["evidence"]))
        reason = (_BASES[via] + " Its closing date documents both statements. "
                  "This leaves any uncertainty in the date intact and does not date the underlying event.")
        qid = editor.qualify([dict(record_id=link, field="/role")], "well_supported",
                             ["meaning", "evidence_dependence", "permitted_use"], reason, evidence)
        changes.append(dict(id=key, link=link, ref=ref, assessment=qid))
    return changes
