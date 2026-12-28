"""Link an expenditure clause to the day on its own line, leaving the year open."""
from .closing_dates import _attach
from .storage import decisions_for, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("dated_issue", key="entry")


def repair(record, plan, original):
    step, = plan
    literal, _ = _witness(record["document"], original)
    ix = local_index(record)
    date, = record["document"]["dates"]
    entry, rel = ix[step["entry"]], ix[step["scope"]]
    action = entry["action"]
    ref, = entry["evidence"]
    marks = [ix[k] for k in rel["scope_refs"] if ix[k].get("measurements")]
    require(entry in record["entries"] and entry["kind"] == "group"
            and not entry.get("measurements") and "dates" not in entry
            and "closing_" + entry["id"] not in ix and step["reason"].strip()
            and rel in record["relations"] and rel["subject_id"] == entry["id"]
            and rel["native_label"] == "zi-ga" and rel["evidence"] == action["evidence"]
            and action["type"] == "issue" and action["state"] == "source_asserts_completed"
            and [literal[k] for k in action["evidence"]] == ["zi-ga"]
            and literal[ref] == "zi-ga u4 1(u) 6(disz)-kam"
            and ix[ref]["spans"] == [dict(line=step["line"], token_start=0, token_end=4)]
            and ix[action["evidence"][0]]["spans"] == [dict(line=step["line"], token_start=0, token_end=1)],
            "changed or detached dated issue")
    contested = [t for q in record["qualifications"] if q["support"] != "well_supported"
                 for t in q["targets"] if t["record_id"] in {date["id"], entry["id"], action["id"], rel["id"]}]
    require(date["id"] == step["date"] and date["kind"] == "calendar"
            and date["day"] == 16 and date["month_name"] == "GAN2-masz" and date["year_formula"] is None
            and contested == [dict(record_id=date["id"], field="/year_formula")]
            and ref in date["evidence"] and "iti GAN2-masz" in [literal[k] for k in date["evidence"]]
            and len(marks) == step["postings"] > 0
            and all(e["part_id"] == entry["part_id"] and
                    any(d["role"] == "document_date" and d["ref"] == date["id"] and ref in d["evidence"]
                        for d in e.get("dates") or ()) for e in marks),
            "changed calendar scope or disputed day")
    return [_attach(entry, date, step["reason"])]
