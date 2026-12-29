"""Identify the named measurers of a survey, leaving each register's scope intact."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("survey_actors", key="entry")


def _pin(record, step):
    ix = local_index(record)
    d = record["document"]
    claims = [ix[key] for key in step["premises"]]
    return digest(encode([d["source_id"], d["source_version"],
                          {k: v for k, v in step.items() if k != "pin"},
                          ix[step["entry"]], [ix[k] for k in step["actors"]],
                          [ix[k] for k in step["evidence"]],
                          claims, [ix[q["reasoning_ref"]] for q in claims]]))


def repair(record, plan, original):
    require(len(plan) == 1, "expected one survey")
    step, = plan
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    e = ix[step["entry"]]
    a = e.get("action") or {}
    label, n = step["predicate"], step["line"]
    require(e in record["entries"] and e["kind"] in {"detail", "group"}
            and record["document"]["document_type"] == "account"
            and _pin(record, step) == step["pin"]
            and a.get("type") == step["type"] in {"other", "assessment"}
            and a.get("state") == step["state"] in {"source_asserts_completed", "stated"}
            and (a["type"] == "assessment" or a.get("native_label") == label),
            "changed survey or interpretation")
    actors, links = step["actors"], step["links"]
    require(label in {"ib2-gid2", "i3-gid2", "ib2-gid2#"}
            and len(actors) == len(set(actors)) == len(links) == (1 if label == "i3-gid2" else 2)
            and 1 <= step["start"] <= n <= len(lines) and n - step["start"] <= 2,
            "changed number of measurers or clause")
    words = [line_tokens(lines[i - 1]) for i in range(step["start"], n + 1)]
    phrase = [word for row in words for word in row]
    require(words == step["words"] and all(words) and phrase[-1] == label
            and not set(phrase) & {"giri3", "kiszib3", "ugula", "ki"}
            and sum(v in {"u3", "[u3]"} for v in phrase) == len(actors) - 1,
            "different measuring clause")
    pred = step["anchor"]
    require(pred in step["evidence"] and pred in a["evidence"]
            and label in text[pred].split() and len(ix[pred]["spans"]) == 1
            and ix[pred]["spans"][0]["line"] == n
            and ix[pred]["spans"][0]["token_end"] == len(words[-1]),
            "predicate unavailable on this action")
    pairs = [(host["id"], p) for host in record["entries"]
             for p in (host.get("participants") or []) if p["ref"] in actors]
    require([(host, p["id"]) for host, p in pairs] == [(e["id"], k) for k in links]
            and [p["ref"] for _, p in pairs] == actors
            and [p["id"] for p in e["participants"]
                 if p["role"] in {"associated_person", "document_party"}] == links,
            "partial or different actor assignment")
    for pos, (_, p) in enumerate(pairs):
        m = ix[p["ref"]]
        require(p["role"] == step["prior"] in {"document_party", "associated_person"}
                and "native_label" not in p and set(p["evidence"]) <= set(step["evidence"])
                and m in record["mentions"] and m["kind"] == "person" and m["search_form"]
                and len(m["evidence"]) == 1 and len(ix[m["evidence"][0]]["spans"]) == 1
                and (m["part_id"] == e["part_id"]
                     or ix[m["part_id"]].get("parent_id") == e["part_id"]),
                "changed role or named occurrence")
        span = ix[m["evidence"][0]]["spans"][0]
        row, start = span["line"], span["token_start"]
        require(step["start"] <= row <= n and span["token_end"] == start + 1
                and text[m["evidence"][0]] == m["literal"]
                and any(z["line"] == row and z["token_start"] <= start < z["token_end"]
                        for ref in p["evidence"] for z in ix[ref]["spans"]),
                "missing name on participant")
        token = sum(len(ls) for ls in words[:row - step["start"]]) + start
        require(phrase[token] in (m["literal"], m["literal"] + "-ke4", m["literal"] + "-[ke4]")
                and ((pos == 0 and (token == 0 or phrase[:token] == ["[...]"]))
                     or (pos == 1 and phrase[token - 1] in {"u3", "[u3]"})),
                "different actor or conjunction")
    targets = [dict(record_id=k, field="/role") for k in links]
    protected = {e["id"], a["id"], *links, *actors}
    for q in record["qualifications"]:
        for target in q["targets"]:
            k = target["record_id"]
            if k in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and (k not in links or q["id"] == step["reuse"]),
                        "competing actor or prior role claim")
        for opt in q.get("alternatives", {}).get("options", []):
            require(not any(z["target"]["record_id"] in protected for z in opt["assignments"]),
                    "alternate participant or reading")
    for key in step["premises"]:
        claim = ix[key]
        require(claim in record["qualifications"] and claim["support"] == "well_supported"
                and "alternatives" not in claim
                and set(ix[claim["reasoning_ref"]]["evidence_refs"]) & set(step["evidence"]),
                "changed survey basis")
    qid = step["reuse"]
    if qid:
        require(qid in step["premises"] and all(t in ix[qid]["targets"] for t in targets)
                and set(step["evidence"]) <= set(ix[ix[qid]["reasoning_ref"]]["evidence_refs"])
                and not step["reason"], "incomplete existing role assessment")
    else:
        require(step["reason"].strip(), "missing grounds for measuring role")
        editor = RecordBuilder._for_edit(record, original, namespace="surveyor")
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], step["evidence"], premise_refs=step["premises"])
    changes = []
    for _, p in pairs:
        prior = p.copy()
        p.update(role="unclassified", native_label=label)
        if not any(label in text[k].split() for k in p["evidence"]):
            p["evidence"] = [*p["evidence"], pred]
        changes.append(dict(id=p["id"], prior=prior, result=p.copy(), assessment=qid))
    return changes
