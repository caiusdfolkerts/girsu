"""Closing calendars for separately indexed clauses in a single documented account."""

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, local_index
from .validator.common import NUMBERED


def decisions():
    return decisions_for("supporting_dates", key="entry")


# Closing lines, representative dated postings, local assessments and the
# exact supporting statement(s). Each source is reviewed independently.
REVIEWED = {
    "P105784": (
        [17, 18], ["entry2", "entry3"], ["q4"],
        [("entry7", [7], "a-LAGAB ugula ur-dingir-ra")],
        "The uncounted officials at line 7 occur within the personnel list, between the "
        "hired troops and the next ten men. The day and month following the field name "
        "document this roster context without assigning supervision to a particular group."),
    "P107028": (
        [11, 12], ["entry1"], ["q7", "q8"],
        [("entry5", [5], "{gesz}bugin-sze3 du")],
        "The bugin clause ends the provision line for e2-du3-du3. The issue day and month after the "
        "four bundles document this reference as part of the list. The timing of the "
        "journey and any delivery of the object remain unspecified."),
    "P110212": (
        [14, 15], ["entry3"], ["q2"],
        [("entry4", [10], "sza3-gal udu")],
        "The sheep-feed designation continues the feed wording across the turn of the "
        "tablet before the common source and seal caption. The month and year close this "
        "account. The sheep clause remains separate from the measured cattle feed."),
    "P113353": (
        [16, 17], ["entry1", "entry4"], ["q4"],
        [("entry5", [10], "sze-ba engar erin2 sza3-gu4 dumu da-ba u3 nu-banda3-gu4")],
        "The barley ration and personnel clause follows the four house postings before "
        "the granary and common receipt. The closing month and year document this clause "
        "without allocating any one quantity to an individual."),
    "P132933": (
        [36, 38], ["entry1"], ["q3"],
        [("e1", [7], "bu3#?-ka ki ba-da-ri2-sze3")],
        "The personal goal follows the first beneficiary on the line completing the beer, "
        "bread and oil posting. The day and month on the left edge document the Ba-dari "
        "reference with that provision. The beneficiary's spelling remains uncertain and "
        "the clause supplies no completed journey or travel date."),
    "P200934": (
        [14, 15], ["entry1"], ["q3", "q4"],
        [("entry2", [6], "{gesz}gu-za za3-us2-ta"),
         ("entry3", [8, 10], "{gesz}gu-za za3-us2\nga2-ga2-de3")],
        "Both chair references occur within the gold receipt, between the weight and the "
        "named parties. Its month and year document the references without dating a "
        "manufacturing act or adding a transfer of furniture."),
    "P202954": (
        [19, 20], ["entry7", "entry8"], ["q12", "q17", "q18"],
        [("entry9", [13], "zi3 munu4 hi-a")],
        "The mixed flour and malt designation falls between the bread and oil before the "
        "blank and closing outlay clause. The same marked month and year document this "
        "designation without supplying an amount or fixing the date of travel."),
    "P204419": (
        [12, 13], ["entry1"], ["q1"],
        [("entry2", [7], "{gesz}gigir {d}nin-szubur-ke4 szu du7-du7")],
        "The chariot clause stands between the source of the wool and the overseer's "
        "receipt. The closing month and year document this production reference. The "
        "receipt establishes no date of work on the chariot."),
    "P205237": (
        [12, 13], ["entry1"], ["q5", "q7"],
        [("entry2", [6], "nig2#-sa10-am3 gu4 ansze#? APIN {d}nin-mar{ki}-sze3")],
        "The purchase-price wording follows the silver weight before the source and "
        "receipt clauses. The closing calendar documents the animal reference as part "
        "of the silver receipt. The animal reading remains marked and no movement is dated."),
}


