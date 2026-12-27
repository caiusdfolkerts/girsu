"""Rebind reviewed day counts to their local provisions.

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
    amounts: tuple[str, ...]
    provisions: tuple[str, ...]
    date: str
    commodities: tuple[str, ...]
    days: str
    line: int
    start: int

    @property
    def subject(self):
        return self.provisions[0] if len(self.provisions) == 1 else self.entry


@cache
def decisions():
    plans = {}
    path = Path(__file__).with_name("evidence") / "durations.tsv"
    for row in path.read_text(encoding="utf-8").splitlines():
        sid, version, *keys, line, start = row.split("\t")
        entry, duration, service, amounts, items, date, words, days = keys
        step = Binding(entry, duration, service, tuple(amounts.split(",")), tuple(items.split(",")),
                       date, tuple(words.split(",")), days, int(line), int(start))
        n = len(step.amounts)
        require(n == len(set(step.amounts)) == len(step.provisions) == len(set(step.provisions))
                == len(step.commodities), f"{sid}/{step.entry}: conflicting provision lists")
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
    duration, service = index[key], index[step.service]
    require({i["id"] for i in entry["items"]} == {*step.provisions, step.service}
            and {m["id"] for m in entry["measurements"]} == {*step.amounts, key}
            and duration["function"] == "duration" and duration["subject_ref"] == step.service,
            f"{key}: changed provision contents")
    require(service.keys() == {"id", "designation", "type_id", "native_term_id"}
            and service["type_id"] == "service" and service["native_term_id"] == step.days
            and _occurrences(record, step.service) == 2,
            f"{key}: changed or dependent service")
    if step.subject == step.entry:
        require(entry["kind"] == "detail" and "group_members" not in entry
                and "allocation_basis" not in entry and "membership" not in entry,
                f"{key}: expected one ungrouped provision posting")
    links = [(e["id"], link["role"]) for e in record["entries"]
             for link in e.get("dates") or [] if link["ref"] == step.date]
    dates = [d for d in record["document"]["dates"] if d.get("measurement_ref") == key]
    require(len(dates) == 1 and dates[0]["id"] == step.date and dates[0]["kind"] == "duration"
            and links in ([(step.entry, "duration")], [(step.entry, "service_period")]),
            f"{key}: changed period scope")
    for q in record["qualifications"]:
        for target in q["targets"]:
            ref, field = target["record_id"], target["field"]
            # A disputed amount or oil dimension leaves the provision itself identified.
            if ref in step.amounts and field in {"/adopted", "/adopted/dimension"}:
                continue
            if ref == step.entry and field == "/kind" and step.subject == step.entry:
                raise ValueError(f"{key}: assessed entry kind")
            if ref in {key, step.date, *step.amounts, *step.provisions}:
                require(field != "/subject_ref" and q["support"] == "well_supported",
                        f"{key}: competing assessment")
    kinds = {"atf:i3": "oil", "atf:i3-gesz": "oil", "atf:zi3": "flour", "atf:zi3-gu": "flour",
             "atf:dabin": "flour", "atf:kasz": "beer", "atf:ninda": "bread"}
    previous = None
    for mid, pid, native in zip(step.amounts, step.provisions, step.commodities):
        provision, amount = index[pid], index[mid]
        require(native in kinds and provision["type_id"] == kinds[native]
                and provision["native_term_id"] == native and amount["function"] == "amount"
                and amount["subject_ref"] == pid, f"{key}: changed commodity or amount")
        word = _anchor(index, provision)
        require(all(span["line"] == word["line"] and span["token_end"] <= word["token_start"]
                    for term in amount["expression"]["terms"] for ref in term["evidence"]
                    for span in index[ref]["spans"]), f"{key}: changed amount evidence")
        if previous:
            require((word["line"] == previous["line"] and word["token_start"] >= previous["token_end"])
                    or word["line"] == previous["line"] + 1, f"{key}: separated provision items")
        previous = word
    day = _anchor(index, service)
    # P131231 has zi3-gu lugal. The next line may begin with a rubric or city qualifier.
    gap = 1 if step.commodities[-1] == "atf:zi3-gu" else 0
    require((day["line"], day["token_start"]) == (step.line, step.start)
            and ((word["line"] == step.line and word["token_end"] + gap == step.start)
                 or (word["line"] + 1 == step.line and step.start in {0, 1})),
            f"{key}: changed local day clause")
    numeral = step.start + (2 if step.days.startswith("atf:sa2-du11%20u4") else 1)
    terms = duration["expression"]["terms"]
    require(len(terms) == 1 and terms[0]["unit"] == "u4"
            and (duration["adopted"] or {}).get("dimension") == "time"
            and duration["adopted"]["components"] == {"u4": terms[0]["number"]}
            and any(span["line"] == step.line
                    and span["token_start"] <= numeral < span["token_end"]
                    for ref in terms[0]["evidence"] for span in index[ref]["spans"]),
            f"{key}: changed day evidence")


def repair(record, plan, original=None):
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
        # A shared period covers the whole existing posting, without allocating
        # it to any one component or turning beneficiaries into a roster.
        if step.subject == step.entry:
            index[step.entry]["kind"] = "group"
        duration["subject_ref"] = step.subject
        index[step.entry]["items"].remove(service)
        edits.append(dict(id=step.duration, prior=step.service, result=step.subject,
                          amounts=list(step.amounts), evidence=anchor))
    return edits
