"""Reference a written duration without duplicating its value.

Only the attested versions in periods.jsonl are eligible. A duration record
can preserve a cadence, a held length or an included component independently
of any entry attachment. An entry link requires a separate scope decision.
"""

import re

from .storage import decisions_for, require
from .validator import _witness, extract_evidence, local_index

_MARKER = {"u4": "u4", "month": "iti", "year": "mu",
           "atf:u4": "u4", "atf:iti": "iti", "atf:mu": "mu"}


def decisions():
    return decisions_for("periods", key=0)


def _cells(anchor):
    return {(span["line"], pos) for span in anchor["spans"]
            for pos in range(span["token_start"], span["token_end"])}


def repair(record, plan, original):
    """Apply the reviewed references after other amendments to this version."""
    document = record["document"]
    words, lines = _witness(document, original)
    index = local_index(record)
    entries = {entry["id"]: entry for entry in record["entries"]}
    durations = {date["measurement_ref"]: date["id"] for date in document["dates"]
                 if date["kind"] == "duration"}
    linked = {link["ref"] for entry in entries.values() for link in entry.get("dates") or ()}
    guarded = {(t["record_id"], t["field"]) for q in record["qualifications"]
               for t in q["targets"] if q["support"] != "well_supported" or t["field"] == "/dates"}
    proposed = {a["value"] for q in record["qualifications"]
                for option in q.get("alternatives", {}).get("options", ())
                for a in option["assignments"] if isinstance(a["value"], str)}
    edits = []
    for key, owner, subject, existing, evidence, target, reason in plan:
        entry, measure = entries[owner], index[key]
        require(measure in (entry.get("measurements") or ()) and measure["function"] == "duration"
                and measure["subject_ref"] == subject and measure["expression"]
                and not measure.get("derivation") and reason.strip(),
                f"{key}: changed duration or owner")
        require((key, "/function") not in guarded and durations.get(key) == existing
                and (existing is None or (existing not in linked | proposed and target)),
                f"{key}: changed temporal interpretation or duplicate reference")

        # A single line can give both a monthly basis and an extent, or two
        # different cohorts. Only the pinned token range belongs to this period.
        refs, anchors = [], []
        for ref in evidence:
            if isinstance(ref, list):
                line, start, end = ref
                ref = "period_evidence_" + key
                require(ref not in index, f"{key}: conflicting period anchor")
                anchor = dict(id=ref, spans=[dict(line=line, token_start=start, token_end=end)])
                words[ref] = extract_evidence(anchor, lines)
                index[ref] = anchor
                anchors.append(anchor)
            refs.append(ref)
        terms = measure["expression"]["terms"]
        cells = set().union(*(_cells(index[k]) for k in refs))
        markers = {word for k in refs for word in re.findall(r"\b(u4|iti|mu)\b", words[k])}
        require(terms and all(_cells(index[k]) <= cells for t in terms for k in t["evidence"])
                and all(_MARKER.get(t["unit"]) in markers for t in terms),
                f"{key}: evidence must cover the measured expression and its time word")

        date = existing or "period_" + key
        link = None
        if target:
            # A common period can belong to a group that explicitly serves as
            # measurement subject, even when its wording has its own entry.
            scope = entries[target]
            local = target == owner and (subject == owner or any(
                item["id"] == subject for item in entry.get("items") or ()))
            link = "period_link_" + key
            require((local or (target == subject and scope["kind"] == "group"))
                    and scope["part_id"] == entry["part_id"]
                    and (measure["adopted"] or {}).get("dimension") == "time"
                    and (key, "/subject_ref") not in guarded and (target, "/dates") not in guarded
                    and link not in index,
                    f"{key}: changed or disputed period scope")
        if not existing:
            require(date not in index, f"{key}: conflicting period ID")
            index[date] = dict(id=date, kind="duration", measurement_ref=key, evidence=list(refs))
            document["dates"].append(index[date])
            durations[key] = date
        document["evidence"].extend(anchors)
        if link:
            index[link] = dict(id=link, role="duration", ref=date, evidence=list(refs))
            scope.setdefault("dates", []).append(index[link])
            linked.add(date)
        edits.append(dict(id=key, date=date, created=not existing, entry=target,
                          link=link, evidence=refs, reason=reason))
    return edits


def attachments(record, plan, original):
    """A measure of elapsed time accompanies a separate date or its own duration entry."""
    index = local_index(record)
    assessed = {t["record_id"] for q in record["qualifications"] for t in q["targets"]}

    def cells(obj):
        return set().union(*(_cells(index[k]) for k in obj["evidence"]))

    edits = []
    for host, key, date, measure, prior, result, reason in plan:
        link, authority = index[key], index[date]
        require(link in index[host]["dates"] and link["ref"] == date and key not in assessed
                and prior == link["role"] and prior in {"entry_date", "document_date"}
                and result == "duration" and reason.strip()
                and authority["kind"] == "duration" and authority["measurement_ref"] == measure
                and index[measure]["function"] == "duration" and cells(link) & cells(authority),
                f"{key}: changed or unsupported duration attachment")
        link["role"] = result
        edits.append(dict(id=key, prior=prior, result=result, ref=date, reason=reason))
    return edits
