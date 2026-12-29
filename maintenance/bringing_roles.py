"""Preserve the prospective bringer separately from agents and documentary parties."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("bringing_roles", key="actor")


def _pin(record, step):
    ix = local_index(record)
    doc = record["document"]
    claim = ix[step["basis"]]
    return digest(encode([doc["source_id"], doc["source_version"],
                          {k: v for k, v in step.items() if k != "pin"},
                          ix[step["actor"]], claim, ix[claim["reasoning_ref"]],
                          [ix[k] for k in step["evidence"]],
                          [ix[k] for k in step["entries"]]]))


def repair(record, plan, original):
    require(len(plan) == 1, "expected one bringing clause")
    step, = plan
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    actor, start, end = step["actor"], step["line"], step["end"]
    m, q = ix[actor], ix[step["basis"]]
    require(step["pin"] == _pin(record, step) and step["reason"].strip()
            and m in record["mentions"] and m["kind"] == "person"
            and q in record["qualifications"] and q["support"] == "well_supported"
            and "alternatives" not in q and step["reading"] in ix[q["reasoning_ref"]]["text"],
            "changed prospective actor or assessment")
    name = m["literal"]
    require(1 <= start <= end <= len(lines) and end - start <= 2
            and len(m["evidence"]) == 1 and ix[m["evidence"][0]]["spans"] ==
            [dict(line=start, token_start=0, token_end=1)]
            and line_tokens(lines[start - 1]) == ([name, "tum3-dam"] if start == end else [name])
            and (start == end or line_tokens(lines[end - 1]) == ["tum3-dam"])
            and (end - start < 2 or lines[start].strip() == "@reverse"
                 or (name.endswith("-ke4") and line_tokens(lines[start]) == ["ur-bad3-tibirx(KU)-ra"])),
            "changed actor or bringing phrase")
    pred = step["predicate"]
    require(pred in step["evidence"] and text[pred] in ("tum3-dam", name + " tum3-dam")
            and ix[pred]["spans"][0]["line"] == end, "changed native predicate")
    pairs = [(e, p) for e in record["entries"] for p in (e.get("participants") or [])
             if p["ref"] == actor]
    require(pairs and [e["id"] for e, p in pairs] == step["entries"]
            and [p["id"] for e, p in pairs] == step["links"]
            and len(set(step["entries"])) == len(pairs), "changed actor scope")
    actions = set()
    for e, p in pairs:
        a = e.get("action") or {}
        actions.add(a.get("id"))
        require(p["role"] == step["prior"] in {"associated_person", "document_party", "intermediary"}
                and "native_label" not in p and e["part_id"] == m["part_id"]
                and p["evidence"] == step["anchors"] and set(p["evidence"]) <= set(step["evidence"])
                and " ".join(text[k] for k in p["evidence"]) in (name, name + " tum3-dam")
                and pred in a.get("evidence", [])
                and (a["type"], a["state"]) in {("obligation", "owed"), ("other", "intended")},
                "changed bringing role or action")
    for claim in record["qualifications"]:
        for target in claim["targets"]:
            k, field = target["record_id"], target["field"]
            require(k not in step["links"], "prior role assessment")
            if k in step["entries"] and field.startswith("/participants"):
                # P207620 assesses both arrays for the distinct kiszib3 attribution.
                note = ix[claim["reasoning_ref"]]
                require(record["document"]["source_id"] == "P207620" and field == "/participants"
                        and claim["id"] == "q10" and claim["support"] == "well_supported"
                        and "alternatives" not in claim and note["evidence_refs"] == ["ev4"]
                        and text["ev4"] == "kiszib3 {d}utu-kalam-ma"
                        and "The body names Utu-kalama in kiszib3" in note["text"]
                        and any(p["role"] == "document_party" and p["ref"] != actor
                                and p["evidence"] == ["ev4"] for p in ix[k]["participants"]),
                        "prior participant assessment")
            if k in actions or k == actor or (k in step["entries"] and field == "/action"):
                require(claim["support"] == "well_supported" and "alternatives" not in claim,
                        "held actor or action")
        for opt in claim.get("alternatives", {}).get("options", []):
            for assignment in opt["assignments"]:
                k = assignment["target"]["record_id"]
                require(k not in actions and k != actor and k not in step["links"]
                        and k not in step["entries"], "competing assignment")
    editor = RecordBuilder._for_edit(record, original, namespace="bringing")
    targets = [dict(record_id=k, field="/role") for k in step["links"]]
    qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                         step["reason"], step["evidence"], premise_refs=[q["id"]])
    edits = []
    for e, p in pairs:
        prior = p.copy()
        p.update(role="unclassified", native_label="tum3-dam",
                 evidence=list(dict.fromkeys([*p["evidence"], pred])))
        edits.append(dict(id=p["id"], prior=prior, result=p.copy(), assessment=qid))
    return edits
