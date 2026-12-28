"""Separate local designations carried across clauses on two reviewed tablets."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("reused_occurrences", key="place")


def _guard(record, index, step, refs, fields):
    old = index[step["place"]]
    require(old in record["mentions"] and old["kind"] == step["kind"]
            and old["literal"] == old["search_form"] == step["stem"]
            and old["evidence"] == [step["anchor"]], "changed initial occurrence")
    for q in record["qualifications"]:
        targets = q["targets"]
        if any((t["record_id"], t["field"]) in fields or t["record_id"] == old["id"] for t in targets):
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    "disputed endpoint")
        for op in q.get("alternatives", {}).get("options", []):
            for a in op["assignments"]:
                t = a["target"]
                require((t["record_id"], t["field"]) not in fields
                        and a["value"] != old["id"], "alternative endpoint")
    occupied = {(sp["line"], pos) for m in record["mentions"] for ev in m["evidence"]
                for sp in index[ev]["spans"] for pos in range(sp["token_start"], sp["token_end"])}
    require(occupied.isdisjoint(refs), "already selected occurrence")
    require(not any(old["id"] in rel.get("members", []) for rel in record["relations"]),
            "existing identity claim")
    return old


def _institution(record, step, editor, index, literals):
    purpose, link, entry, title = (index[step[k]] for k in ("purpose", "link", "entry", "title"))
    stem, old = step["stem"], step["place"]
    clause, caption = step["clause"], step["caption"]
    require(stem == "ba-gara2" and step["kind"] == "institution"
            and literals[clause] == "gu4 apin ba-gara2-ka ba-an-si"
            and literals[caption] == "ugula ur-{d}ga2-tum3-du10 sanga ba-gara2"
            and index[clause]["spans"] == [dict(line=6, token_start=0, token_end=4)]
            and index[step["anchor"]]["spans"] == [dict(line=10, token_start=3, token_end=4)]
            and title["native_label"] == "sanga ba-gara2" and title["evidence"] == [caption],
            "changed assignment or office")
    require(purpose in record["document"]["purposes"] and purpose["category"] == "production"
            and purpose["native_term"] == "apin" and purpose["entity_refs"] == [old]
            and purpose["evidence"] == [clause] and entry["participants"] == [link]
            and any(p["ref"] == purpose["id"] for p in entry["purposes"])
            and link["role"] == "beneficiary" and link["ref"] == old
            and link["evidence"] == [clause, caption], "changed allocation")
    fields = {(purpose["id"], "/entity_refs"), (link["id"], "/ref"), (entry["id"], "/participants")}
    m = _guard(record, index, step, [(6, 2)], fields)
    ev = editor.anchor(6, 2, 3, 0, len(stem))
    mid = editor.mention("institution", [ev], m["part_id"], stem)
    purpose["entity_refs"] = [mid]
    link["ref"] = mid
    refs = [clause, ev, caption, step["anchor"]]
    same = editor.add("relations", dict(type="local_coreference", members=[mid, old],
                                         evidence=refs), "rel")
    targets = [(mid, "/kind"), (mid, "/search_form"), (same, "/members"),
               (purpose["id"], "/entity_refs"), (link["id"], "/ref")]
    text = ("The plough assignment at L6 names ba-gara2 with external -ka. The sanga title "
            "at L10 repeats ba-gara2 under the supervisor of this assignment. Keep both "
            "occurrences of the local institutional designation. The allocation and its "
            "purpose cite the occurrence in the plough clause.")
    return [(old, mid, refs, targets, text)]


def _property(record, step, editor, index, literals):
    old = step["place"]
    require(step["kind"] == "place" and step["stem"] == "e2"
            and index[step["anchor"]]["spans"] == [dict(line=6, token_start=3, token_end=4)]
            and literals[step["initial"]] == "6(disz) 1/3(disz) sar e2 lu2-gu#-[la] u3 al-la-ba-ni-du11",
            "changed measured property")
    fields = set()
    for row in step["clauses"]:
        entry, link = index[row["entry"]], index[row["link"]]
        clause = row["evidence"]
        require(literals[clause] == row["words"] and row["words"].split()[0] in {"e2", "e2-a"}
                and index[clause]["spans"] == [dict(line=row["line"], token_start=0,
                                                     token_end=len(row["words"].split()))]
                and clause in entry["evidence"] and entry["places"] == [link]
                and link["role"] == "reference_location" and link["ref"] == old
                and link["evidence"] == [step["anchor"]], "changed house reference")
        fields.update([(entry["id"], "/places"), (link["id"], "/ref"), (link["id"], "/evidence")])
        for rid, field, actor in row["relations"]:
            rel = index[rid]
            other = "subject_id" if field == "object_id" else "object_id"
            require(rel[field] == old and rel[other] == actor and clause in rel["evidence"]
                    and rel["scope_refs"] == [entry["id"]], "changed property association")
            fields.add((rid, "/" + field))
        require(row["reason"] in index and clause in index[row["reason"]]["evidence_refs"]
                and index[row["reason"]]["text"] == row["prior"], "changed legal reading")
    m = _guard(record, index, step, [(row["line"], 0) for row in step["clauses"]], fields)
    changes = []
    members, refs = [old], [step["initial"]]
    require(literals["ev10"] == "{gesz}kiri6-sze3 ba-an-gub"
            and literals["ev38"] == "{gesz}kiri6-sze3 ba-an-gub-ba-ni"
            and literals["ev35"] == "lu2-gu-la u3 al-la-ba-ni-du11 szesz-a-na"
            and literals["ev36"] == "ba-ne-gi-in", "different orchard confirmation")
    refs.append("ev10")
    for row in step["clauses"]:
        if row["words"].startswith("e2-a "):
            ev = editor.anchor(row["line"], 0, 1, 0, 2)
        else:
            ev = editor.anchor(row["line"], 0, 1)
        mid = editor.mention("place", [ev], m["part_id"], "e2")
        members.append(mid)
        refs.extend([row["evidence"], ev])
        index[row["link"]].update(ref=mid, evidence=[row["evidence"]])
        targets = [(mid, "/kind"), (row["link"], "/ref")]
        for rid, field, actor in row["relations"]:
            index[rid][field] = mid
            targets.append((rid, "/" + field))
        changes.append((old, mid, [row["evidence"], ev], targets, row["reasoning"]))
    refs.extend(["ev38", "ev35", "ev36"])
    same = editor.add("relations", dict(type="local_coreference", members=members,
                                         evidence=refs), "rel")
    text = ("The measured house of Lugula and Allabani recurs in the testimony and admission. "
            "Ur-Baba's oath concerns this house. The confirmation repeats the orchard clause "
            "and the two named beneficiaries, identifying the same property under the "
            "description e2 ur-{d}ba-ba6-ke4. The five occurrences refer to one disputed parcel.")
    changes.append((old, same, refs, [(same, "/members")], text))
    return changes


def repair(record, plan, original):
    literals, _ = _witness(record["document"], original)
    index = local_index(record)
    editor = RecordBuilder._for_edit(record, original, namespace="occurrence")
    step, = plan
    if step["kind"] == "institution":
        changes = _institution(record, step, editor, index, literals)
    else:
        changes = _property(record, step, editor, index, literals)
    edits = []
    for old, mid, refs, targets, text in changes:
        paths = [dict(record_id=k, field=f) for k, f in targets]
        qid = editor.qualify(paths, "well_supported", ["meaning", "evidence_dependence"], text, refs)
        edits.append(dict(id=mid, prior=old, targets=paths, qid=qid))
    return edits
