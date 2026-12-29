"""Use the closing calendar as documentary context on linked statements."""

from copy import deepcopy

from .storage import decisions_for, digest, require
from .validator import local_index
from .validator.common import NUMBERED, extract_evidence, line_tokens, source_lines


def decisions():
    return decisions_for("closing_roles", key="entry")


# Reviewed pairs of statement and scope relation, in source-local numbering.
REVIEWED = {
    "P107152": ("The regular provision and the animal-feed designation belong to the outlay. "
                "The four-month extent remains a separate duration.", [(3, 1), (4, 2)]),
    "P107208": ("The barley ration purpose is part of the receipt. The campaign ordinal "
                "belongs to the separate year formula.", [(2, 3)]),
    "P108614": ("The house, official and grain captions label the corresponding grain panels. "
                "The final administrators and priests caption covers the register.",
                list(zip(range(39, 52), [36, 40, 45, 51, 55, 56, 57, 60, 63, 65, 68, 70, 73]))),
    "P108621": ("The field names belong to the adjacent area and rate panels. The closing "
                "overseer and governor caption covers the grain allocation account.",
                [(18, 4), (19, 5), (20, 6), (21, 7), (22, 8), (38, 29)]),
    "P108624": ("The divine garment wool caption belongs to the receipt block. The boat loading "
                "for Ur governs the lots before the recaps. The wool assessment closes the account.",
                [(28, 11), (30, 12), (36, 18)]),
    "P108626": ("The grain and hired equipment captions belong to the opening panel. The final "
                "field and intermediary caption covers the account.", [(4, 6), (5, 8), (7, 13)]),
    "P108922": ("The boat mission caption is shared with the last beer, bread and oil postings "
                "in the daily outlay.", [(16, 6)]),
    "P109364": ("The repeated four belongs to the animal clause within the sealed account. "
                "The return remains prospective.", [(2, 1)]),
    "P116147": ("The boat loading clause governs the four flour and bread postings before "
                "the receipt.", [(5, 4)]),
    "P116365": ("The personnel and allowance line supplies the context for the following "
                "flour counterpart in the receipt.", [(1, 1)]),
    "P116406": ("The parent stock and prospective return clause belong to the receipt of a "
                "component. The return remains owed.", [(2, 1), (3, 2)]),
    "P130370": ("The name after the allowance belongs to the adjacent roster posting.", [(34, 10)]),
    "P139509": ("The two boat references identify the vessels in the framework account. "
                "The separate workforce duration remains local.", [(9, 9), (10, 9)]),
    "P211928": ("The wage source and prospective remainder clause accompany the outlay. "
                "The intended act remains prospective.", [(2, 1), (3, 2)]),
    "P234863": ("The house captions belong to the specified personnel panels. The personnel "
                "recap belongs to the same register. The damaged internal year remains separate.",
                [(26, 34), (27, 35), (28, 36), (29, 37), (30, 38), (32, 40), (33, 41), (41, 57)]),
    "P332257": ("The incoming account and herdsman caption accompanies the animal register.",
                [(21, 13)]),
    "P340589": ("The causal clause is shared with the wage postings before the closing royal year.",
                [(5, 5)]),
    "P356050": ("The feed and storehouse captions identify sections of the dated food account.",
                [(12, 1), (13, 2), (14, 3), (15, 5)]),
    "P362379": ("The two occurrence labels and the ritual and place caption identify the two "
                "animal outlay panels. The separate arrival-day reference remains local.",
                [(7, 11), (8, 12), (10, 14)]),
    "P374181": ("The feed and storehouse captions identify sections of the dated food account.",
                [(12, 2), (13, 3), (14, 4), (15, 6)]),
    "P374238": ("The vessel source clause accompanies the barley receipt.", [(2, 1)]),
    "P374573": ("The house caption identifies the adjacent personnel posting.", [(5, 5)]),
    "P374731": ("The flour and weaver caption accompanies the barley receipt.", [(3, 4)]),
    "P378045": ("The workforce and allowance rate supply the context of the grain counterpart "
                "in the receipt.", [(1, 2), (2, 2)]),
    "P378723": ("The surviving outlay and libation-place clause frames the barley postings.",
                [(3, 3)]),
    "P379045": ("The hired labor clause is shared with the grain allocation.", [(2, 2)]),
    "P380107": ("The personnel and origin clause is shared with the grain outlay.", [(1, 1)]),
    "P499905": ("The account and name caption follows the animal shortfalls immediately before "
                "the year.", [(9, 4)]),
    "P506558": ("The name and place caption follows the animal recaps immediately before "
                "the year.", [(10, 7)]),
    "P517380": ("The rate is written alongside the field extent and belongs to the seed and "
                "ox-grain account.", [(4, 2)]),
}


