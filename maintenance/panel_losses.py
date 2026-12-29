"""Preserve local roster captions while withholding their lost connections."""

from copy import deepcopy
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("panel_losses", key="key")


def _position(ix, obj):
    points = {p["line"] for ref in obj["evidence"] for p in ix[ref]["spans"]}
    require(len(points) == 1, "expected one caption line")
    return points.pop()


def _grain(ix, step, editor):
    opening, worker = (ix[step[k]] for k in ("key", "candidate"))
    cue, caption = (ix[key] for key, _ in step["scopes"])
    postings = step["postings"]
    n = step["loss"]
    require(opening["kind"] == worker["kind"] == "group"
            and opening["part_id"] == worker["part_id"]
            and [_position(ix, ix[k]) for k in postings] == [n - 2, n - 1, n + 1]
            and all(ix[k]["items"][0]["type_id"] == "barley" for k in postings)
            and worker["items"][0]["type_id"] == "personnel", "changed panel sequence")
    for obj, line, label, scope in (
        (opening, n - 2, cue, postings[:2]), (worker, n + 2, caption, postings[2:]),
    ):
        require(_position(ix, obj) == line and label["evidence"] == obj["evidence"]
                and label["type"] == "unclassified" and label["subject_id"] == obj["id"]
                and label["scope_refs"] == postings + [obj["id"]]
                and [label["id"], scope + [obj["id"]]] in step["scopes"],
                "changed grain association")
        label["scope_refs"] = scope + [obj["id"]]
    require("sza3" in cue["native_label"] and "dumu-gu4-gur" in caption["native_label"],
            "changed worker or opening")
    bridge = dict(type="unclassified", subject_id=opening["id"], object_id=None,
                  evidence=cue["evidence"], native_label=cue["native_label"])
    return None, bridge, "/object_id"


def _land(ix, step, editor, words):
    host = ix[step["key"]]
    n = step["loss"]
    place = ix[step["place"]]
    people = [ix[k] for k in step["people"]]
    start = n + (2 if step["house"] else 1)
    require(host["kind"] == "detail" and _position(ix, host) == n - 1
            and host["items"][0]["type_id"] == "land"
            and host["measurements"][0]["adopted"]["components"] == {"esze3": "1"}
            and host["participants"] == people and host["places"] == [place]
            and place["role"] == "reference_location" and people[0]["role"] == "beneficiary"
            and ix[place["ref"]]["literal"].startswith("a-sza3")
            and ix[people[0]["ref"]]["literal"] == "ur-AN-[...]"
            and [_position(ix, mention) for mention in [place, *people]] == list(range(start, start + 1 + len(people)))
            and len(people) == 1 + bool(step["house"]), "changed allotment fragment")
    refs = [ev for link in [place, *people] for ev in link["evidence"]]
    action = dict(id=editor.new_id("action"), type="reference", state="stated", evidence=refs)
    detail = editor.add("entries", dict(kind="detail", evidence=refs, part_id=host["part_id"],
                                        action=action, places=host.pop("places"),
                                        participants=host.pop("participants")), "entry")
    if step["house"]:
        house = ix[step["house"]]
        require(house["subject_id"] == host["id"] and house["type"] == "unclassified"
                and house["evidence"] == people[1]["evidence"]
                and people[1]["role"] == "unclassified", "changed house")
        house["subject_id"] = detail
    # The surviving caption is a reference in its own right. Its measured
    # subject is lost, and a previous amount is not a candidate by proximity.
    pair = place["evidence"] + people[0]["evidence"]
    label = "\n".join(words[k] for k in pair)
    bridge = dict(type="unclassified", subject_id=None, evidence=pair, scope_refs=[detail],
                  native_label=label, value=dict(code="unclassified", native_term=label))
    return detail, bridge, "/subject_id"


def repair(record, plan, original):
    words, lines = _witness(record["document"], original)
    prior = digest(encode(record))
    require(plan and len({step["key"] for step in plan}) == len(plan), "repeated decision")
    draft = deepcopy(record)
    ix = local_index(draft)
    editor = RecordBuilder._for_edit(draft, original, namespace="loss")
    events = []
    for step in plan:
        require(prior == step["prior"] and step["mode"] in ("grain", "land")
                and digest(encode({k: v for k, v in step.items() if k != "pin"})) == step["pin"]
                and lines[step["loss"] - 1].strip() == step["marker"]
                and any(term in step["marker"] for term in ("lines broken", "lines lost")),
                "changed panel loss decision or source")
        if step["mode"] == "grain":
            detail, bridge, field = _grain(ix, step, editor)
        else:
            detail, bridge, field = _land(ix, step, editor, words)
        link = editor.add("relations", bridge, "rel")
        target = dict(record_id=link, field=field)
        opts = {}
        if step["mode"] == "grain":
            assignment = dict(target=target, value=step["candidate"])
            option = dict(id=editor.new_id("option"), assignments=[assignment])
            opts["alternatives"] = dict(exhaustive=False, options=[option])
        for change in step["changes"]:
            note = ix[change["id"]]
            require(note in draft["reasoning"] and note["evidence_refs"] == change["prior"]
                    and change["refs"] and all(k in words for k in change["refs"])
                    and change["text"].strip(), "changed assessment")
            note.update(text=change["text"], evidence_refs=list(change["refs"]))
        refs = [editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["grounds"]]
        claim = editor.qualify([target], "ambiguous" if opts else "unresolved",
                               ["meaning", "evidence_dependence", "permitted_use"],
                               step["text"], refs, null_reason="unresolved", **opts)
        events.append(dict(id=step["key"], detail=detail, link=link, claim=claim))
    record.update(draft)
    return events
