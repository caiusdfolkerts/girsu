"""Limit closing overseer captions to the personnel sequences that survive."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("overseer_panels", key="relation")


def _position(ix, obj):
    values = {p["line"] for k in obj["evidence"] for p in ix[k]["spans"]}
    require(len(values) == 1, "changed profile")
    return values.pop()


def _check(record, step, ix, lines, words, prior):
    z = ix[step["relation"]]
    require(digest(encode({k: v for k, v in step.items() if k != "pin"})) == step["pin"]
            and step["prior"] == prior and z["type"] == "unclassified"
            and z["scope_refs"] == step["before"] + step["after"]
            and step["before"] and step["after"]
            and not any(t["record_id"] == z["id"] for q in record["qualifications"]
                        for t in q["targets"]), "changed or competing overseer assignment")
    end = ix[z["subject_id"]]
    who, = end["participants"]
    last = _position(ix, end)
    require(end["kind"] == "group" and who["role"] == "supervisor"
            and z["evidence"] == who["evidence"] == end["evidence"]
            and words[z["evidence"][0]] == z["native_label"] == "ugula " + ix[who["ref"]]["literal"]
            and last == step["grounds"][-1], "changed supervisor caption")
    cuts = step["cuts"]
    require(cuts and all(lines[n - 1].strip() in ("$ rest broken", "$ beginning broken")
                         for n in cuts), "changed loss")
    for group, lo, hi in [(step["before"], 0, min(cuts)), (step["after"], max(cuts), last)]:
        for k in group:
            e = ix[k]
            pos = _position(ix, e)
            require(e in record["entries"] and e["part_id"] == end["part_id"] and e["kind"] == "detail"
                    and any(item["type_id"] == "personnel" for item in e["items"])
                    and lo < pos < hi and pos in step["grounds"], "different personnel row")
    first = ix[step["after"][0]]
    if not step["extension"]:
        start = ix[first["participants"][0]["ref"]]
        require(start["search_form"] == ix[who["ref"]]["search_form"] and start["search_form"]
                and line_tokens(lines[_position(ix, first) - 1])[-1] == "ugula",
                "missing repeated supervisor")
    else:
        require(len(cuts) == 2 and "@reverse" in [source_line.strip() for source_line in lines[cuts[0]:cuts[1] - 1]]
                and all("tug2" in line_tokens(lines[_position(ix, ix[k]) - 1])
                        for k in step["before"] + step["after"]), "changed textile sequence")


def repair(record, plan, original):
    words, lines = _witness(record["document"], original)
    prior = digest(encode(record))
    ix = local_index(record)
    require(plan and len({step["relation"] for step in plan}) == len(plan), "repeated panel")
    for step in plan:
        _check(record, step, ix, lines, words, prior)
    editor = RecordBuilder._for_edit(record, original, namespace="overseer")
    events = []
    for step in plan:
        key = step["relation"]
        z = ix[key]
        z["scope_refs"] = list(step["after"])
        target = dict(record_id=key, field="/scope_refs")
        refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["grounds"]]
        impact = ["meaning", "evidence_dependence", "permitted_use"]
        assessment = editor.qualify([target], "well_supported", impact, step["text"], refs)
        hold = bridge = None
        if step["extension"]:
            extension = {k: v for k, v in z.items() if k != "id"}
            extension.update(subject_id=None, scope_refs=list(step["before"]))
            bridge = editor.add("relations", extension, "rel")
            possible = dict(record_id=bridge, field="/subject_id")
            assignment = dict(target=possible, value=z["subject_id"])
            option = dict(id=editor.new_id("option"), assignments=[assignment])
            hold = editor.qualify([possible], "ambiguous", impact, step["extension"], refs,
                                  null_reason="unresolved",
                                  alternatives=dict(exhaustive=False, options=[option]))
        events.append(dict(id=key, assessment=assessment, hold=hold, bridge=bridge))
    return events
