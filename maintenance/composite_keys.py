"""Separate reviewed local spellings from the claims sharing their evidence."""
from copy import deepcopy

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("composite_keys", key="claim")


def _target(key, field):
    return dict(record_id=key, field="/" + field)


def _check(record, step, ix, literal, lines):
    q = ix[step["claim"]]
    note = ix[q["reasoning_ref"]]
    rows = step["rows"]
    require(rows and rows[0]["mode"] in {"hold", "voucher"}
            and q in record["qualifications"] and q["support"] == "ambiguous"
            and not {"null_reason", "alternatives", "reading_marks"} & q.keys()
            and not note["premise_refs"]
            and [c for c in record["qualifications"] if c["reasoning_ref"] == note["id"]] == [q]
            and not any(note["id"] in a["premise_refs"] for a in record["reasoning"])
            and all(line_tokens(lines[n - 1]) == text.split() for n, text in step["lines"]),
            "changed composite assessment or witness")
    refs = {k for row in rows for k in row["refs"]}
    require(set(note["evidence_refs"]) <= refs <= literal.keys(), "lost assessment evidence")
    covered = []
    for row in rows:
        mode, k = row["mode"], row["key"]
        obj = ix[k]
        require(row["reason"].strip() and set(obj["evidence"]) <= set(row["refs"]),
                f"{k}: detached reading")
        if mode in {"hold", "retain", "voucher"}:
            require(obj in record["mentions"] and obj["kind"] == "person"
                    and obj["search_form"] == row["value"] and row["value"]
                    and obj["literal"] == row["literal"] == literal[obj["evidence"][0]],
                    f"{k}: changed spelling")
            if mode == "voucher":
                link = ix["link3"]
                require(link in ix["entry1"]["participants"] and link["role"] == "unclassified"
                        and link["ref"] == k and link["native_label"] == "[kiszib?"
                        and [literal[a] for a in link["evidence"]] == ["[kiszib? ur]-{d}nansze"]
                        and ix["link1"]["role"] == "recipient" and ix["link1"]["ref"] != k,
                        "changed documentary reading")
                covered.append(_target("link3", "role"))
            covered.append(_target(k, "search_form"))
        elif mode == "parent":
            require(obj in record["relations"] and obj["type"] == "child_of"
                    and obj["object_id"] == rows[0]["key"]
                    and [literal[a] for a in obj["evidence"]] == ["dumu# lu2-{d}ba-[ba6]"],
                    "changed seal filiation")
            covered.append(_target(k, "type"))
        else:
            require(mode == "caption" and obj in record["entries"]
                    and obj["participants"] == [ix["link18"]]
                    and ix["link18"]["role"] == "associated_person"
                    and ix["link18"]["ref"] == rows[0]["key"]
                    and literal[ix["link18"]["evidence"][0]] == "udu ab#-[ba]-gi-na KU#",
                    "changed sheep caption")
            covered.append(_target(k, "participants"))
    require(len(covered) == len(q["targets"]) and all(t in covered for t in q["targets"])
            and len({t["record_id"] for t in covered}) == len(covered)
            and not any(t in covered for a in record["qualifications"] if a != q for t in a["targets"]),
            "missing, repeated or competing target")


def repair(record, plan, original):
    sid = record["document"]["source_id"]
    require(decisions().get(sid) == (digest(encode(record)), plan), "changed predecessor or decisions")
    step, = plan
    literal, lines = _witness(record["document"], original)
    _check(record, step, local_index(record), literal, lines)
    work = deepcopy(record)
    editor = RecordBuilder._for_edit(work, original, namespace="composite")
    ix = local_index(work)
    prior = ix[step["claim"]]
    note = ix[prior["reasoning_ref"]]
    edits = []
    for i, row in enumerate(step["rows"]):
        k, mode = row["key"], row["mode"]
        refs = row["refs"].copy()
        marks = [dict(evidence_ref=a, condition=b) for a, b in row["marks"]]
        targets = [_target(k, "search_form")]
        support = "ambiguous"
        options = {}
        if mode == "caption":
            support = "well_supported"
            targets = [_target("link18", f) for f in ("ref", "role")]
        elif mode == "parent":
            support = "well_supported"
            targets = [_target(k, "type")]
        elif mode in {"hold", "voucher"}:
            values = [ix[k]["search_form"]]
            ix[k]["search_form"] = None
            if mode == "voucher":
                # A null role cannot carry native_label. Preserve the exact queried
                # marker in its own anchor and the complete line on the original link.
                marker = editor.anchor(11, 0, 1)
                refs.append(marker)
                marks.append(dict(evidence_ref=marker, condition="queried"))
                del ix["link3"]["native_label"]
                ix["link3"]["role"] = None
                targets.insert(0, _target("link3", "role"))
                values.insert(0, "document_party")
            assignments = [dict(target=t.copy(), value=v) for t, v in zip(targets, values, strict=True)]
            opt = dict(id=editor.new_id("opt"), assignments=assignments)
            options.update(null_reason="unresolved", alternatives=dict(exhaustive=False, options=[opt]))
        if marks:
            options["reading_marks"] = marks
        if not i:
            prior.update(targets=targets, **options)
            note.update(text=row["reason"], evidence_refs=refs)
            qid = prior["id"]
        else:
            qid = editor.qualify(targets, support, prior["impact"].copy(), row["reason"], refs, **options)
        edits.append(dict(id=k, mode=mode, assessment=qid, targets=targets))
    editor.refresh()
    record.update(work)
    return edits