def _plan(record, original):
    doc = record["document"]
    sid = doc["source_id"]
    require(sid in REVIEWED and digest(original) == doc["source_version"]["sha256"],
            "unexpected source")
    reason, pairs = REVIEWED[sid]
    index = local_index(record)
    entries = {e["id"]: e for e in record["entries"]}
    relations = {a["id"]: a for a in record["relations"]}
    lines = source_lines(original)
    calendars = [d for d in doc["dates"] if d["kind"] == "calendar"]
    require(len(calendars) == 1 and all(d["kind"] in {"calendar", "duration", "relative"}
                                       for d in doc["dates"]), "other calendar context")
    date = calendars[0]
    ref = date["id"]
    held = {(t["record_id"], t["field"].split("/")[1]) for q in record["qualifications"]
            for t in q["targets"] if q["support"] != "well_supported" or "alternatives" in q}
    targets = {t["record_id"] for q in record["qualifications"] for t in q["targets"]}

    def evidence(obj):
        return sorted([[span["line"], extract_evidence({"spans": [span]}, lines)]
                       for key in obj["evidence"] for span in index[key]["spans"]])

    closing = evidence(date)
    require(closing and all(words == " ".join(line_tokens(lines[n - 1])) for n, words in closing)
            and closing[-1][0] == max(n for n, line in enumerate(lines, 1) if NUMBERED.match(line))
            and all((ref, field) not in held for field in ("kind", "year_formula", "month_name", "day"))
            and (date.get("year_formula") or date.get("month_name") and date.get("day")),
            "changed closing calendar")
    reviewed = {"entry" + str(n) for n, _ in pairs}
    plan = []
    for n, rel in pairs:
        key, scope = "entry" + str(n), "rel" + str(rel)
        require(key in entries and scope in relations, "missing statement or relation")
        entry, relation = entries[key], relations[scope]
        part = index[entry["part_id"]]
        clause = evidence(entry)
        local = evidence(relation)
        require(part["kind"] == "tablet" and clause and local
                and max(clause + local)[0] < closing[0][0]
                and all(any(a["start"] <= line < a["end"] for a in part["line_ranges"])
                        for line, _ in clause + local + closing)
                and ({x[0] for x in clause} & {x[0] for x in local}
                     or (sid == "P116365" and clause[-1][0] == 5 and local[0][0] == 6))
                and (key == relation.get("subject_id") or key in relation["scope_refs"])
                and (scope, "scope_refs") not in held
                and not any((key, f) in held for f in ("dates", "kind", "part_id")),
                f"{key}: changed or disputed clause")
        links = [d for d in entry.get("dates", []) if d["ref"] == ref]
        require(len(links) == 1 and links[0]["role"] == "reference_date"
                and links[0]["id"] not in targets and sorted(links[0]["evidence"]) == sorted(date["evidence"])
                and all(d["role"] == "duration" for d in entry["dates"] if d != links[0]),
                f"{key}: changed or disputed date link")
        # A damaged, independently indexed reverse fragment has no fixed panel.
        omit = reviewed | {"entry6"} if sid == "P108626" else reviewed
        peers = [host for host in relation["scope_refs"] if host not in omit]
        require(peers and all(host in entries and entries[host]["part_id"] == part["id"]
                              and (host, "dates") not in held
                              and any(d["ref"] == ref and d["role"] == "document_date"
                                      and (d["id"], "role") not in held and (d["id"], "ref") not in held
                                      for d in entries[host].get("dates", []))
                              for host in peers)
                and any(d["ref"] == ref and d["role"] == "document_date"
                        and sorted(d["evidence"]) == sorted(date["evidence"])
                        for host in peers for d in entries[host]["dates"]),
                f"{key}: missing documentary peer")
        plan.append(dict(entry=key, link=links[0]["id"], ref=ref, scope=scope, peers=peers,
                         clause=clause, closing=closing, action=deepcopy(entry["action"]), reason=reason))
    return plan


def repair(record, plan, original):
    require(plan and plan == _plan(record, original), "changed closing role decision")
    index = local_index(record)
    for step in plan:
        index[step["link"]]["role"] = "document_date"
    return [dict(id=step["link"], ref=step["ref"], prior="reference_date", result="document_date",
                 reason=step["reason"]) for step in plan]
