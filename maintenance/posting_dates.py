"""Preserve the documentary coverage of a dated caption on its explicit postings."""

from collections import defaultdict

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator.common import NUMBERED, local_index, source_lines


def decisions():
    return decisions_for("posting_dates", key="caption")


def scopes(record, original):
    """Distinguish a dated panel from another statement on the same tablet."""
    doc = record["document"]
    ix = local_index(record)
    numbered = {n for n, line in enumerate(source_lines(original), 1) if NUMBERED.match(line)}
    applied = defaultdict(set)
    for entry in record["entries"]:
        for link in entry.get("dates") or ():
            if link["role"] == "document_date":
                applied[entry["part_id"]].add(link["ref"])
    qualified = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            qualified[target["record_id"], target["field"]].append(q)

    def supports(fields):
        claims = [q for k, paths in fields for path in paths for q in qualified[k, "/" + path]]
        if all(q["support"] == "well_supported" and "alternatives" not in q for q in claims):
            return list(dict.fromkeys(q["id"] for q in claims))
        return None

    def lines(obj):
        return {s["line"] for k in obj.get("evidence") or () for s in ix[k]["spans"]}

    for rel in record["relations"]:
        if rel["type"] != "unclassified" or not rel.get("scope_refs") or not rel.get("native_label"):
            continue
        host = ix.get(rel.get("subject_id"), {})
        links = [a for a in host.get("dates") or () if a["role"] == "document_date" and a["ref"]]
        if len(links) != 1 or host["kind"] == "calculation":
            continue
        link, = links
        date = ix[link["ref"]]
        part = ix[host["part_id"]]
        if (part["kind"] not in {"tablet", "envelope"} or date["kind"] != "calendar"
                or applied[part["id"]] != {date["id"]}
                or not any(date.get(f) for f in ("month_name", "year_formula", "day", "month_number", "year_number"))):
            continue
        local = {n for n in numbered if any(a["start"] <= n < a["end"] for a in part["line_ranges"])}
        end = lines(date)
        if (not end or not end <= local or max(end) != max(local) or not lines(link) & end
                or not lines(link) <= local or not lines(rel) <= local or not lines(host) <= local
                or not lines(host) & lines(rel)):
            continue
        proofs = supports([(rel["id"], ("subject_id", "scope_refs", "type")),
                           (host["id"], ("dates", "part_id", "kind")),
                           (link["id"], ("ref", "role")), (date["id"], ("kind",))])
        if proofs is None:
            continue
        # A detached label or an unrelated heading cannot transmit its own date.
        mode = ("clause" if end <= lines(rel) else "caption" if end <= lines(host)
                else "document" if qualified[host["id"], "/dates"] else None)
        if not mode:
            continue
        others = [d for d in doc["dates"] if d["id"] != date["id"]
                  and d["kind"] in {"calendar", "interval", "relative"} and lines(d) & local]
        if others and mode != "clause":
            continue
        targets = []
        for key in rel["scope_refs"]:
            entry = ix[key]
            if (key == host["id"] or entry.get("kind") == "calculation"
                    or entry.get("part_id") != part["id"] or "kind" not in entry
                    or qualified[key, "/dates"] or supports([(key, ("kind", "part_id"))]) is None
                    or any(a["role"] in {None, "document_date"} for a in entry.get("dates") or ())
                    or ("dates" in entry and not entry["dates"])):
                continue
            loc = lines(entry)
            if loc and loc <= local and max(loc) < min(end) and not any(loc & lines(d) for d in others):
                targets.append(key)
        if targets:
            yield dict(caption=rel["id"], host=host["id"], date_link=link["id"], ref=date["id"],
                       via=mode, closing=sorted(end), periods=[d["id"] for d in others],
                       premises=proofs, entries=targets)


def repair(record, plan, original):
    available = {s["caption"]: s for s in scopes(record, original)}
    ids = set()
    for step in plan:
        expected = available.get(step["caption"])
        keys = step["entries"]
        require(expected and keys and step["basis"].strip()
                and {**expected, "basis": step["basis"],
                     "entries": [k for k in expected["entries"] if k in keys]} == step
                and ids.isdisjoint(keys), "changed or contested documentary scope")
        ids.update(keys)
    require(ids, "empty posting review")
    ix = local_index(record)
    editor = RecordBuilder._for_edit(record, original, namespace="paneldate")
    edits = []
    for step in plan:
        date = ix[step["ref"]]
        caption = ix[step["caption"]]
        refs = caption["evidence"] + ix[step["date_link"]]["evidence"] + date["evidence"]
        targets = []
        for key in step["entries"]:
            entry = ix[key]
            link = editor.new_id("link")
            entry.setdefault("dates", []).append(
                dict(id=link, role="document_date", ref=date["id"], evidence=list(date["evidence"])))
            targets.append(dict(record_id=link, field="/role"))
            refs.extend(entry["evidence"])
        reason = step["basis"] + " This identifies the document date only. Earlier references and the timing of the underlying events remain separate."
        claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                               reason, list(dict.fromkeys(refs)), step["premises"])
        for key, target in zip(step["entries"], targets):
            edits.append(dict(id=key, link=target["record_id"], ref=date["id"],
                              caption=step["caption"], assessment=claim))
    return edits
