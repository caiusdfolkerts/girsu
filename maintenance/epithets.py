"""Attach explicit native epithets to their local bearers within the original entry."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("epithets", key="relation")


def _check(record, index, step, literals, lines):
    rel, host, bearer = (index[step[k]] for k in ("relation", "host", "bearer"))
    phrase = rel["native_label"]
    key, name = bearer["id"], bearer["literal"]
    ev, = rel["evidence"]
    span, = index[ev]["spans"]
    n = span["line"]
    words = line_tokens(lines[n - 1])
    require(host in record["entries"] and rel in record["relations"] and bearer in record["mentions"]
            and host["part_id"] == bearer["part_id"] and n == step["line"]
            and rel == dict(id=step["relation"], type="unclassified", native_label=phrase, evidence=[ev],
                            subject_id=host["id"], value=dict(code="unclassified", native_term=phrase))
            and literals[ev] == phrase and words in (phrase.split(), [name, *phrase.split()]),
            "changed epithet or entry")
    previous = n if span["token_start"] else n - 1
    if phrase == "lugal-a-ni":
        previous -= 1
    require(previous > 0 and line_tokens(lines[previous - 1])[0] == name and
            any(s["line"] == previous and s["token_start"] == 0 and s["token_end"] == 1
                for ref in bearer["evidence"] for s in index[ref]["spans"]),
            "changed name or position")
    following = " ".join(line_tokens(lines[n]))
    if phrase in {"nita kal-ga", "nita kal-[ga]"}:
        require(bearer["kind"] == "person" and bearer["search_form"] in {"szul-gi", "{d}szul-gi", "ur-{d}namma"}
                and following in {"lugal uri5{ki}-ma", "lugal uri5{ki}-ma-ke4", "lugal# [uri5{ki}-ma]"}
                and any(z["type"] == "title" and z["subject_id"] == key and
                        any(s["line"] == n + 1 for p in z["evidence"] for s in index[p]["spans"])
                        for z in record["relations"]), "changed royal context")
    else:
        require(bearer["kind"] == "deity" and (phrase, name, following) in {
            ("nin in-dub-ba", "{d}nansze", "nin-a-ni"),
            ("munus sa6-ga", "{d}nin-mar{ki}", "dumu-sag {d}nansze"),
            ("lugal-a-ni", "{d}nanna", "ur-{d}namma")},
            "changed dedication context")
        if phrase == "lugal-a-ni":
            require(line_tokens(lines[n - 2]) == ["dumu-sag", "{d}en-lil2-la2"], "changed parent clause")
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["record_id"] in {rel["id"], key}:
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and target["field"] not in {"/subject_id", "/scope_refs"}, "competing reading")
    return rel, previous, n


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), "changed epithet decision")
    index = local_index(record)
    text, lines = _witness(record["document"], original)
    ready = [_check(record, index, step, text, lines) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace="epithet")
    events = []
    for step, (rel, start, n) in zip(plan, ready, strict=True):
        rel.update(subject_id=step["bearer"], scope_refs=[step["host"]])
        refs = [editor.anchor(j, 0, len(line_tokens(lines[j - 1]))) for j in range(start, n + 2)]
        targets = [dict(record_id=rel["id"], field=path) for path in ("/subject_id", "/scope_refs")]
        q = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                           step["reason"], refs, premise_refs=step["basis"])
        events.append(dict(id=rel["id"], bearer=step["bearer"], prior=step["host"], assessment=q))
    return events
