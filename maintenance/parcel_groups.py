"""Use the adopted parcel group for the cultivator links on its survey details."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("parcel_groups", key="group")


def _check(ix, lines, step):
    group, area = ix[step["group"]], ix[step["area"]]
    first, second = step["members"]
    principal, farmer, partner = group["evidence"]
    main = ix[step["main"]]
    require(group["kind"] == "group" and group["group_members"] == [first, second]
            and area["kind"] == "subtotal" and main in area["participants"]
            and main == dict(id=step["main"], ref=group["id"], role="associated_person",
                             evidence=group["evidence"]), "changed principal parcel group")
    for claim, owner, field, reason in zip(step["claims"], (group, area),
                                            ("/group_members", "/kind"),
                                            ("reason2", "reason28"), strict=True):
        q = ix[claim]
        require(q["targets"] == [dict(record_id=owner["id"], field=field)]
                and q["support"] == "well_supported" and q["reasoning_ref"] == reason
                and set(group["evidence"]) <= set(ix[reason]["evidence_refs"]),
                "changed parcel assessment")

    refs = [ev for _, _, ev in step["details"]]
    anchors = refs[:3] + [principal] + refs[3:] + step["close"] + [farmer, partner]
    words = []
    for n, key in enumerate(anchors, step["start"]):
        tokens = line_tokens(lines[n - 1])
        require(ix[key]["spans"] == [dict(line=n, token_start=0, token_end=len(tokens))],
                "changed survey line")
        words.append(tokens)
    require(words[0][-2:] == ["mer", "hi"] and words[1][-2:] == ["kur", "hi"]
            and "bar" in words[2] and words[2][-1] in ("ki", "ki#")
            and words[3][0] in ("a-sza3", "[a]-sza3#") and words[3][-1] == "GAN2"
            and words[4:-4] and all("GAN2" in row and row[-1] != "GAN2" for row in words[4:-4])
            and words[-4][-2:] == ["GAN2", "su3"] and words[-3] == ["sze-bi"]
            and words[-2:] == [[ix[first]["literal"], "engar"], ["u3", ix[second]["literal"]]],
            "changed survey sequence or caption")
    for i, (entry, link, ev) in enumerate(step["details"]):
        row = ix[entry]
        require(row["part_id"] == group["part_id"] == area["part_id"]
                and row["kind"] == "detail" and row["evidence"] == [ev]
                and row["participants"] == [dict(id=link, ref=first, role="associated_person",
                                                 evidence=[farmer])]
                and "allocation_basis" not in row, "changed detail association")
        if i >= 3:
            m, = row["measurements"]
            require(m["adopted"] is None and m["function"] is None, "changed grain reading")
    return anchors


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), "changed predecessor or parcel plan")
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    links = [k for step in plan for _, k, _ in step["details"]]
    require(links and len(links) == len(set(links)) and not any(
        t["record_id"] in links for q in record["qualifications"] for t in q["targets"]),
        "repeated or already assessed cultivator link")
    checked = [_check(ix, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="parcel")
    events = []
    for step, anchors in zip(plan, checked, strict=True):
        targets = []
        for _, key, _ in step["details"]:
            ix[key]["ref"] = step["group"]
            ix[key]["evidence"].append(anchors[-1])
            targets.append(dict(record_id=key, field="/ref"))
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], anchors, [step["main"], *step["claims"]])
        events.append(dict(id=step["group"], prior=step["members"][0], qualification=qid,
                           links=[t["record_id"] for t in targets]))
    return events
