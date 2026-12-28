"""Separate reviewed directional and collective endings from local place keys."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, conservative_search_form, line_tokens, local_index


def decisions():
    return decisions_for("place_phrases", key="id")


def _boundary(record, ix, step, evidence, lines):
    key, old, new = step["id"], step["prior"], step["new"]
    mention = ix[key]
    refs = mention["evidence"]
    literal = mention["literal"]
    stem, _, ending = old.rpartition("-")
    require(mention in record["mentions"] and mention["kind"] == "place"
            and literal == step["literal"] == "\n".join(evidence[k] for k in refs)
            and conservative_search_form(literal) == mention["search_form"] == old
            and new == stem and new and ending in {"ta", "sze3", "me"}
            and old != "tul2-ta" and not new.endswith(("-sze3", "-ta")),
            f"{key}: changed place or proposed segmentation")
    context = {int(n): text for n, text in step["context"].items()}
    require(all(0 < n <= len(lines) and line_tokens(lines[n - 1]) == text
                for n, text in context.items()) and context and step["basis"].strip(),
            f"{key}: changed physical clause")
    for q in record["qualifications"]:
        if any(t["record_id"] == key and t["field"] in {"/search_form", "/kind"} for t in q["targets"]):
            require(q["support"] == "well_supported" and "alternatives" not in q,
                    f"{key}: disputed place")
        require(not any(a["target"]["record_id"] == key for option in
                        q.get("alternatives", {}).get("options", []) for a in option["assignments"]),
                f"{key}: competing reading")
    links = [p for e in record["entries"] for field in ("places", "participants")
             for p in (e.get(field) or []) if p["ref"] == key]
    name = step["kind"]
    related = ix[step["related"]]
    if name == "collective":
        party = ix[related["subject_id"]]
        phrase = conservative_search_form(party["literal"])
        require(ending == "me" and party["kind"] == "collective"
                and phrase in ("elam " + old, "elam lu2 " + old)
                and related in record["relations"] and related.get("object_id") == key
                and related["type"] in {"affiliation", "unclassified"},
                f"{key}: no collective caption")
    elif name == "royal":
        require(ending == "sze3" and related in record["relations"]
                and related.get("native_label") == "lugal " + old and related.get("object_id") == key
                and ix[step["parallel"]]["search_form"] == new == "uri5{ki}",
                f"{key}: changed place in the royal designation")
    elif name == "store":
        require(ending == "ta" and related["kind"] == "institution"
                and related["literal"] == "i3-dub " + literal and related["search_form"] == "i3-dub " + new
                and any(p["role"] == "source" and p["ref"] == related["id"]
                        for e in record["entries"] for p in e.get("participants") or []),
                f"{key}: changed field in storehouse phrase")
    elif name == "workforce":
        require(ending == "sze3" and related in links and related["role"] == "reference_location"
                and ["erin2", old] in context.values() and len(step["additional"]) == 2
                and all(conservative_search_form(evidence[k]) == new + "-ka-bi" for k in step["additional"]),
                f"{key}: changed workforce caption")
    elif name == "boundary":
        require(related in links and related["role"] == "reference_location"
                and ending in {"ta", "sze3"} and len(context) > 1
                and any("i7" in " ".join(words) for words in context.values())
                and {conservative_search_form(words[-1]).rsplit("-", 1)[-1]
                     for words in context.values()} == {"ta", "sze3"},
                f"{key}: missing land boundary")
    else:
        same = set(refs) <= set(related["evidence"]) or any(
            literal.replace("\n", " ") in evidence[ref].replace("\n", " ") for ref in related["evidence"])
        require(name == "direction" and related in links and same
                and (ending, related["role"]) in {("sze3", "destination"), ("ta", "origin"), ("ta", "source")},
                f"{key}: changed place attachment")
    cited = list(dict.fromkeys([*refs, *related["evidence"], *step["additional"]]))
    require(set(context) == {s["line"] for k in cited for s in ix[k]["spans"]},
            f"{key}: unattested comparison")
    if "claim" in step:
        claim = ix[step["claim"]]
        reason = ix[claim["reasoning_ref"]]
        require(claim["targets"] == [dict(record_id=key, field="/search_form")]
                and reason["text"] == step["previous"] and reason["evidence_refs"] == refs
                and len(step["additional"]) == 2 and all(evidence[k] == new for k in step["additional"])
                and sum(q["reasoning_ref"] == reason["id"] for q in record["qualifications"]) == 1,
                f"{key}: changed spelling assessment")
    return mention, cited


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["id"] for s in plan}), "missing or repeated place")
    ready = [_boundary(record, ix, step, text, lines) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="placephrase")
    edits = []
    for (mention, refs), step in zip(ready, plan, strict=True):
        mention["search_form"] = step["new"]
        if "claim" in step:
            claim = step["claim"]
            ix[ix[claim]["reasoning_ref"]].update(text=step["basis"], evidence_refs=refs)
        else:
            claim = editor.qualify([dict(record_id=mention["id"], field="/search_form")],
                                   "well_supported", ["meaning", "evidence_dependence"], step["basis"], refs)
        edits.append(dict(id=mention["id"], prior=step["prior"], new=step["new"], assessment=claim))
    return edits
