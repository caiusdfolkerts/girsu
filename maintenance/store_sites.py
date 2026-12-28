"""Resolve a store-site caption separately from the locality within it."""
import re
from copy import deepcopy

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("store_sites", key="line")


def binding(r, step):
    return digest(encode([digest(encode(r)), {k: v for k, v in step.items() if k != "pin"}]))


def _spans(step):
    return [dict(line=n, token_start=a, token_end=b) for n, a, b in step["segments"]]


def _check(r, ix, lines, step):
    require(binding(r, step) == step["pin"] and step["reason"].strip(), "changed store decision")
    spans = _spans(step)
    line = step["line"]
    words = [line_tokens(lines[s["line"] - 1]) for s in spans]
    require(spans and [s["line"] for s in spans] == list(range(line, line + len(spans)))
            and line > 0 and words == step["words"] and all(
                0 <= s["token_start"] < s["token_end"] == len(w)
                for s, w in zip(spans, words)), "changed store clause")
    parts = [" ".join(w[s["token_start"]:]) for s, w in zip(spans, words)]
    literal = "\n".join(parts)
    require(literal == step["literal"] and not re.search(r"[?\[\]<>!]|\bx\b", literal)
            and step["search"] == " ".join(parts).replace("#", "").removesuffix("-ta"),
            "unsupported store reading")
    require(not any(z["line"] == line and z["token_start"] <= spans[0]["token_start"] < z["token_end"]
                    for m in r["mentions"] for ref in m["evidence"] for z in ix[ref]["spans"]),
            "existing store occurrence")
    if step["inner"] is None:
        _riverbank(r, ix, step)
        return
    inner = ix[step["inner"]]
    require(inner in r["mentions"] and inner["kind"] == "place" and inner["search_form"]
            and inner["part_id"] == step["part"] and (len(parts) == 1 or
                len(parts) == 2 and parts[0] == "i3-dub" and spans[-1]["token_start"] == 0),
            "missing local place")
    name = inner["search_form"]
    prefix = "i3-dub gu2 " if step["search"].startswith("i3-dub gu2 i7 ") else "i3-dub "
    tail = " ".join(inner["literal"].split()).replace("#", "")
    require(step["search"] == prefix + name and tail.removesuffix("-ta") == name
            and (name.startswith(("a-sza3 ", "a-sza3-", "i7 ", "e2-duru5")) or "{ki}" in name)
            and all(z["line"] == spans[-1]["line"] and z["token_start"] >= len(prefix.split()) +
                    spans[0]["token_start"] - (len(parts) - 1)
                    and z["token_end"] <= spans[-1]["token_end"]
                    for ref in inner["evidence"] for z in ix[ref]["spans"]), "changed inner locality")
    rows = [[e["id"], p["id"], p["role"]] for e in r["entries"] for p in e.get("places", [])
            if p["ref"] == inner["id"]]
    require(rows == step["rows"] and rows and not any(
        p["ref"] == inner["id"] for e in r["entries"] for p in e.get("participants", [])),
        "changed store applicability")
    for host in {e for e, _, _ in rows}:
        e = ix[host]
        roles = [role for k, _, role in rows if k == host]
        require(e["part_id"] == step["part"] and len(roles) == len(set(roles))
                and set(roles) <= {"origin", "storage_location", "location", "reference_location"}
                and ("origin" in roles) == literal.endswith("-ta")
                and set(roles) - {"reference_location"}
                and not any(item.get("attributes", {}).get("status", {}).get("value") == "atf:i3-dub"
                            for item in e.get("items", [])), "changed origin or stored grain")
    for _, key, _ in rows:
        require(any(z["line"] == spans[-1]["line"] and z["token_end"] == spans[-1]["token_end"]
                    for ref in ix[key]["evidence"] for z in ix[ref]["spans"]),
                "detached place link")


