"""Detach only reviewed outer case endings, including on held place options."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("outer_cases", key="id")


def _pin(record, ix, step):
    key = step["id"]
    slots = [q for q in record["qualifications"] if any(t["record_id"] == key for t in q["targets"])]
    links = [(e["id"], p) for e in record["entries"] for field in ("places", "participants")
             for p in (e.get(field) or []) if p["ref"] == key]
    objects = [ix[key], *slots, *(ix[q["reasoning_ref"]] for q in slots)]
    if "parallel" in step:
        objects.append(ix[step["parallel"]])
    return digest(encode([record["document"]["source_version"], links, objects,
                          [ix[r] for obj in objects for r in obj.get("evidence", [])],
                          {k: v for k, v in step.items() if k != "pin"}]))


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    staged = []
    require(plan and len(plan) == len({row["id"] for row in plan}), "empty or duplicate case decision")
    for step in plan:
        key, n, prior = step["id"], step["line"], step["prior"]
        m = ix[key]
        anchor, = m["evidence"]
        span, = ix[anchor]["spans"]
        stem, _, ending = prior.rpartition("-")
        words = line_tokens(lines[n - 1])
        require(step["pin"] == _pin(record, ix, step) and m in record["mentions"]
                and m["literal"] == literal[anchor] and span["line"] == n
                and words == step["words"] and step["reason"].strip()
                and conservative_search_form(m["literal"]) == prior
                and ending in {"ta", "sze3"} and stem and prior != "tul2-ta", "changed phrase")
        form = step["form"]
        left, right = span["token_start"], span["token_end"]
        roles = {p["role"] for e in record["entries"] for field in ("places", "participants")
                 for p in e.get(field) or [] if p["ref"] == key}
        if form == "source":
            require(ending == "ta" and left == 1 and words[0] in ("ki", "ki#")
                    and right == len(words) and roles == {"source"}, "changed ki source")
        elif form == "journey":
            require(left and words[left - 1] == "ki" and words[right:] == ["gen-na"],
                    "changed journey phrase")
        elif form == "purpose":
            require(words == ["mu", "ma-ni-sze3"] and left == 1, "changed mu clause")
        else:
            require(form == "place" and m["kind"] == "place"
                    and roles == ({"origin"} if ending == "ta" else {"destination"}),
                    "changed geographic function")
        target = dict(record_id=key, field="/search_form")
        claims = [q for q in record["qualifications"] if target in q["targets"]]
        q = ix[step["claim"]] if step.get("claim") else None
        require(claims == ([q] if q else []) and (not q or q["targets"] == [target]),
                "different lexical assessment")
        if m["search_form"] is None:
            require(form == "place" and q and q["support"] == "ambiguous"
                    and q.get("null_reason") == "unresolved", "not a held place")
            option, = q["alternatives"]["options"]
            require(not q["alternatives"]["exhaustive"]
                    and option["assignments"] == [dict(target=target, value=prior)],
                    "changed place candidate")
            owner, field = option["assignments"][0], "value"
        else:
            require(m["search_form"] == prior and (not q or
                    (q["support"] == "well_supported" and "alternatives" not in q)),
                    "changed adopted key")
            owner, field = m, "search_form"
        if "parallel" in step:
            peer = ix[step["parallel"]]
            require(peer["kind"] == m["kind"] == "place" and peer["search_form"] == stem
                    and peer["literal"] == prior, "changed comparison")
        staged.append((step, owner, field, stem, target, q))
    editor = RecordBuilder._for_edit(record, original, namespace="outer_case")
    edits = []
    for step, owner, field, stem, target, q in staged:
        n = step["line"]
        refs = [editor.anchor(n, 0, len(step["words"]))]
        if "parallel" in step:
            refs.extend(ix[step["parallel"]]["evidence"])
        owner[field] = stem
        if q:
            note = ix[q["reasoning_ref"]]
            note["text"] += " " + step["reason"]
            note["evidence_refs"] = list(dict.fromkeys(note["evidence_refs"] + refs))
            assessment = q["id"]
        else:
            assessment = editor.qualify([target], "well_supported", ["meaning", "evidence_dependence"],
                                        step["reason"], refs)
        edits.append(dict(id=step["id"], prior=step["prior"], result=stem,
                          assessment=assessment, candidate=field == "value"))
    return edits
