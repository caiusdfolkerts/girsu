"""Restore an exactly witnessed year introduction with two independent controls."""
import re
from collections import defaultdict

from .storage import canonical, decisions_for, digest, require
from .validator import _witness, local_index


def decisions():
    return decisions_for("year_introductions", key="id")


def _check(record, index, text, step, value, literal):
    date = index[step["id"]]
    ev = step["evidence"]
    start = step["token_start"]
    require(date in record["document"]["dates"] and date["kind"] == "calendar"
            and date["year_formula"] == value and "occurrence" not in date
            and ev in date["evidence"] and text[ev] == literal
            and sum(text[k] == literal for k in date["evidence"]) == 1
            and index[ev]["spans"] == [dict(line=step["line"], token_start=start,
                                            token_end=start + len(literal.split()))],
            "year formula lacks the exact written clause")
    require(not any(date["id"] in [d.get(k) for k in ("start_ref", "end_ref")]
                    for d in record["document"]["dates"]), "separate period reference")
    require(not any(t["record_id"] == date["id"] and
                    (t["field"] == "/year_formula" or q["support"] != "well_supported" or "alternatives" in q)
                    for q in record["qualifications"] for t in q["targets"])
            and not any(a["target"]["record_id"] == date["id"] for q in record["qualifications"]
                        for op in q.get("alternatives", {}).get("options", []) for a in op["assignments"]),
            "qualified or alternative year")
    return date


def precedent_checks(plans):
    """Deduplicate attestations, keeping the complete physical occurrence."""
    checks = defaultdict(set)
    for (sid, _), edits in plans.items():
        for step in edits.get("year_introductions", (None, ()))[1]:
            for control in step["controls"]:
                source = control["source_id"]
                require(source != sid, "year requires independent controls")
                checks[source].add((control["hash"], control["id"], control["evidence"],
                                    control["line"], control["token_start"], step["new"]))
    return checks


def check_precedents(sid, checks, versions, witnesses):
    """A later revision of the precedent cannot replace the reading actually used."""
    for version, key, ev, line, pos, value in checks:
        row = versions.get(version)
        require(row and row["source_id"] == sid, f"{sid}: missing year precedent")
        raw = row["record_json"].encode()
        record = canonical(raw)
        require(record["document"]["source_id"] == sid and digest(raw) == version,
                f"{sid}: changed year precedent")
        text, _ = _witness(record["document"], witnesses[sid, row["original_hash"]])
        step = dict(id=key, evidence=ev, line=line, token_start=pos)
        _check(record, local_index(record), text, step, value, value)


def repair(record, plan, original):
    doc = record["document"]
    index = local_index(record)
    text, _ = _witness(doc, original)
    ready = []
    for step in plan:
        old, new = step["prior"], step["new"]
        controls = step["controls"]
        require(new == "mu " + old and not old.startswith("mu ")
                and re.fullmatch(r"[a-zA-Z0-9{}-]+(?: [a-zA-Z0-9{}-]+)*", old)
                and not old.endswith(("-ta", "-sze3"))
                and not re.search(r"(?<!\w)[xn](?!\w)", old)
                and len(controls) == 2 and len({p["source_id"] for p in controls}) == 2
                and all(p["source_id"] != doc["source_id"] and re.fullmatch(r"P[0-9]{6}", p["source_id"])
                        and re.fullmatch(r"[a-f0-9]{64}", p["hash"]) for p in controls),
                "different native wording or missing independent controls")
        ready.append((_check(record, index, text, step, old, new), step))
    require(ready and len({d["id"] for d, _ in ready}) == len(ready), "duplicate year")
    for date, step in ready:
        date["year_formula"] = step["new"]
    return [dict(step) for _, step in ready]
