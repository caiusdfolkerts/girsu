"""Align existing scoped party links with their own closing caption."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("panel_parties", key="caption")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    entries = {e["id"]: e for e in record["entries"]}
    targets = {(t["record_id"], t["field"]): q for q in record["qualifications"]
               for t in q["targets"] if q["support"] == "well_supported" and "alternatives" not in q}
    qualified = {t["record_id"] for q in record["qualifications"] for t in q["targets"]}
    pending, seen = [], set()
    for step in plan:
        caption = ix[step["caption"]]
        group = entries[caption["subject_id"]]
        proof = targets.get((caption["id"], "/scope_refs"))
        label = text[caption["evidence"][0]]
        actor = ix[step["actor"]]
        person = ix[step["person"]]
        role = step["role"]
        refs = list(caption["evidence"])
        require(caption in record["relations"] and caption["type"] == "unclassified"
                and caption["native_label"].splitlines()[0] == label == step["label"]
                and proof and proof["id"] == step["scope"]
                and person in record["mentions"] and person["kind"] == "person"
                and person["part_id"] == group["part_id"] and step["reason"].strip(),
                f"{caption['id']}: changed closing clause")
        clause, = ix[refs[0]]["spans"]
        holder, = ix[person["evidence"][0]]["spans"]
        require(clause["line"] == holder["line"] and holder["token_end"] <= clause["token_end"]
                and holder["token_start"] == clause["token_start"] + int(role == "supervisor"),
                f"{person['id']}: different occurrence")
        if role == "supervisor":
            require(group["kind"] == "group" and actor in record["relations"]
                    and actor["type"] == "title" and actor["subject_id"] == person["id"]
                    and actor["value"] == dict(code="overseer", native_term="ugula")
                    and person["search_form"] and label.split()[0] in ("ugula", "[ugula]")
                    and label.split()[1] == person["literal"]
                    and text[actor["evidence"][0]] == label.split()[0],
                    f"{actor['id']}: changed overseer title or bearer")
            refs.extend(actor["evidence"])
        else:
            require(actor in group["participants"] and actor["ref"] == person["id"]
                    and actor["role"] == role and actor["evidence"] == caption["evidence"]
                    and label.startswith(person["literal"])
                    and ((role == "associated_person" and group["kind"] == "group"
                          and group["action"]["type"] == "reference")
                         or (role == "custodian" and group["action"]["type"] == "custody"
                             and (actor["id"], "/role") in targets
                             and label.split()[-1] in ("i3-dab5", "[i3-dab5]", "i3-[dab5]"))),
                    f"{actor['id']}: changed panel role")
        refs.extend(person["evidence"])
        links = []
        for k in caption["scope_refs"]:
            entry = entries[k]
            for p in entry.get("participants", []):
                if p["ref"] != person["id"]:
                    continue
                require(entry["part_id"] == group["part_id"] and p["role"] == "unclassified"
                        and p["id"] not in qualified and p["id"] not in seen
                        and p["evidence"] == refs[:1]
                        and (p["native_label"] == label or
                             (role == "custodian" and p["native_label"] == label.split()[-1]))
                        and all(z["role"] != role for z in entry["participants"]),
                        f"{p['id']}: conflicting party or label")
                refs.extend(entry["evidence"])
                links.append(p)
                seen.add(p["id"])
        require(links and [p["id"] for p in links] == step["links"]
                and digest(encode([caption, actor, person, proof, links])) == step["pin"],
                f"{caption['id']}: changed panel membership")
        pending.append((step, links, list(dict.fromkeys(refs))))
    editor = RecordBuilder._for_edit(record, original, namespace="panel_party")
    edits = []
    for step, links, refs in pending:
        for p in links:
            p["role"] = step["role"]
            del p["native_label"]
        claim = editor.qualify([dict(record_id=p["id"], field="/role") for p in links],
                               "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                               step["reason"], refs)
        edits.append(dict(caption=step["caption"], role=step["role"], links=step["links"], assessment=claim))
    return edits
