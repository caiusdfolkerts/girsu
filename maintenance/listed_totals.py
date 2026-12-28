"""Bind the reviewed written lists even where an amount itself remains lost."""

from .author import RecordBuilder
from .held_recaps import _row
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    pins = decisions_for("listed_totals", key="target", group="steps")
    for sid, (prior, plan) in pins.items():
        require(prior == plan["prior"], f"{sid}: changed list predecessor")
    return pins


def _check(step, owners, index, literals, lines, record):
    keys = [*step["members"], step["target"]]
    require(len(keys) >= 3 and set(keys) <= owners.keys() and step["text"].strip(),
            "missing list or reason")
    host = owners[keys[-1]]
    require(host["kind"] in {"total", "subtotal"} and "membership" not in host
            and all(owners[k]["kind"] == "detail" and owners[k]["part_id"] == host["part_id"]
                    for k in keys[:-1]), "changed part or account layer")
    refs, axis = step["refs"], step["axis"]
    require(refs and len(refs) == len(set(refs)) and set(refs) <= literals.keys()
            and axis in {"capacity", "count"}, "missing written evidence or dimension")
    rows = [_row(k, owners[k], index, refs, axis) for k in keys]
    positions = [row[0] for row in rows]
    require(rows == step["rows"] and positions == sorted(set(positions))
            and all(index[index[k]["subject_ref"]]["type_id"] == step["type"] for k in keys)
            and not any((index[k]["adopted"] or {}).get(name)
                        for k in keys for name in ("standard_ref", "native_standard")),
            "changed source list, standard or commodity")
    context = set(step["context"]) | set(positions)
    words = {n: line_tokens(lines[n - 1]) for n in context if 1 <= n <= len(lines)}
    require(words.keys() == context and all(any(index[k]["spans"][0]["line"] == n
            and literals[k] == " ".join(words[n]) for k in refs) for n in context),
            "missing list or boundary evidence")
    claims = [index[q] for q in step["grounds"] if q in index]
    require(claims and len(claims) == len(set(step["grounds"])) == len(step["grounds"])
            and all(q in record["qualifications"] and q["support"] == "well_supported"
                    and not q.get("alternatives")
                    and set(index[q["reasoning_ref"]]["evidence_refs"]) & set(refs) for q in claims),
            "missing account premise")
    start, end = positions[0], positions[-1]
    mode = step["mode"]
    labels = {row[2] for row in rows}
    if mode == "named":
        require(step["type"] == "barley" and labels == {"atf:sze"} and "sze" in words[start]
                and positions[:-1] == list(range(start, end - 1)) and lines[end - 2].strip() == "@reverse"
                and words[end][-1] == "sila3" and words.get(end + 1, [])[:1] == ["iti"]
                and any(dict(record_id=host["id"], field="/kind") in q["targets"] for q in claims),
                "missing reverse recap or continuous barley list")
    elif mode == "goats":
        require(step["type"] == "goat" and labels == {"atf:masz2-gal"}
                and all(words[n][-1] == "masz2-gal" and any(w.startswith("udu") for w in words[n])
                        for n in positions) and lines[end].strip() == "@reverse"
                and words.get(end + 2) == ["[sza3-b]i-ta"], "missing paired species panel")
    else:
        require(words[end][:1] == ["szunigin"], "missing summary caption")
        if mode == "field":
            require(step["type"] == "barley" and words[end][-2:] == ["sze", "gur"]
                    and words.get(end - 1, [])[-1:] == ["GAN2"] and words.get(end + 1) == ["zi-ga", "a-sza3-ga"]
                    and any({k for k in keys[:-1]} <= {t["record_id"] for t in q["targets"]
                            if t["field"] == "/adopted"} for q in claims), "wrong expenditure panel")
        elif mode == "work":
            scope = index[step["scope"]]
            patch = step["patch"]
            q = index[patch["claim"]]
            require(step["type"] == "personnel" and words.get(start - 1) == ["sza3-bi-ta"]
                    and words.get(end + 1) == ["zi-ga"] and words.get(end + 2, [])[:1] == ["la2-ia3"]
                    and scope["scope_refs"][2:] == [owners[k]["id"] for k in keys[:-1]]
                    and q in claims and index[q["reasoning_ref"]]["text"] == patch["old"]
                    and patch["new"].strip(), "wrong outlay context")
        elif mode == "flour":
            require(step["type"] == "flour"
                    and {label.removesuffix("%5D") for label in labels} in
                        ({"atf:zi3-gu%20saga"}, {"atf:zi3-gu%20du"})
                    and index[keys[-1]]["adopted"] is None
                    and any(words.get(n, [])[:1] == ["szunigin"] for n in (end - 1, end + 1)),
                    "wrong flour grade or missing paired summary")
        else:
            rel = index[step["scope"]]
            require(mode == "bread" and step["type"] == "bread" and rel["native_label"] == "zi-ga lugal"
                    and all(owners[k]["id"] in rel["scope_refs"] for k in keys[:-1])
                    and {label.replace("%3Cdu%3E", "du") for label in labels} in
                        ({"atf:ninda%20du"}, {"atf:ninda%20szu"})
                    and set(rel["evidence"]) <= set(refs), "wrong bread or outlay class")
    require(("patch" in step) == (mode == "work"), "unexpected wording change")
    return host, [q["reasoning_ref"] for q in claims]


def repair(record, plan, original):
    require(digest(encode(record)) == plan["prior"], "changed written list predecessor")
    literals, lines = _witness(record["document"], original)
    index = local_index(record)
    owners = {m["id"]: e for e in record["entries"] for m in e.get("measurements") or ()}
    steps = plan["steps"]
    keys = [k for step in steps for k in [*step["members"], step["target"]]]
    covered = {k for e in record["entries"] if e.get("membership")
               for k in e["membership"]["member_measurement_ids"] or []}
    repeated = {k for z in record["relations"] if z["type"] == "repeated_representation" for k in z["members"]}
    require(steps and len(set(keys)) == len(keys) and not set(keys) & (covered | repeated)
            and not {owners[k]["id"] for k in keys if k in owners} & repeated, "repeated or covered list")
    checks = [_check(step, owners, index, literals, lines, record) for step in steps]
    require(len({e["id"] for e, _ in checks}) == len(steps), "overlapping recap hosts")
    b = RecordBuilder._for_edit(record, original, namespace="listed")
    edits = []
    for step, (host, premises) in zip(steps, checks, strict=True):
        target = step["target"]
        mid = b.new_id("membership")
        host["membership"] = dict(id=mid, target_measurement_ref=target, state="complete",
                                  member_measurement_ids=list(step["members"]))
        targets = [dict(record_id=mid, field=f) for f in ("/state", "/member_measurement_ids")]
        for k in [*step["members"], target]:
            targets.append(dict(record_id=k, field="/adopted" if index[k]["adopted"] else "/expression"))
        marks = [m for q in step["grounds"] for m in index[q].get("reading_marks", [])
                 if m["evidence_ref"] in step["refs"]]
        claim = b.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                          step["text"], list(step["refs"]), premises, **({"reading_marks": marks} if marks else {}))
        edit = dict(id=host["id"], added=[mid, claim, record["qualifications"][-1]["reasoning_ref"]])
        if "patch" in step:
            patch = step["patch"]
            edit["wording"] = index[patch["claim"]]["reasoning_ref"]
            index[edit["wording"]]["text"] = patch["new"]
        edits.append(edit)
    return edits
