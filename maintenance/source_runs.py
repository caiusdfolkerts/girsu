"""Keep competing extents of successive ki ... -ta sources in one local decision."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("source_runs", key="first")


def _choice(editor, targets, options, text, evidence):
    readings = []
    for option in options:
        assignments = [dict(target=t.copy(), value=v) for t, v in zip(targets, option, strict=True)]
        readings.append(dict(id=editor.new_id("option"), assignments=assignments))
    return editor.qualify(targets, "ambiguous", ["meaning", "evidence_dependence", "permitted_use"],
                          text, evidence, null_reason="unresolved" if targets[0]["field"] == "/ref" else None,
                          alternatives=dict(exhaustive=False, options=readings))


def _target(key, field="ref"):
    return dict(record_id=key, field="/" + field)


def _sources(record, ix, links, refs, hosts):
    for k, ref, host in zip(links, refs, hosts, strict=True):
        obj = ix[k]
        require(ix[host] in record["entries"] and obj in ix[host]["participants"]
                and obj["role"] == "source" and obj["ref"] == ref,
                f"{k}: changed source clause")
    require(not any(t["record_id"] in links for q in record["qualifications"] for t in q["targets"]),
            "competing assessment of source scope")


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), "changed source panel or decision")
    step, = plan
    text, lines = _witness(record["document"], original)
    ix = local_index(record)
    editor = RecordBuilder._for_edit(record, original, namespace="run")
    related = {}
    if sid == "P206166":
        links = ["link18", "link19", "link20", "link21", "link22"]
        prior = ["m9", "m9", "m11", "m13", "m14"]
        _sources(record, ix, links + ["link23"], prior + ["m16"],
                 ["entry13", "entry14", "entry15", "entry16", "entry17", "entry17"])
        require([text[k] for k in ("ev93", "ev94", "ev96", "ev92")] ==
                ["a-ra2 1(disz)-kam", "a-ra2 2(disz)-kam", "sze ensi2# adab{ki}", "ki ur-dam-ta"]
                and lines[19].startswith("$ rest broken") and lines[34].startswith("$ blank"),
                "changed occasion or source boundary")
        for key, extra in zip(links[:4], ("ev85", "ev85", "ev87", "ev90"), strict=True):
            ix[key]["evidence"].append(extra)
        options = [prior, ["m11", "m11", "m13", "m14", None]]
    else:
        require(sid == "P204523" and text["ev265"] == "ki du11-ge-du7-ta"
                and text["ev72"].endswith("la2-ia3 su-ga") and lines[27].startswith("@column 2"),
                "changed bread and deficit boundary")
        links = ["link161", "link162"]
        prior = ["m6", "m6"]
        _sources(record, ix, ["link159", "link160"] + links, ["m6"] * 4,
                 ["entry12", "entry13", "entry14", "entry15"])
        options = [prior]
        related = _deficit(editor, ix, step)
    for k in links:
        ix[k]["ref"] = None
    claim = _choice(editor, [_target(k) for k in links], options, step["reason"], step["evidence"])
    return [dict(id=claim, links=links, prior=prior, **related)]


def _deficit(editor, ix, step):
    statement, q, note = ix["rel16"], ix["q63"], ix["reason63"]
    scope = ["entry12", "entry13", "entry14", "entry15"]
    target = _target("rel16", "scope_refs")
    require(statement["evidence"] == ["ev72"] and statement["subject_id"] == "entry12"
            and statement["scope_refs"] == scope and ix["entry14"]["evidence"][0] == "ev72"
            and q["support"] == "well_supported" and q["reasoning_ref"] == note["id"]
            and q["targets"] == [_target("rel16", "value"), target], "changed adjustment")
    statement.update(subject_id="entry14", scope_refs=["entry14"])
    q["targets"] = [_target("rel16", "value"), _target("rel16", "subject_id")]
    note["text"] = step["adjustment"]
    extent = _choice(editor, [target], [[scope], [scope[2:]], [["entry14"]]],
                     step["extent"], step["evidence"])
    first = [_target(f"link{k}") for k in (*range(148, 154), *range(170, 176))]
    opening = editor.qualify(first, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                             step["opening"], step["opening_evidence"])
    return dict(extent=extent, opening=opening, adjustment=q["id"], prior_subject="entry12")
