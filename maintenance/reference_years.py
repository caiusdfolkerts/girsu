"""Represent assessed prior-year captions on postings in undated accounts."""
from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import local_index


def decisions():
    return decisions_for("reference_years", key="entry")


def repair(record, plan, original):
    editor = RecordBuilder._for_edit(record, original, namespace="prior")
    require(len(plan) == 1 and not record["document"]["dates"], "expected undated account")
    step, = plan
    index = local_index(record)
    entry, rel, premise = (index[step[k]] for k in ("entry", "relation", "basis"))
    evidence, = rel["evidence"]
    span, = index[evidence]["spans"]
    row, = entry["evidence"]
    position, = index[row]["spans"]
    require(position == dict(line=step["line"], token_start=0, token_end=span["token_end"])
            and evidence != row and editor.literal([row]) == step["posting"]
            and rel["type"] == "unclassified" and rel["value"].get("native_term") == step["wording"]
            and span["line"] == step["line"] and rel["subject_id"] == entry["id"]
            and rel.get("scope_refs") == [entry["id"]] and "dates" not in entry
            and rel["native_label"] == editor.literal([evidence]) == step["wording"]
            and step["wording"].split()[-1] == "im-ma"
            and premise["support"] == "well_supported" and not premise.get("alternatives")
            and not any(q["support"] != "well_supported" and any(
                t["record_id"] == rel["id"] for t in q["targets"]) for q in record["qualifications"])
            and dict(record_id=rel["id"], field="/scope_refs") in premise["targets"]
            and "prior-year" in index[premise["reasoning_ref"]]["text"].lower(),
            "check prior-year wording, posting and assessment")
    date = editor.add("dates", dict(kind="relative", base_ref=None, relation="before",
                                   offset=dict(unit="year", value="1"), evidence=[evidence]))
    link = editor.link(date, "reference_date", [evidence])
    entry["dates"] = [link]
    targets = [dict(record_id=k, field="/" + field)
               for k, fields in ((date, ("relation", "offset", "base_ref")),
                                 (link["id"], ("ref", "role"))) for field in fields]
    qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                         step["text"], [evidence] + entry["evidence"], premise_refs=[premise["id"]],
                         null_reason="not_written")
    return [dict(id=entry["id"], relation=rel["id"], date=date, link=link["id"], qid=qid)]
