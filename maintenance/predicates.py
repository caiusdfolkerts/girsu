"""Attach the exact written cues of existing actions and administrative roles."""
from .author import RecordBuilder
from .consistency import numbered_lines
from .storage import decisions_for, digest, encode, require
from .validator import local_index


def decisions():
    return decisions_for("predicates", key="line")


def points(obj, ix):
    return {(z["line"], i) for ref in obj.get("evidence", ()) for z in ix[ref]["spans"]
            for i in range(z["token_start"], z["token_end"])}


def repair(record, plan, original):
    doc = record["document"]
    require(digest(original) == doc["source_version"]["sha256"], "changed source")
    words = dict(numbered_lines(original.decode()))
    ix = local_index(record)
    pending = []
    seen = set()
    for step in plan:
        n, i, cue = step["line"], step["offset"], step["cue"]
        require(list(words[n]) == step["words"] and words[n][i] == cue and step["targets"],
                f"line {n}: changed cue")
        role = {"ki": "source", "giri3": "intermediary"}.get(cue)
        if role:
            require(i == 0 and len(words[n]) > 1 and
                    (cue != "ki" or words[n][-1].endswith("-ta")), f"{n}: changed clause")
        elif cue == "mu-kux(DU)":
            q = ix[step["claim"]]
            reason = ix[q["reasoning_ref"]]
            require(i == 0 and len(words[n]) == 1 and q["support"] == "well_supported"
                    and (n, i) in points({"evidence": reason["evidence_refs"]}, ix)
                    and digest(encode([q, reason])) == step["basis"], f"{n}: changed recap assessment")
        elif cue == "zi-ga":
            require(i == 0 and words[n][1:2] == ("u4",) and len(step["targets"]) == len(record["entries"]),
                    f"{n}: changed closing issue")
        else:
            require(cue == "ba-usz2" and i == len(words[n]) - 1 and words[n][0] == "szunigin",
                    f"{n}: changed mortality heading")
        for eid, key, pin in step["targets"]:
            entry, obj = ix[eid], ix[key]
            require(entry in record["entries"] and key not in seen and (n, i) not in points(obj, ix)
                    and any(z["start"] <= n < z["end"] for z in ix[entry["part_id"]]["line_ranges"]),
                    f"{key}: changed scope")
            seen.add(key)
            if role:
                m = ix[obj["ref"]]
                require(obj in entry["participants"] and obj["role"] == role
                        and min(points(m, ix)) == (n, i + 1) and points(m, ix) <= points(obj, ix)
                        and all(source_line == n and j > i for source_line, j in points(obj, ix)),
                        f"{key}: changed role or referent")
            else:
                m = None
                require(obj == entry["action"] and
                        ((cue == "mu-kux(DU)" and obj["type"] == "receipt"
                          and obj["state"] == "referenced" and entry["kind"] == "subtotal"
                          and dict(record_id=key, field="/type") in q["targets"]
                          and n - 8 <= min(source_line for source_line, j in points(entry, ix)) < n)
                         or (cue == "zi-ga" and obj["type"] == "issue"
                          and max(source_line for source_line, j in points(entry, ix)) < n)
                         or (cue == "ba-usz2" and obj["type"] == "other"
                             and obj["native_label"] == cue and (n, i) in points(entry, ix))),
                        f"{key}: changed action")
            require(digest(encode([eid, obj, m])) == pin, f"{key}: changed assessment")
            pending.append((obj, n, i))
    editor = RecordBuilder._for_edit(record, original, namespace="predicate")
    edits = []
    for obj, n, i in pending:
        ref = editor.anchor(n, i, i + 1)
        obj["evidence"].append(ref)
        edits.append(dict(id=obj["id"], evidence=ref, line=n))
    return edits
