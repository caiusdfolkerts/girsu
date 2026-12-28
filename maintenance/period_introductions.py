"""Bind the written mu of an inflected year clause at a reviewed interval limit."""
import re
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


def decisions():
    return decisions_for("period_introductions", key="id")


def binding(r, step):
    ix = local_index(r)
    d = r["document"]
    period, date = ix[step["period"]], ix[step["id"]]
    return digest(encode([d["source_id"], d["source_version"], period, date,
                          [ix[k] for k in period["evidence"]],
                          {k: v for k, v in step.items() if k != "binding"}]))


def repair(record, plan, original):
    doc = record["document"]
    literals, lines = _witness(doc, original)
    ix = local_index(record)
    ids = {p["id"] for p in plan}
    require(plan and len(ids) == len(plan) and len({p["period"] for p in plan}) == 1,
            "incomplete or duplicated interval")
    period = ix[plan[0]["period"]]
    require(period in doc["dates"] and period["kind"] == "interval", "invalid period")
    start, end = [ix[period[k]] for k in ("start_ref", "end_ref")]
    require(start["id"] != end["id"]
            and period["evidence"] == start["evidence"] + end["evidence"]
            and all(a in doc["dates"] and a["kind"] == "calendar" for a in (start, end)),
            "changed interval evidence")
    if doc["source_id"] == "P135600":
        require(ids == {"date2"} and start["id"] == "date2" and end["id"] == "date3"
                and literals[end["evidence"][-1]] == "mu sza-asz-ru{ki} ba-hul"
                and end["year_formula"] in ("sza-asz-ru{ki} ba-hul", "mu sza-asz-ru{ki} ba-hul"),
                "unexpected independent end designation")
    else:
        require(ids == {start["id"], end["id"]}, "missing inflected bound")
    for q in record["qualifications"]:
        require(not any(a["record_id"] in ids for a in q["targets"])
                and not any(a["target"]["record_id"] in ids for opt in
                            q.get("alternatives", {}).get("options", ()) for a in opt["assignments"]),
                "qualified endpoint")
    for p in plan:
        date, key, n, new = ix[p["id"]], p["anchor"], p["line"], p["new"]
        suffix = "-ta" if date == start else "-sze3"
        words = line_tokens(lines[n - 1])
        require(binding(record, p) == p["binding"] and "occurrence" not in date
                and key == date["evidence"][-1] and ix[key]["spans"] == [
                    dict(line=n, token_start=0, token_end=len(words))]
                and re.match(r"^\s*\d+[A-Za-z'′]*\.", lines[n - 1])
                and words.count("mu") == 1 and words[0] == "mu"
                and re.fullmatch(r"mu [A-Za-z0-9{}-]+(?: [A-Za-z0-9{}-]+)*", new)
                and not re.search(r"(?<!\w)[xn](?!\w)", new)
                and new == "mu " + date["year_formula"] == "mu " + p["prior"]
                and literals[key] == " ".join(words)
                and literals[key] == (new if p["retained"] else new + suffix)
                and literals[key].endswith(suffix), f"{p['id']}: changed year clause")
    for p in plan:
        ix[p["id"]]["year_formula"] = p["new"]
    return [dict(id=p["id"], prior=p["prior"], new=p["new"]) for p in plan]
