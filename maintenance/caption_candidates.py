"""Separate disputed complete spellings from the captions and source links they qualify."""

from .author import RecordBuilder
from .key_conditions import _conditioned
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, local_index


def decisions():
    return decisions_for("caption_candidates", key="mention")


def binding(record, index, step):
    key = step["mention"]
    claims = [index[k] for k in sorted(step["notes"])]
    notes = [index[c["reasoning_ref"]] for c in claims]
    anchors = set(index[key]["evidence"]).union(*(n["evidence_refs"] for n in notes))
    linked = {t["record_id"] for q in claims for t in q["targets"]}
    owners = [e for e in record["entries"]
              if any(p.get("ref") == key for p in e.get("participants") or [])]
    return digest(encode([record["document"]["source_id"], claims, notes, owners,
                          [index[k] for k in sorted(anchors | linked)],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    require(plan, "empty caption decisions")
    literal, _ = _witness(record["document"], original)
    ix = local_index(record)
    claims = record["qualifications"]
    staged, seen = [], set()
    for step in plan:
        key, qid = step["mention"], step["claim"]
        q, m = ix[qid], ix[key]
        target = dict(record_id=key, field="/search_form")
        old = m["search_form"]
        refs = m["evidence"]
        require(m in record["mentions"] and len(refs) == 1 and literal[refs[0]] == m["literal"]
                and old and _conditioned(m["literal"], old) and "spelling_" + key not in ix
                and q["support"] == "ambiguous" and target in q["targets"]
                and step["pin"] == binding(record, ix, step), f"{key}: changed reading")
        affected = set(step["notes"])
        require(qid in affected and not seen.intersection(affected)
                and step.get("text", step["notes"][qid]).strip()
                and all(v.strip() for v in step["notes"].values()), "overlapping or empty decision")
        seen.update(affected)
        for k in affected:
            c = ix[k]
            require(c in claims and "alternatives" not in c
                    and sum(x["reasoning_ref"] == c["reasoning_ref"] for x in claims) == 1,
                    f"{k}: shared reason or prior alternative")
        if "ending" in step:
            ending = ix[step["ending"]]
            links = [p for e in record["entries"] for p in e.get("participants") or []
                     if p.get("ref") == key]
            ids = {qid, ending["id"]}
            related = [ix[k] for k in affected - ids]
            slots = [dict(record_id=p["id"], field="/ref") for p in links]
            if m["kind"] is None:
                slots.append(dict(record_id=key, field="/kind"))
            require(ending["id"] in affected and ending["support"] == "well_supported"
                    and ending["targets"] == q["targets"] == [target]
                    and m["literal"].endswith("-ta") and links
                    and all(p["role"] == "source" for p in links)
                    and len(related) == len(slots)
                    and all(any(c["targets"] == [t] for c in related) for t in slots),
                    f"{key}: changed source attachment")
        else:
            ids, links = {qid}, []
            require(affected == ids and step.get("text") and len(q["targets"]) > 1
                    and len(ix[refs[0]]["spans"]) == 1 and "null_reason" not in q
                    and m["kind"] in {"unnamed_role_holder", "collective"},
                    f"{key}: expected a joint caption assessment")
        require({c["id"] for c in claims if target in c["targets"]} == ids,
                f"{key}: competing spelling claim")
        staged.append((step, m, q, target, links))

    editor = RecordBuilder._for_edit(record, original, namespace="caption")
    changes = []
    for step, m, q, target, links in staged:
        key, old = m["id"], m["search_form"]
        for k, text in step["notes"].items():
            ix[ix[k]["reasoning_ref"]]["text"] = text
        option = dict(id="spelling_" + key, assignments=[dict(target=target.copy(), value=old)])
        options = dict(exhaustive=False, options=[option])
        if links:
            # The two source-case assessments now target the documented roles.
            ix[step["ending"]]["targets"] = [dict(record_id=p["id"], field="/role") for p in links]
            for k in step["notes"]:
                if ix[k]["targets"][0]["field"] == "/ref":
                    ix[k]["support"] = "well_supported"
            q.update(alternatives=options, null_reason="unresolved")
            candidate = q["id"]
        else:
            q["targets"].remove(target)
            span, = ix[m["evidence"][0]]["spans"]
            marks = []
            for i, word in enumerate(m["literal"].split(), span["token_start"]):
                for condition in _conditioned(word, conservative_search_form(word)) or []:
                    ref = editor.anchor(span["line"], i, i + 1)
                    marks.append(dict(condition=condition, evidence_ref=ref))
            candidate = editor.qualify([target], "ambiguous",
                                       ["meaning", "evidence_dependence", "permitted_use"],
                                       step["text"], m["evidence"], null_reason="unresolved",
                                       reading_marks=marks, alternatives=options)
        m["search_form"] = None
        changes.append(dict(id=key, prior=old, assessment=q["id"], candidate=candidate))
    editor.refresh()
    return changes