def _plan(record, original):
    doc = record["document"]
    sid = doc["source_id"]
    require(sid in REVIEWED and doc["coverage"]["status"] == "complete"
            and len(doc["dates"]) == 1, "different account or time structure")
    literals, lines = _witness(doc, original)
    x = local_index(record)
    closing, hosts, premises, clauses, reason = REVIEWED[sid]
    date = doc["dates"][0]
    ref = date["id"]
    entries = {e["id"]: e for e in record["entries"]}
    targets = {key for key, _, _ in clauses}
    protected = {ref, *targets}
    part = x[entries[hosts[0]]["part_id"]]
    local = {n for a in part["line_ranges"] for n in range(a["start"], a["end"])
             if NUMBERED.match(lines[n - 1])}

    def positions(obj):
        return sorted({span["line"] for k in obj["evidence"] for span in x[k]["spans"]})

    require(part in doc["parts"] and part["kind"] == "tablet" and part["parent_id"] is None
            and date["kind"] == "calendar" and date.get("month_name")
            and (date.get("day") or date.get("year_formula"))
            and positions(date) == closing and set(closing) <= local and max(local) == max(closing),
            "different closing calendar")
    require(all(x[k] in record["qualifications"] and x[k]["support"] == "well_supported"
                and "alternatives" not in x[k] for k in premises), "changed premise")
    require(all(entries[k].get("measurements") for k in hosts), "missing measured statement")
    for e in entries.values():
        require(e["part_id"] == part["id"] and e["kind"] in {"detail", "group"}
                and set(positions(e)) <= local and max(positions(e)) < min(closing)
                and not targets.intersection(e.get("group_members") or ())
                and not any(p["ref"] in targets for p in e.get("participants") or ()),
                "changed panel or membership")
        if e["id"] in targets:
            require(not {"group_members", "dates", "measurements"} & e.keys()
                    and any(e.get(k) for k in ("participants", "action", "purposes")),
                    "different supporting statement")
            protected.update(p["id"] for p in e.get("participants", ()))
            if e.get("action"):
                protected.add(e["action"]["id"])
            continue
        links = e.get("dates") or ()
        require(len(links) == 1 and links[0]["role"] == "document_date" and links[0]["ref"] == ref
                and positions(links[0]) == closing, "changed documentary peer")
        protected.add(links[0]["id"])
    require(not any(targets.intersection(p.get("entity_refs") or ()) for p in doc["purposes"]),
            "existing purpose endpoint")
    for rel in record["relations"]:
        ids = {rel.get("subject_id"), rel.get("object_id"), *(rel.get("scope_refs") or ())}
        if targets & ids:
            require(not (ids & (entries.keys() - targets)), "existing governing scope")
            protected.add(rel["id"])
    if sid in {"P107028", "P132933"}:
        mission = entries[clauses[0][0]]
        rel = x["relation1"]
        goal = "m2" if sid == "P132933" else "item4"
        require(rel in record["relations"] and rel["type"] == "unclassified"
                and rel["subject_id"] == "m1" and rel["object_id"] == goal
                and rel["evidence"] == mission["evidence"]
                and rel.get("scope_refs") == (None if goal == "m2" else ["entry5"])
                and [(p["role"], p["ref"]) for p in entries["entry1"]["participants"]]
                == [("beneficiary", "m1")]
                and [p["ref"] for p in mission["participants"]] == (["m1", "m2"] if goal == "m2" else ["m1"])
                and all(p["role"] == "associated_person" for p in mission["participants"])
                and set(positions(mission)) <= set(positions(entries["entry1"])),
                "different mission or beneficiary")
        protected.update([rel["id"], entries["entry1"]["participants"][0]["id"]])
    for q in record["qualifications"]:
        for target in q["targets"]:
            k = target["record_id"]
            require(not (k in entries and target["field"].split("/")[1] in {"dates", "part_id"}),
                    "qualified calendar reach")
            if k in protected:
                require(q["support"] == "well_supported" and "alternatives" not in q,
                        "disputed statement or date")
    steps = []
    pin = digest(encode(record))
    for key, rows, text in clauses:
        entry = entries[key]
        require(positions(entry) == rows and "\n".join(literals[k] for k in entry["evidence"]) == text,
                "changed clause")
        steps.append(dict(entry=key, ref=ref, hosts=list(hosts), rows=list(rows), text=text,
                          closing=list(closing),
                          premises=list(premises), reason=reason, pin=pin))
    return steps


def repair(record, plan, original):
    require(plan and plan == _plan(record, original), "changed documentary decision")
    editor = RecordBuilder._for_edit(record, original, namespace="supportdate")
    x = local_index(record)
    events = []
    for step in plan:
        key, ref = step["entry"], step["ref"]
        link = editor.link(ref, "document_date", x[ref]["evidence"])
        x[key]["dates"] = [link]
        marks = [k for obj in [key, *step["hosts"], ref] for k in x[obj]["evidence"]]
        claim = editor.qualify([dict(record_id=link["id"], field="/role")], "well_supported",
                               ["meaning", "permitted_use"], step["reason"],
                               list(dict.fromkeys(marks)), step["premises"])
        events.append(dict(id=key, ref=ref, link=link["id"], assessment=claim))
    return events
