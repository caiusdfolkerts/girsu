"""Use the office-specific affiliation where a title has a written complement."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("office_affiliations", key="relation")


_FORMS = {
    "sanga": {"uru11{ki}", "uru11{ki}-ta", "ba-gara2", "ba-gara2-ta", "nigin6{ki}-ta",
              "uru11!{ki}", "uru11#[{ki}]", "[uru11{ki}]", "uru11{ki#}", "ba-[gara2]", "uru11{ki#?}"},
    "ugula": {"kikken2", "kikken", "usz-bar", "kisal-luh", "dumu dab5-ba", "kas4"},
    "ensi2": {"szuszin{ki}"},
    "dam-gar3": {"gir2-su{ki}"},
    "sipa": {"e2-mah"},
    "sza13-dub-ba": {"e2-usz-bar", "e2 nam-ha-ni-ta", "gir2-su{ki}"},
    "nu-{gesz}kiri6": {"gir2-su{ki}-ke4-ne", "gir2-su{ki}-ke4-ne-ta"},
    "engar": {"e2 {d}inanna", "e2 {d}nin-mar{ki}", "e2 {d}szul-gi-me"},
}


def binding(record, ix, step):
    keys = [step[k] for k in ("relation", "title", "bearer", "object")]
    claims = [[q, ix[q["reasoning_ref"]]] for q in record["qualifications"]
              if any(t["record_id"] in keys for t in q["targets"])]
    return digest(encode([[ix[k] for k in keys], claims, step["reason"]]))


def _check(record, ix, lines, step):
    key, tid, x, y = (step[k] for k in ("relation", "title", "bearer", "object"))
    edge, title, bearer, target = ix[key], ix[tid], ix[x], ix[y]
    head, n, start = step["head"], step["line"], step["start"]
    phrase = [head, *target["literal"].split()]
    end = start + len(phrase)
    require(binding(record, ix, step) == step["pin"] and step["reason"].strip()
            and edge["type"] in {"unclassified", "nominal_association"}
            and title in record["relations"] and title["type"] == "title"
            and title["subject_id"] == x and title.get("value") and title["value"]["code"]
            and title["value"]["native_term"] in (head, " ".join(phrase))
            and target["literal"] in _FORMS.get(head, set())
            and [r for r in record["relations"] if r.get("subject_id") == x
                 and r.get("object_id") == y] == [edge]
            and bearer in record["mentions"] and target in record["mentions"]
            and bearer["kind"] in {"person", "unnamed_role_holder", "collective"}
            and target["kind"] in {"institution", "place", "collective"}
            and bearer["part_id"] == target["part_id"]
            and set(edge.get("scope_refs", [])) <= {tid} | {r["id"] for r in record["entries"]},
            f"{key}: changed office, affiliation or scope")

    def tokens(obj):
        return {(s["line"], p) for ref in obj["evidence"] for s in ix[ref]["spans"]
                if "character_start" not in s for p in range(s["token_start"], s["token_end"])}

    require(1 <= n <= len(lines) and start >= 0 and list(line_tokens(lines[n - 1]))[start:end] == phrase
            and tokens(target) == {(n, p) for p in range(start + 1, end)}
            and (n, start) in tokens(title)
            and {(n, p) for p in range(start, end)} <= tokens(edge)
            and tokens(bearer) and min(tokens(bearer)) <= (n, start),
            f"{key}: detached office or complement")
    for q in record["qualifications"]:
        for t in q["targets"]:
            if t["record_id"] in (key, tid, x, y):
                require("alternatives" not in q
                        and (t["record_id"] != key or t["field"] not in ("/type", "/native_label"))
                        and (q["support"] == "well_supported" or
                             (t == dict(record_id=x, field="/search_form")
                              and q.get("null_reason") == "not_written")),
                        f"{key}: disputed reading or prior classification")
        for opt in q.get("alternatives", {}).get("options", []):
            require(all(a["value"] not in (x, y, tid, key)
                        and a["target"]["record_id"] not in (x, y, tid, key)
                        for a in opt["assignments"]), f"{key}: alternative endpoint")
    return edge, list(dict.fromkeys([*edge.get("scope_refs", []), tid]))


def repair(record, plan, original):
    ix = local_index(record)
    _, lines = _witness(record["document"], original)
    require(plan and len({s["relation"] for s in plan}) == len(plan), "Empty or repeated affiliation")
    pending = [_check(record, ix, lines, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="office_affiliation")
    edits = []
    for step, (edge, scope) in zip(plan, pending):
        prior = edge.copy()
        targets = [dict(record_id=edge["id"], field="/type")]
        if scope != edge.get("scope_refs"):
            targets.append(dict(record_id=edge["id"], field="/scope_refs"))
        edge.update(type="affiliation", scope_refs=scope)
        edge.pop("native_label", None)
        refs = list(dict.fromkeys(ref for k in ("relation", "title", "bearer", "object")
                                  for ref in ix[step[k]]["evidence"]))
        q = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], refs)
        edits.append(dict(id=edge["id"], prior=prior, result=edge.copy(), assessment=q))
    return edits
