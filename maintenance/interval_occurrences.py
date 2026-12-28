"""Keep repeated calendar occurrences distinct at reviewed interval boundaries."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("interval_occurrences", key="old")


def _places(index, refs):
    return {(sp["line"], pos) for ref in refs for sp in index[ref]["spans"]
            for pos in range(sp["token_start"], sp["token_end"])}


def repair(record, plan, original):
    doc = record["document"]
    index = local_index(record)
    text, _ = _witness(doc, original)
    dates = {d["id"]: d for d in doc["dates"]}
    editor = RecordBuilder._for_edit(record, original, namespace="period")
    pending = []
    require(plan and len({step["old"] for step in plan}) == len(plan), "empty or duplicate period")
    for step in plan:
        key, field, evidence = step["old"], step["field"], step["evidence"]
        old = dates[key]
        clause = step["clause"]
        source = step["source"]
        value, form = step["value"], step["form"]
        lead = "iti " if form == "month_name" else "mu "
        require(old["kind"] == "calendar" and form in {"month_name", "year_formula"}
                and old[form] == value and old["evidence"] == step["prior"]
                and text[old["evidence"][0]] == source
                and text[evidence] == clause and source.startswith(lead)
                and clause.startswith(lead) and step["reason"].strip(), "changed date wording")
        require(set(old) == {"id", "kind", "evidence", form}
                and _places(index, old["evidence"]).isdisjoint(_places(index, [evidence])),
                "changed or overlapping occurrence")
        span, = index[evidence]["spans"]
        offset = step.get("offset", 0)
        require(span == dict(line=step["line"], token_start=offset, token_end=offset + len(clause.split())),
                "changed physical boundary")
        if field == "ref":
            require(clause == "iti diri-ta", "different intercalary reference")
        else:
            require(field in {"start_ref", "end_ref"}, "unsupported endpoint")
        expected = lead + value
        suffix = "-sze3" if field == "end_ref" else "-ta"
        require(clause in {expected, expected + suffix}
                or (field == "end_ref" and clause == "iti sze-il2#-[la]-sze3" and expected == "iti sze-il2-la"
                    and source == "iti sze-il2-la-sze3"), "changed date form")
        sites = [index[k] for k in step["sites"]]
        require(sites and len({s["id"] for s in sites}) == len(sites)
                and all(o[field] == key and evidence in o["evidence"] for o in sites),
                "changed source application")
        if field == "ref":
            require(all(o["role"] == "reference_date" and any(o in e.get("dates", [])
                        for e in record["entries"]) for o in sites), "different starting reference")
        else:
            require(all(o in doc["dates"] and o["kind"] == "interval" for o in sites),
                    "changed endpoint type")
        protected = {key, *(o["id"] for o in sites)}
        for q in record["qualifications"]:
            if any(t["record_id"] in protected for t in q["targets"]):
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "disputed date or endpoint")
            require(all(not (isinstance(a["value"], str) and a["value"] in protected)
                        for op in q.get("alternatives", {}).get("options", [])
                        for a in op["assignments"]), "alternative date")
        require(not any(_places(index, [evidence]) & _places(index, d["evidence"])
                        and d["kind"] == "calendar" for d in doc["dates"]),
                "existing calendar authority")
        pending.append((step, old, sites))
    edits = []
    for step, old, sites in pending:
        field, evidence = step["field"], step["evidence"]
        refs = [evidence]
        fresh = dict(old, evidence=refs)
        del fresh["id"]
        mid = editor.add("dates", fresh, "date")
        targets = [dict(record_id=mid, field="/" + step["form"])]
        for site in sites:
            site[field] = mid
            targets.append(dict(record_id=site["id"], field="/" + field))
        if "link" in step:
            link = index[step["link"]]
            require(link["ref"] == sites[0]["id"] and link["evidence"] == [evidence]
                    and link["role"] == "service_period", "changed interval application")
            link["evidence"] = list(sites[0]["evidence"])
        evidence_refs = list(dict.fromkeys(old["evidence"] + refs
                                           + [k for o in sites for k in o["evidence"]]))
        marks = {}
        if step["clause"] == "iti sze-il2#-[la]-sze3":
            marks["reading_marks"] = [dict(condition=c, evidence_ref=evidence)
                                      for c in ("damaged", "restored")]
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence"],
                             step["reason"], evidence_refs, **marks)
        edits.append(dict(id=mid, prior=old["id"], sites=step["sites"], qid=qid))
    return edits
