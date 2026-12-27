"""Rebind reviewed day counts to their local oil or flour provision.

The amendment dispatcher checks the exact precursor digest. In these postings
the day word was also indexed as an additional service. The time reading and
the allocation, including any joint or uncertain beneficiary, stand unchanged.
"""

from functools import cache
from pathlib import Path
from typing import NamedTuple

from .storage import require
from .validator import local_index


class Binding(NamedTuple):
    entry: str
    duration: str
    service: str
    amount: str
    provision: str
    date: str
    commodity: str
    days: str
    line: int
    start: int


@cache
def decisions():
    plans = {}
    path = Path(__file__).with_name("evidence") / "durations.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, version, *keys, line, start = row.split("\t")
        step = Binding(*keys, int(line), int(start))
        prior, plan = plans.setdefault(sid, (version, []))
        require(prior == version and not any(p.entry == step.entry for p in plan),
                f"{sid}/{step.entry}: conflicting duration bindings")
        plan.append(step)
    return plans


def _occurrences(obj, key):
    if isinstance(obj, dict):
        obj = obj.values()
    elif not isinstance(obj, list):
        return int(obj == key)
    return sum(_occurrences(child, key) for child in obj)


def _anchor(index, item):
    refs = item["designation"]
    require(refs and len(refs) == 1 and len(index[refs[0]]["spans"]) == 1,
            f"{item['id']}: expected a single local designation")
    return index[refs[0]]["spans"][0]


def _check(record, index, step):
    key = step.duration
    entry = index[step.entry]
    duration, amount = index[key], index[step.amount]
    service, provision = index[step.service], index[step.provision]
    require({i["id"] for i in entry["items"]} == {step.provision, step.service}
            and {m["id"] for m in entry["measurements"]} == {step.amount, key}
            and duration["function"] == "duration" and duration["subject_ref"] == step.service
            and amount["function"] == "amount" and amount["subject_ref"] == step.provision,
            f"{key}: expected one amount and its duration")
    kinds = {"atf:i3": "oil", "atf:i3-gesz": "oil", "atf:zi3": "flour", "atf:zi3-gu": "flour"}
    require(step.commodity in kinds and provision["type_id"] == kinds[step.commodity]
            and provision["native_term_id"] == step.commodity
            and service.keys() == {"id", "designation", "type_id", "native_term_id"}
            and service["type_id"] == "service" and service["native_term_id"] == step.days
            and _occurrences(record, step.service) == 2,
            f"{key}: changed commodity or dependent service")
    links = [(e["id"], link["role"]) for e in record["entries"]
             for link in e.get("dates") or [] if link["ref"] == step.date]
    dates = [d for d in record["document"]["dates"] if d.get("measurement_ref") == key]
    require(len(dates) == 1 and dates[0]["id"] == step.date and dates[0]["kind"] == "duration"
            and links in ([(step.entry, "duration")], [(step.entry, "service_period")]),
            f"{key}: changed period scope")
    for q in record["qualifications"]:
        for target in q["targets"]:
            ref, field = target["record_id"], target["field"]
            # A disputed oil dimension leaves the provision itself identified.
            if ref == step.amount and field == "/adopted/dimension":
                continue
            if ref in {key, step.amount, step.provision, step.date}:
                require(field != "/subject_ref" and q["support"] == "well_supported",
                        f"{key}: competing assessment")
    word, day = _anchor(index, provision), _anchor(index, service)
    # P131231 has zi3-gu lugal. Three other day counts start the next line.
    gap = 1 if step.commodity == "atf:zi3-gu" else 0
    require((day["line"], day["token_start"]) == (step.line, step.start)
            and ((word["line"] == step.line and word["token_end"] + gap == step.start)
                 or (word["line"] + 1 == step.line and step.start == 0)),
            f"{key}: changed local day clause")
    terms = duration["expression"]["terms"]
    require(len(terms) == 1 and terms[0]["unit"] == "u4"
            and (duration["adopted"] or {}).get("dimension") == "time"
            and duration["adopted"]["components"] == {"u4": terms[0]["number"]}
            and any(span["line"] == step.line
                    and span["token_start"] <= step.start + 1 < span["token_end"]
                    for ref in terms[0]["evidence"] for span in index[ref]["spans"])
            and all(span["line"] == word["line"] and span["token_end"] <= word["token_start"]
                    for term in amount["expression"]["terms"] for ref in term["evidence"]
                    for span in index[ref]["spans"]),
            f"{key}: changed amount or day evidence")


def repair(record, plan):
    index = local_index(record)
    for step in plan:
        _check(record, index, step)
    edits = []
    for step in plan:
        duration, service = index[step.duration], index[step.service]
        # Keep the precise day phrase when the measurement cited a broader line.
        anchor = service["designation"][0]
        if anchor not in duration["evidence"] + duration["expression"]["terms"][0]["evidence"]:
            duration["evidence"].append(anchor)
        duration["subject_ref"] = step.provision
        index[step.entry]["items"].remove(service)
        edits.append(dict(id=step.duration, prior=step.service, result=step.provision,
                          amount=step.amount, evidence=anchor))
    return edits
