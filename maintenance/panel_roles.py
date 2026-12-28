"""Classify already linked panel supervisors and custodians at their existing scope."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("panel_roles", key="caption")


def binding(ix, step):
    """The sole caption actor, prior assessments and exact participant incidences."""
    refs = [step["caption"], step["actor"], *step["claims"], *step["links"]]
    if step["title"]:
        refs.append(step["title"])
    host = ix[ix[step["caption"]]["subject_id"]]
    return digest(encode([host, *[ix[k] for k in refs]]))


def _prepare(record, ix, text, lines, step):
    caption, actor = ix[step["caption"]], ix[step["actor"]]
    host = ix[caption["subject_id"]]
    n = step["line"]
    words = line_tokens(lines[n - 1])
    head = caption["evidence"][0]
    scope = caption["scope_refs"]
    entries = {e["id"]: e for e in record["entries"]}
    earlier = [entries[k] for k in scope if k != host["id"]]
    require(n >= 1 and step["reason"].strip() and binding(ix, step) == step["pin"]
            and host in record["entries"] and host["kind"] == "group"
            and host["evidence"] == caption["evidence"] and host["action"]["evidence"] == [head]
            and caption["type"] == "unclassified" and caption in record["relations"]
            and caption["native_label"].splitlines()[0] == text[head] == " ".join(words)
            and actor in record["mentions"] and actor["kind"] == "person" and actor["search_form"]
            and actor["part_id"] == host["part_id"] and earlier and len(set(scope)) == len(scope)
            and all(e["part_id"] == host["part_id"] and e["evidence"] and
                    all(z["line"] < n for k in e["evidence"] for z in ix[k]["spans"])
                    for e in earlier), f"{n}: changed panel, designation or closing caption")
    office = step["title"]
    role = "supervisor" if office else "custodian"
    pos = 1 if office else 0
    name, = actor["evidence"]
    require(ix[head]["spans"] == [dict(line=n, token_start=0, token_end=len(words))]
            and ix[name]["spans"] == [dict(line=n, token_start=pos, token_end=pos + 1)]
            and words[pos] == text[name] == actor["literal"], f"{n}: changed bearer")
    refs = [*caption["evidence"], name]
    if office:
        title = ix[office]
        marker, = title["evidence"]
        require(host["action"]["type"] == "reference" and words[0] in ("ugula", "[ugula]")
                and title in record["relations"] and title["type"] == "title"
                and title["subject_id"] == actor["id"]
                and title["value"] == dict(code="overseer", native_term="ugula")
                and text[marker] == words[0]
                and ix[marker]["spans"] == [dict(line=n, token_start=0, token_end=1)],
                f"{n}: missing adopted overseer title")
        refs.append(marker)
    else:
        require(host["action"]["type"] == "custody" and host["action"]["state"] == "stated"
                and len(words) == 2 and words[1] in ("i3-dab5", "i3-[dab5]", "[i3-dab5]"),
                f"{n}: missing adopted custody predicate")

    pairs = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
             if p["ref"] == actor["id"]]
    changes = [(e, p) for e, p in pairs if p["role"] == "unclassified"]
    links = [p for e, p in changes]
    require(links and [p["id"] for p in links] == step["links"]
            and all(p["evidence"] == [head] and p["native_label"] in
                    ([text[head]] if office else [text[head], "i3-dab5"]) for p in links),
            f"{n}: changed role or written label")
    if step["level"] == "group":
        require(changes == pairs and host.get("participants") == links and len(links) == 1
                and (host["id"] in scope) == bool(office), f"{n}: competing group party")
    else:
        detail = [e for e in earlier if e["kind"] == "detail"]
        require(step["level"] == "detail" and len(changes) == len(detail)
                and {e["id"] for e, p in changes} == {e["id"] for e in detail}
                and host["id"] not in scope, f"{n}: changed roster membership")
        if office:
            require(pairs == changes and not host.get("participants"), f"{n}: competing overseer")
        else:
            existing, = host["participants"]
            require(len(pairs) == len(links) + 1 and existing["role"] == role
                    and existing["ref"] == actor["id"] and existing["evidence"] == [head],
                    f"{n}: conflicting panel custodian")

    protected = {caption["id"], actor["id"], host["id"], host["action"]["id"], office,
                 *(p["id"] for e, p in pairs)}
    owners = {e["id"] for e, p in pairs}
    targets = [q for q in record["qualifications"] if any(t["record_id"] in protected or
               (t["record_id"] in owners and t["field"] == "/participants") for t in q["targets"])]
    require([q["id"] for q in targets] == step["claims"]
            and all(q["support"] == "well_supported" and "alternatives" not in q for q in targets)
            and not any(t["record_id"] in step["links"] for q in targets for t in q["targets"])
            and any(dict(record_id=caption["id"], field="/scope_refs") in q["targets"] for q in targets),
            f"{n}: competing or changed role assessment")
    return role, links, refs


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pending = [_prepare(record, ix, text, lines, step) for step in plan]
    ids = [p["id"] for _, links, _ in pending for p in links]
    require(ids and len(ids) == len(set(ids)), "empty or overlapping panel roles")
    editor = RecordBuilder._for_edit(record, original, namespace="panelrole")
    edits = []
    for step, (role, links, refs) in zip(plan, pending):
        q = editor.qualify([dict(record_id=p["id"], field="/role") for p in links],
                           "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], list(dict.fromkeys(refs)))
        for p in links:
            edits.append(dict(id=p["id"], prior=p.pop("native_label"), result=role,
                              assessment=q, caption=step["caption"]))
            p["role"] = role
    return edits
