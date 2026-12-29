"""Preserve an adopted prospective actor on the clause that assigns the duty."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("duty_parties", key="entry")


def binding(record, plan):
    rows = [{k: v for k, v in step.items() if k != "pin"} for step in plan]
    return digest(encode([record, rows]))


def _check(record, ix, text, lines, step):
    e, actor = ix[step["entry"]], ix[step["actor"]]
    action = e["action"]
    key, pred = step["link"], step["predicate"]
    evidence = step["evidence"]
    name, end = step["name"], step["end"]
    start = step["start"]
    require(e in record["entries"] and actor in record["mentions"] and actor["kind"] == "person"
            and actor["part_id"] == e["part_id"] and 1 <= start < end <= len(lines)
            and step["reason"].strip() and pred in action["evidence"]
            and (action["type"], action["state"]) in {
                ("other", "intended"), ("issue", "intended"), ("return", "owed"),
                ("obligation", "owed"), ("document_requirement", "intended")},
            "different actor or action")
    require(line_tokens(lines[start - 1]) == name.split()
            and name.split()[0] in (actor["literal"], actor["literal"] + "-ke4")
            and any(span["line"] == start and span["token_start"] == 0
                    for ref in actor["evidence"] for span in ix[ref]["spans"])
            and line_tokens(lines[end - 1]) == step["words"].split()
            and any(span["line"] == end for span in ix[pred]["spans"])
            and text[pred] == step["phrase"]
            and " " + step["label"] + " " in " " + text[pred] + " "
            and step["label"] and pred in evidence and len(evidence) == len(set(evidence))
            and set(actor["evidence"]) <= set(evidence),
            "different actor or predicate wording")
    require(any(text[ref] == name and ix[ref]["spans"][0]["line"] == start for ref in evidence),
            "missing name evidence")
    if "?" in step["label"]:
        require(step["label"] == "zi#?-re#-dam" and "Queried/damaged verb" in
                ix[ix[step["basis"][0]]["reasoning_ref"]]["text"], "lost query dependence")
    if "[" in step["label"]:
        require(step["label"] == "[mu-kux(DU) nu-mu]-kux(DU)" and name == "[ur-dub-szen-ke4]"
                and "restoration dependence" in ix[ix[step["basis"][1]]["reasoning_ref"]]["text"],
                "lost restoration dependence")
    matches = [p for p in (e.get("participants") or []) if p["ref"] == actor["id"]]
    if step["prior"] is None:
        require(record["document"]["source_id"] == "P107194" and e["id"] == "entry3"
                and key == "link_duty1" and key not in ix and "participants" not in e
                and action["type"] == "document_requirement" and step["label"] == "ha-mu-na-ab-szum2-mu"
                and step["anchors"] == actor["evidence"], "changed giving clause")
    else:
        p, = matches
        require(p["id"] == key and p["role"] == step["prior"] in {"document_party", "associated_person"}
                and "native_label" not in p and p["evidence"] == step["anchors"]
                and all(not text[ref].startswith(("giri3 ", "kiszib3 ", "igi ", "ki "))
                        for ref in p["evidence"]), "competing or changed participant")
    require(set(step["anchors"]) <= set(evidence), "missing initial participant evidence")
    basis = step["basis"]
    require(basis and len(basis) == len(set(basis)) and step["reading"].strip()
            and step["reading"] in ix[ix[basis[0]]["reasoning_ref"]]["text"],
            "changed actor interpretation")
    for qid in basis:
        q = ix[qid]
        require(q in record["qualifications"] and q["support"] == "well_supported"
                and "alternatives" not in q, "uncertain premise")
    keys = {key, e["id"], actor["id"], action["id"]}
    for q in record["qualifications"]:
        for target in q["targets"]:
            k, field = target["record_id"], target["field"]
            require(k != key, "independent participant assessment")
            if k == e["id"] and field.startswith("/participants"):
                require(q["id"] in basis and field == "/participants" and step["prior"] is not None,
                        "independent participant array assessment")
            if k in keys:
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "held actor or action")
        for opt in q.get("alternatives", {}).get("options", []):
            require(all(a["target"]["record_id"] not in keys for a in opt["assignments"]),
                    "competing assignment")


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    pin = binding(record, plan)
    require(plan and all(step["pin"] == pin for step in plan)
            and len({step["entry"] for step in plan}) == len(plan)
            and len({step["link"] for step in plan}) == len(plan),
            "changed prospective duties")
    for step in plan:
        _check(record, ix, text, lines, step)
    editor = RecordBuilder._for_edit(record, original, namespace="duty")
    edits = []
    for step in plan:
        key = step["link"]
        targets = [dict(record_id=key, field="/role")]
        if step["prior"] is None:
            prior = None
            p = dict(id=key, ref=step["actor"])
            ix[step["entry"]]["participants"] = [p]
            targets.insert(0, dict(record_id=key, field="/ref"))
        else:
            p = ix[key]
            prior = p.copy()
        p.update(role="unclassified", native_label=step["label"],
                 evidence=list(dict.fromkeys([*step["anchors"], step["predicate"]])))
        marks = []
        if "?" in step["label"]:
            marks.append(dict(evidence_ref=step["predicate"], condition="queried"))
        if "[" in step["label"]:
            marks.extend(dict(evidence_ref=ref, condition="restored")
                         for ref in [*step["anchors"], step["predicate"]])
        qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["reason"], step["evidence"], premise_refs=step["basis"],
                             **({"reading_marks": marks} if marks else {}))
        edits.append(dict(id=key, prior=prior, result=p.copy(), assessment=qid))
    return edits
