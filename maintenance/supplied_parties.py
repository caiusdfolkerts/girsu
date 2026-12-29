"""Expose editorial dependence of attested occupational and collective participant links."""

from .author import RecordBuilder
from .registry import comparison_witnesses as _sources
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index, source_lines


def decisions():
    return decisions_for("supplied_parties", key="id")


def _pin(record, ix, step):
    people = {a["mention"] for a in step["actors"]}
    entries = [e for e in record["entries"]
               if any(p["ref"] in people for p in (e.get("participants") or []))]
    named = [ix[k] for k in sorted(people)]
    hosts = [ix[k] for k in step.get("items", [])]
    links = [p for e in entries for p in (e.get("participants") or []) if p["ref"] in people]
    keys = {o["id"] for o in named + hosts + entries + links}
    claims = [q for q in record["qualifications"] if any(t["record_id"] in keys for t in q["targets"])]
    refs = [ix[k] for obj in named + hosts + entries + links
            for k in (obj.get("designation") or obj["evidence"])]
    return digest(encode([record["document"]["source_version"], named, entries, refs,
                          claims, [ix[q["reasoning_ref"]] for q in claims],
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(record, ix, literal, lines, step):
    require(step["actors"] and step["text"].strip() and step["pin"] == _pin(record, ix, step),
            "changed supplied party or context")
    targets, refs, marks, owners = [], [], [], set()
    for a in step["actors"]:
        key, n = a["mention"], a["line"]
        m = ix[key]
        ev, = m["evidence"]
        span, = ix[ev]["spans"]
        words = line_tokens(lines[n - 1])
        require(m in record["mentions"] and span["line"] == n
                and m["kind"] == a["kind"] in {"unnamed_role_holder", "collective"}
                and m["literal"] == literal[ev] == a["literal"] and n in step["lines"]
                and a["links"] and a["marks"], "changed participant reading")
        targets.append(dict(record_id=key, field="/kind"))
        refs.append(ev)
        overlap = False
        for start, stop, phrase, condition in a["marks"]:
            marker = {"restored": "[", "damaged": "#", "editorial_correction": "<"}
            require(0 <= start < stop <= len(words) and " ".join(words[start:stop]) == phrase
                    and condition in marker and marker[condition] in phrase, "changed editorial mark")
            if condition == "restored" and start < span["token_end"] and span["token_start"] < stop:
                overlap = True
            marks.append((n, start, stop, condition))
        require(overlap, "no supplied actor wording")
        require(a["links"] == [[e["id"], p["id"], p["role"]] for e in record["entries"]
                             for p in (e.get("participants") or []) if p["ref"] == key],
                "changed local participant scope")
        for host, link, role in a["links"]:
            e, p = ix[host], ix[link]
            require(e in record["entries"] and p in e["participants"]
                    and p["ref"] == key and p["role"] == role
                    and role in {"associated_person", "beneficiary", "unclassified", "custodian"}
                    and any(s["line"] == n for k in p["evidence"] for s in ix[k]["spans"]),
                    "changed party or posting")
            owners.add(host)
            refs.extend(p["evidence"])
            targets.append(dict(record_id=link, field="/ref"))
            # A surviving taking predicate can have an independent, assessed role.
            if role != "custodian":
                targets.append(dict(record_id=link, field="/role"))
            else:
                require("i3-dab5" in words and any(q["support"] == "well_supported"
                        and dict(record_id=link, field="/role") in q["targets"]
                        for q in record["qualifications"]), "changed taking assessment")
    for item in step.get("items", []):
        obj = ix[item]
        require(obj["type_id"] == "personnel" and any(obj in (ix[e].get("items") or []) for e in owners)
                and any(s["line"] in {a["line"] for a in step["actors"]}
                        for k in obj["designation"] for s in ix[k]["spans"]), "changed personnel category")
        refs.extend(obj["designation"])
        targets.append(dict(record_id=item, field="/type_id"))
    for q in record["qualifications"]:
        for t in q["targets"]:
            if t in targets:
                require(t["field"] == "/kind" and q["support"] == "well_supported"
                        and "alternatives" not in q and "evidence_dependence" not in q["impact"],
                        "competing or previously qualified party")
            require(t["field"] != "/participants" or t["record_id"] not in owners,
                    "assessed posting participants")
    require(all(line_tokens(lines[n - 1]) for n in step["lines"]), "missing local counterpart")
    peers = []
    for sid, version, readings in step.get("peers", []):
        raw = _sources()[sid, version["sha256"]]
        other = source_lines(raw)
        require(sid != record["document"]["source_id"] and readings
                and version == dict(sha256=digest(raw), bytes=len(raw), encoding="utf-8")
                and all(line_tokens(other[k - 1]) == words and words for k, words in readings),
                "changed comparison source")
        peers.append((sid, version, [dict(line=k, token_start=0, token_end=len(words))
                                    for k, words in readings], raw))
    return targets, refs, marks, peers


def repair(record, plan, original):
    literal, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({step["id"] for step in plan}), "empty or duplicate party review")
    checked = [_check(record, ix, literal, lines, step) for step in plan]
    slots = [(t["record_id"], t["field"]) for targets, *_ in checked for t in targets]
    require(len(slots) == len(set(slots)), "overlapping participant targets")
    editor = RecordBuilder._for_edit(record, original, namespace="supply")
    events = []
    for step, (targets, refs, marks, peers) in zip(plan, checked, strict=True):
        reads = [dict(evidence_ref=editor.anchor(n, a, b), condition=condition)
                 for n, a, b, condition in dict.fromkeys(marks)]
        refs.extend(m["evidence_ref"] for m in reads)
        refs.extend(editor.anchor(n, 0, len(line_tokens(lines[n - 1]))) for n in step["lines"])
        comparisons = [editor.supporting_anchor(sid, version, spans, original=raw)
                       for sid, version, spans, raw in peers]
        key = editor.qualify(targets, "well_supported", ["evidence_dependence", "permitted_use"],
                             step["text"], list(dict.fromkeys(refs)), reading_marks=reads,
                             supporting_evidence_refs=comparisons or None)
        events.append(dict(id=step["id"], assessment=key, targets=targets, comparisons=comparisons))
    return events
