"""Preserve separately written names in reviewed account and documentary clauses."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("repeated_parties", key="line")


# The accepted body contexts, with the position and role of the repeated word.
# The separate pinned plans also verify the earlier lexical and local attachment evidence.
CAPTIONS = {
    "mu": (1, "unclassified", None),
    "kiszib3": (2, "document_party", None),
    "staff": (3, "supervisor", (2, "overseer")),
    "closing": (3, "associated_person", (4, "administrator")),
    "boatman": (4, "associated_person", (5, "unclassified")),
    "roll": (-1, "associated_person", None),
    "grain": (-1, "associated_person", None),
    "confirmation": (4, "associated_person", None),
    "cult": (2, "associated_person", None),
}


def binding(r, step):
    ix = local_index(r)
    e = ix[step["entry"]]
    keys = [step["person"], step["cue"], *sorted(step["basis"])]
    keys.extend(step[k] for k in ("relation", "link", "claim", "title") if k in step)
    claims = [[q, ix[q["reasoning_ref"]]] for q in r["qualifications"]
              if any(t["record_id"] in keys or (t["record_id"] == e["id"] and t["field"] == "/participants")
                     for t in q["targets"])]
    return digest(encode([r["document"]["source_version"], [ix[k] for k in keys], claims,
                          e["part_id"], e["kind"], e.get("participants"),
                          {k: v for k, v in step.items() if k != "pin"}]))


def _check(r, ix, text, lines, s):
    n, cue, mode = s["line"], s["cue"], s["mode"]
    e, p = ix[s["entry"]], ix[s["person"]]
    name = p["literal"]
    row = line_tokens(lines[n - 1])
    require(n > 0 and row == s["words"] and s["pin"] == binding(r, s)
            and e in r["entries"] and p in r["mentions"] and p["kind"] == "person"
            and p["part_id"] == e["part_id"] and p["search_form"] == name == s["name"]
            and len(p["evidence"]) == 1 and text[p["evidence"][0]] == name
            and all(text[k] == v for k, v in s["basis"].items()), "changed local name or reading")
    sp, = ix[cue]["spans"]
    old, = ix[p["evidence"][0]]["spans"]
    require(sp["line"] == n and "character_start" not in sp and (old["line"] == n if mode == "supervision" else old["line"] != n)
            and any(t["id"] == e["part_id"] and t["kind"] in {"tablet", "envelope"}
                    for t in r["document"]["parts"]), "changed body context")
    rel = ix.get(s.get("relation"))
    if rel:
        require(rel in r["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] == e["id"] and cue in rel["evidence"]
                and text[cue] in rel["value"]["native_term"].splitlines(), "changed caption scope")
    else:
        require(cue in e["evidence"] and mode in {"kiszib3", "staff", "supervision"},
                "missing local posting")
    protected = {p["id"], s.get("relation"), s.get("link"), s.get("title")}
    for q in r["qualifications"]:
        for t in q["targets"]:
            if t["record_id"] in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "disputed name or attachment")
            if (t["record_id"], t["field"]) == (e["id"], "/participants"):
                require(q["support"] == "well_supported" and "alternatives" not in q
                        and mode in {"boatman", "confirmation"} and
                        ("lu2-Ninshubur ma2-lah5" if mode == "boatman" else "of Ur-mes wording")
                        in ix[q["reasoning_ref"]]["text"], "contested roster")
    if mode == "supervision":
        title, link, q = (ix[s[k]] for k in ("title", "link", "claim"))
        note = ix[q["reasoning_ref"]]
        require(len(row) == 4 and row[1] in ("gurusz", "gurusz#") and row[2:] == ["ugula", name]
                and old == dict(line=n, token_start=3, token_end=4),
                "changed supervision wording")
        require(link in e["participants"] and link["role"] == "unclassified"
                and link["ref"] == p["id"] and text[link["evidence"][0]] == link["native_label"] == "ugula " + name
                and title in r["relations"] and title["type"] == "title" and title["subject_id"] == p["id"]
                and title["value"] == dict(code="overseer", native_term="ugula")
                and q["support"] == "well_supported" and "alternatives" not in q
                and q["targets"] == [dict(record_id=title["id"], field="/value/code")]
                and note["evidence_refs"] == [cue] and "supervising person over the counted personnel" in note["text"],
                "changed title or prior assessment")
        return
    require(mode in CAPTIONS and s["reason"].strip(), "unreviewed party context")
    j = CAPTIONS[mode][0] % len(row)
    require(sp["token_start"] <= j < sp["token_end"] and not any(
            z["line"] == n and z["token_start"] <= j < z["token_end"]
            for m in r["mentions"] for key in m["evidence"] for z in ix[key]["spans"]),
            "existing or detached occurrence")
    if mode == "mu":
        require(row == ["mu", name + "-sze3"] and line_tokens(lines[n])[0] == "kiszib3"
                and any(z["ref"] == p["id"] and z["role"] in {"recipient", "referenced_document_party"}
                        for z in e["participants"]), "changed mu clause")
    elif mode == "kiszib3":
        require(row == ["1(asz)", "kiszib3", name] and any(z["role"] == "source" for z in e["participants"])
                and ["kiszib3", name] == line_tokens(lines[old["line"] - 1]),
                "changed attribution")
    else:
        require(row[j] == name + ("-ka" if mode == "grain" and row[0] == "sze-bi" else "")
                and ((mode == "staff" and row[1:3] == ["gurusz#", "ugula#"])
                     or (mode == "closing" and row == ["dub-sar", "zi3-da-me", "u3", name, "szabra"])
                     or (mode == "boatman" and row[3:6] == ["geme2", name, "ma2-lah5"])
                     or (mode == "roll" and e["kind"] == "total" and row[-2] == "gurusz")
                     or (mode == "grain" and row[:-1] in (["sze-bi"], ["sze", "szuku-ra"]))
                     or (mode == "confirmation" and row == ["dam", "dumu", "u3", "geme2", name])
                     or (mode == "cult" and row[1] in {"ki-a-nag", "nin-dingir"})), "changed party frame")


def repair(record, plan, original):
    ix = local_index(record)
    text, lines = _witness(record["document"], original)
    require(plan and len(plan) == len({s["line"] for s in plan}), "empty or duplicate party decisions")
    for s in plan:
        _check(record, ix, text, lines, s)
    b = RecordBuilder._for_edit(record, original, namespace="bodyparty")
    edits = []
    for s in plan:
        e, p = ix[s["entry"]], ix[s["person"]]
        n, mode, cue = s["line"], s["mode"], s["cue"]
        if mode == "supervision":
            link = ix[s["link"]]
            prior = link.copy()
            del link["native_label"]
            link["role"] = "supervisor"
            ix[s["claim"]]["targets"].append(dict(record_id=link["id"], field="/role"))
            edits.append(dict(id=link["id"], prior=prior, line=n))
            continue
        row = s["words"]
        pos, role, title = CAPTIONS[mode]
        j = pos % len(row)
        name = s["name"]
        anchor = b.anchor(n, j, j + 1)
        mid = b.mention("person", [anchor], e["part_id"], name)
        extra = dict(native_label=text[cue]) if mode == "mu" else {}
        link = b.link(mid, role, [cue], **extra)
        e.setdefault("participants", []).append(link)
        refs = [cue, anchor, *p["evidence"], *sorted(s["basis"])]
        targets = [dict(record_id=k, field=f) for k, f in
                   [(mid, "/kind"), (mid, "/search_form"), (link["id"], "/ref"), (link["id"], "/role")]]
        rid = None
        marks = {}
        if title:
            i, code = title
            word = b.anchor(n, i, i + 1)
            refs.append(word)
            rid = b.add("relations", dict(subject_id=mid, type="title", evidence=[word],
                        value=dict(code=code, native_term=row[i])), "rel")
            targets.extend(dict(record_id=rid, field=f) for f in ("/subject_id", "/value"))
            if mode == "staff":
                marks = dict(reading_marks=[dict(condition="damaged", evidence_ref=word)])
        if mode == "kiszib3":
            mark = b.anchor(n, 1, 3)
            refs.append(mark)
            rid = b.add("relations", dict(subject_id=mid, type="unclassified", native_label="kiszib3",
                        scope_refs=[e["id"]], evidence=[mark],
                        value=dict(code="unclassified", native_term="kiszib3 " + name)), "rel")
            targets.extend(dict(record_id=rid, field=f) for f in ("/subject_id", "/scope_refs"))
        q = b.qualify(targets, "well_supported", ["meaning", "permitted_use", "evidence_dependence"],
                      s["reason"], list(dict.fromkeys(refs)), **marks)
        edits.append(dict(id=mid, link=link["id"], relation=rid, assessment=q, line=n))
    return edits