def _riverbank(r, ix, step):
    require(r["document"]["source_id"] == "P204424" and step["literal"] == "ga2-nun gu2 i7-ta"
            and step["line"] == 65 and step["basis"] == ["q14"]
            and step["rows"] == [[e["id"], None, "origin"] for e in r["entries"]]
            and len(r["entries"]) == 48, "changed riverbank account")
    entries, total = r["entries"][:-1], r["entries"][-1]
    rel, q = ix["rel23"], ix["q14"]
    members = [e["measurements"][0]["id"] for e in entries]
    require(rel in r["relations"] and rel["subject_id"] == total["id"]
            and rel["scope_refs"] == [e["id"] for e in entries] and "ev167" in rel["evidence"]
            and ix["ev167"]["spans"] == _spans(step)
            and q["targets"] == [dict(record_id="rel23", field="/scope_refs")]
            and "riverbank-storehouse provenance" in ix[q["reasoning_ref"]]["text"]
            and total["kind"] == "total" and total["membership"]["state"] == "complete"
            and total["membership"]["member_measurement_ids"] == members
            and all(e["kind"] == "detail" for e in entries), "changed grain recap")
    for e in r["entries"]:
        require("places" not in e and e["part_id"] == step["part"] and len(e["measurements"]) == 1
                and ix[e["measurements"][0]["subject_ref"]]["type_id"] == "barley"
                and [p["ref"] for p in e["purposes"]] == ["purpose1"], "changed allotment scope")


def _scope(r, ix, step):
    keys = {step["inner"], *(key for _, key, _ in step["rows"])} - {None}
    hosts = {e for e, _, _ in step["rows"]}
    def relevant(t):
        return t["record_id"] in keys or t["record_id"] in hosts and t["field"].startswith("/places")
    for q in r["qualifications"]:
        if any(relevant(t) for t in q["targets"]):
            require(q["id"] in step["basis"], "unreviewed locality assessment")
        require(not any(relevant(a["target"]) for option in q.get("alternatives", {}).get("options", [])
                        for a in option["assignments"]), "conditional store scope")
    require(all(ix[k] in r["qualifications"] and ix[k]["support"] == "well_supported"
                and "alternatives" not in ix[k] for k in step["basis"]), "disputed store reading")


def _apply(b, ix, step):
    anchor = b.anchors(_spans(step))
    mention = b.mention("place", [anchor], step["part"], step["search"])
    inner = step["inner"]
    targets = [dict(record_id=mention, field=f) for f in ("/kind", "/search_form")]
    refs = [anchor] + (ix[inner]["evidence"] if inner else [])
    moves, added = [], []
    for host, key, role in step["rows"]:
        e = ix[host]
        refs.extend(e["evidence"])
        if key and role != "reference_location":
            p = ix[key]
            moves.append([key, p["evidence"]])
            refs.extend(p["evidence"])
            p.update(ref=mention, evidence=list(dict.fromkeys([anchor, *p["evidence"]])))
            targets.append(dict(record_id=key, field="/ref"))
        if inner and any(p["ref"] == inner and p["role"] == "reference_location"
                         for p in e["places"]):
            continue
        p = b.link(inner or mention, "reference_location" if inner else "origin", [anchor])
        e.setdefault("places", []).append(p)
        added.append([host, p["id"]])
        targets.append(dict(record_id=p["id"], field="/role"))
    marks = []
    for n, words in zip(range(step["line"], step["line"] + len(step["words"])), step["words"]):
        for j, word in enumerate(words):
            if "#" in word and any(k == n and a <= j < z for k, a, z in step["segments"]):
                ref = b.anchor(n, j, j + 1)
                marks.append(dict(condition="damaged", evidence_ref=ref))
                refs.append(ref)
    opts = dict(reading_marks=marks) if marks else {}
    basis = list(dict.fromkeys(ix[k]["reasoning_ref"] for k in step["basis"]))
    q = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                  step["reason"], list(dict.fromkeys(refs)), premise_refs=basis, **opts)
    return dict(id=mention, inner=inner, anchor=anchor, moved=moves, added=added, assessment=q)


def repair(record, plan, original):
    _, lines = _witness(record["document"], original)
    ix = local_index(record)
    require(plan and len(plan) == len({s["line"] for s in plan}) == len({s["inner"] for s in plan}),
            "duplicate store decision")
    for step in plan:
        _check(record, ix, lines, step)
        _scope(record, ix, step)
    changed = deepcopy(record)
    b = RecordBuilder._for_edit(changed, original, namespace="depot")
    ix = local_index(changed)
    events = [_apply(b, ix, step) for step in plan]
    record.update(changed)
    return events
