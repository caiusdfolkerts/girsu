"""Preserve title words and named custody captions across genuinely open attachments."""
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("caption_values", key="id")


def repair(record, plan, original):
    ix = local_index(record)
    text, _ = _witness(record["document"], original)
    editor = RecordBuilder._for_edit(record, original, namespace="caption_value")
    edits = []
    for step in plan:
        rel, q = ix[step["id"]], ix[step["claim"]]
        reason = ix[q["reasoning_ref"]]
        title = rel["type"] == "title"
        open_field = "/subject_id" if title else "/scope_refs"
        kept = dict(record_id=rel["id"], field=open_field)
        target = dict(record_id=rel["id"], field="/value/code" if title else "/value")
        ev = step["anchor"]
        opts = q["alternatives"]["options"]
        require(rel in record["relations"] and q in record["qualifications"]
                and digest(encode([rel, q, reason])) == step["binding"]
                and q["support"] in ("ambiguous", "unresolved") and len(opts) == 2
                and all([a["target"] for a in opt["assignments"]] == [kept] for opt in opts)
                and len(q["targets"]) == 2 and target in q["targets"] and kept in q["targets"]
                and rel["evidence"] == [ev] and text[ev] == step["words"] == rel["value"]["native_term"]
                and all(target not in other["targets"] for other in record["qualifications"] if other != q),
                "changed local caption or disputed scope")
        if title:
            require(rel["subject_id"] is None and rel["value"]["code"] == "gudu_priest"
                    and text[ev] == "gudu4]" and "ev49" in reason["evidence_refs"]
                    and text["ev49"] == "dumu nimgir#-di#-[de3 gudu4]", "changed supplied priest title")
            claim = editor.qualify([target], "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                                   step["text"], ["ev49", ev],
                                   reading_marks=[dict(condition="restored", evidence_ref="ev49")])
        else:
            require(rel["type"] == rel["value"]["code"] == "unclassified"
                    and ev in reason["evidence_refs"] and text[ev] == rel["native_label"]
                    and text[ev].endswith(" i3-dab5"), "changed native custody caption")
            claim = editor.qualify([target], "well_supported", ["meaning", "permitted_use"],
                                   step["text"], [ev])
        q["targets"].remove(target)
        edits.append(dict(id=rel["id"], claim=claim, target=target, disputed=q["id"]))
    return edits
