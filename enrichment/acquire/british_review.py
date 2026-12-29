"""Audit conflicting and missing BM registrations against other catalogue witnesses."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

if __package__:
    from . import bm, bm_catalogues, bm_rdf, british
else:
    import bm
    import bm_catalogues
    import bm_rdf
    import british

SOURCE = "british_review"
REVIEW = {"bm_link_inventory_conflict", "bm_link_not_located", "bm_registration_shared"}
ALT_MARK = re.compile(r"BM\s+0*(\d{5,6})([Aa])?\s*(?:\?)?")
CBT_AMBIGUOUS = {
    # These are separately printed numbers, not automatic suffix substitutions.
    "P202315": ("20986", "1895,1017.1026", 204, "case fragment"),
    "P202792": ("21253", "1895,1112.12", 212, "tablet"),
    "P321102": ("18829", "1895,0329.487", 137, "case unopened"),
    "P319362": ("20956", "1895,1017.996", 202, "case unopened"),
}


def read(path):
    with gzip.open(path) as f:
        for line in f:
            yield json.loads(line)


def mark(value):
    """Match only a single printed number. Preserve every letter and uncertainty."""
    m = re.fullmatch(r"BM[ .]0*(\d+)(?:[.,]?([A-Za-z]))?", value)
    if m:
        return "".join(m.groups("")).lower()


def catalogue_witnesses(folder, subjects):
    by_p = defaultdict(list)
    for name in ("oracc", "ebl", "bdtns"):
        for record in read(folder / f"{name}.jsonl.gz"):
            p = record["source_id"]
            if p not in subjects or not record.get("object"):
                continue
            obj = record["object"]
            witness = {
                "source": name, "status": record["status"], "url": record["url"],
                "museum_no": obj.get("museum_no"), "accession_no": obj.get("accession_no"),
                "object_type": obj.get("object_type") or record.get("details", {}).get("object_type"),
                "catalogue_project": record.get("details", {}).get("catalogue_project"),
            }
            by_p[p].append(bm.prune(witness))
    return by_p


def relevant(row):
    return row["status"] != "confirmed" or any(i["kind"] in REVIEW for i in row.get("issues", []))


def object_id(row):
    return next((x["value"] for x in row.get("identifiers", [])
                 if x["scheme"] == "bm_rdf" and not x.get("unregistered")), None)


def graph_index(cache, rows, extra_numbers=()):
    """Read the entire W inventory/registration index, then only selected objects."""
    archive = bm_rdf.acquire(cache)
    by_number, by_registration = defaultdict(set), defaultdict(set)
    wanted = set()
    for key, name, value in bm_rdf.identifiers(archive):
        if name == "bigno" and (number := bm.inventory(value)):
            by_number[number].add(key)
        elif name == "regno":
            by_registration[value].add(key)
    for number in extra_numbers:
        wanted.update(by_number[number])
    for row in rows:
        number = ALT_MARK.fullmatch(row["details"]["cdli_museum_no"])
        if number:
            wanted.update(by_number[number[1]])
            wanted.update(by_number[number[1] + "a"])
        if key := object_id(row):
            wanted.add(key)
        for issue in row.get("issues", []):
            wanted.update(x["id"] for x in issue.get("observed", []))
            if item := issue.get("suffixed_inventory"):
                wanted.add(item["id"])
    tables = bm_rdf.values(archive, {key.encode() for key in wanted})
    return by_number, by_registration, tables


def registered_pair(graph, key):
    by_number, by_registration, tables = graph
    table = tables[key]
    if len(table.get("regno", [])) != 1 or len(table.get("bigno", [])) != 1:
        return False
    number = bm.inventory(table["bigno"][0])
    return (number and by_number[number] == {key}
            and by_registration[table["regno"][0]] == {key})


def add_assignment(record, key, table):
    """A positive crosswalk to the historical graph, not a current-page check."""
    record["url"] = bm_rdf.OBJECT + key
    record["identifiers"] = [{"scheme": "bm_rdf", "value": key, "url": record["url"]}]
    record["object"] = {
        "museum_no": table["bigno"][0], "accession_no": table["regno"][0],
        "collection": "British Museum", "department": "W",
    }


def registration(record, key, locator):
    """Keep the historical registration separate from the unchecked modern route."""
    record["identifiers"].append(dict(
        scheme="bm", value=locator, source_object=key, resolver_status="unverified",
        basis="Registration on the numbered object in the 2014 British Museum graph"))


def describe(record, table, book, exports):
    """Use only the exact reassessed object. A rejected neighbour stays separate."""
    if record["status"] != "confirmed" or not object_id(record):
        return
    obj, details = bm.source(table)
    if (len(table.get("regno", ())) != 1 or len(table.get("bigno", ())) != 1
            or any(obj.get(k) != v for k, v in record["object"].items())):
        raise ValueError(f"Recheck the museum object on {record['source_id']}")
    record["object"] = obj
    record["details"].update(bm.prune(details), edition="2014")
    for code in table.get("codexid", ()):
        record["identifiers"].append(dict(scheme="bm_codexid", value=code))
    if flags := bm.museum_flags(table):
        record.setdefault("issues", []).extend(flags)
    if publications := bm.references(table):
        record["publications"] = publications
    bm_catalogues.add_edition(record, bm_catalogues.locate(
        book, bm.inventory(obj["museum_no"]), obj["accession_no"]))
    bm.supplement(record, exports)


def evidence_of_case(table):
    text = " ".join(table.get("PX_physical_description", []))
    if re.search(r"\bcase unopened\b", text, re.I):
        return "case unopened"
    if re.search(r"\bfragment(?:s)? of (?:a )?(?:tablet[- ]?)?case\b", text, re.I):
        return "case fragment"
    if re.search(r"\b(?:case|envelope) (?:of |for )(?:tablet )?\d+\b", text, re.I):
        return "case of numbered tablet"
    if re.search(r"\btablet in case\b", text, re.I):
        return "tablet in case"
    if "tablet case" in table.get("Object type", []) or re.search(r"\b(?:case|envelope)\b", text, re.I):
        return "case mentioned"


def corroborates(witness, number, reg):
    if witness["status"] != "confirmed" or witness["source"] not in ("ebl", "bdtns"):
        return False
    return (mark(witness.get("museum_no", "")) == number
            and witness.get("accession_no", "").lower() == reg.lower())


def external_match(witnesses, number):
    return any(x["source"] == "oracc" and mark(x.get("museum_no", "")) == number
               for x in witnesses)


def printed_match(printed, number, reg):
    if not printed:
        return False
    obj = printed["object"]
    return (bm.inventory(obj.get("museum_no", "")) == number
            and obj.get("accession_no") == reg)


def qualified_registration(printed, accession, number, reg, external):
    """Keep the original reservation even when the object pair can be identified."""
    if not printed or set(external) != {"ebl", "bdtns"}:
        return
    issues = printed.get("issues", [])
    if (accession.endswith(" ?") and not issues and printed_match(printed, number, reg)
            and bm_catalogues.accession(accession[:-2]) == reg):
        return "CDLI queries the accession. The printed entry also gives the full pair."
    if (len(issues) == 1 and issues[0]["kind"] == "cbt_registration_conflict"
            and bm_catalogues.accession(accession) == reg and reg.endswith(".a")
            and issues[0].get("bm") == reg and issues[0].get("printed") == reg[:-2]
            and printed_match(printed, number, reg[:-2])):
        return ("The printed entry gives the lettered inventory but omits the letter "
                "on the registration. CDLI gives the full accession.")


def confirm_disputed(record, row, cdli, witnesses, printed, graph, shared):
    """Resolve a registration-only link without substituting an unsuffixed inventory."""
    key = object_id(row)
    if not key or key in shared or not registered_pair(graph, key):
        return
    obj = row["object"]
    number = bm.inventory(obj["museum_no"])
    reg = obj["accession_no"]
    raw = cdli.get("museum_no", "")
    if "?" in raw:
        return
    if row["basis"] != "linked registration only, inventory differs":
        return
    issue = next(i for i in row["issues"] if i["kind"] == "bm_link_inventory_conflict")
    if issue["value"] != bm.locator(reg):
        return
    if len(issue.get("observed", [])) != 1:
        return
    observed = issue["observed"][0]
    table = graph[2][key]
    if (observed["id"] != key or observed.get("museum_no") != obj["museum_no"]
            or observed.get("accession_no") != reg or table["bigno"] != [obj["museum_no"]]
            or table["regno"] != [reg]):
        return
    exact_catalogue = external_match(witnesses, number)
    exact_print = printed_match(printed, number, reg)
    external = [x["source"] for x in witnesses if corroborates(x, number, reg)]
    accession = cdli.get("accession_no", "")
    exact_accession = bm_catalogues.accession(accession) == reg
    if "?" in accession or (printed and printed.get("issues")):
        note = qualified_registration(printed, accession, number, reg, external)
        if not note:
            return
        record["details"]["accession_qualification"] = note
    if external:
        record.update(status="confirmed", basis="CDLI link and full inventory and registration in " +
                      " and ".join(external) + " agree with the 2014 BM object")
        if "accession_qualification" in record["details"]:
            record["basis"] += ". " + record["details"]["accession_qualification"]
    elif exact_print and (exact_catalogue or exact_accession):
        record.update(status="confirmed", basis="CDLI link and printed inventory and registration agree "
                      "with the 2014 BM object, with a matching catalogue number or accession")
    elif exact_catalogue and exact_accession:
        record.update(status="confirmed", basis="CDLI link and accession plus ORACC inventory "
                      "agree with the 2014 BM object")
    elif exact_catalogue:
        record.update(status="asserted", basis="ORACC inventory and CDLI registration link "
                      "agree with the 2014 BM object")
    else:
        return
    add_assignment(record, key, table)
    if record["status"] == "confirmed":
        registration(record, key, issue["value"])
    if cdli.get("artifact_type") == "tablet & envelope":
        record["details"]["scope"] = "component"


def review_unlocated(record, raw, witnesses, graph, shared):
    """Keep stem-only readings separate, including the 1901 cases."""
    match = ALT_MARK.fullmatch(raw)
    if not match:
        return
    by_number, _, tables = graph
    number = match[1] + ("" if match[2] else "a")
    keys = by_number[number]
    if len(keys) != 1:
        return
    key = next(iter(keys))
    table = tables[key]
    if not registered_pair(graph, key) or key in shared:
        return
    reg = table["regno"][0]
    details = record["details"]
    alt = {"museum_no": table["bigno"][0], "accession_no": reg, "id": key,
           "url": bm_rdf.OBJECT + key, "status": "candidate"}
    obj, _ = bm.source(table)
    if "dimensions" in obj:
        alt["dimensions"] = obj["dimensions"]
    if "object_type" in obj:
        alt["object_type"] = obj["object_type"]
    if "acquisition" in obj:
        alt["acquisition"] = obj["acquisition"]
    if case := evidence_of_case(table):
        alt["case_evidence"] = case
    details["alternative_inventory"] = alt
    record.update(status="candidate", basis="Different suffix on a unique BM number with the same stem")
    if "?" in raw or "?" in details.get("cdli_accession", ""):
        return
    if external_match(witnesses, number):
        record.update(status="asserted", basis="ORACC gives the full alternative inventory "
                      "of a unique 2014 BM object")
        add_assignment(record, key, table)
    if any(corroborates(x, number, reg) for x in witnesses):
        record.update(status="confirmed", basis="A reciprocal catalogue record gives the full "
                      "alternative inventory and registration of a unique 2014 BM object")
        add_assignment(record, key, table)
    if record.get("object") and details.get("cdli_type") == "tablet & envelope":
        details["scope"] = "component"


def print_witness(p, details):
    if p not in CBT_AMBIGUOUS:
        return
    number, reg, page, label = CBT_AMBIGUOUS[p]
    details["printed_alternative"] = {
        "museum_no": number, "accession_no": reg, "url": british.page_url(2, page),
        "reference": f"CBT II, p. {page-16}, BM {number}", "physical_label": label,
    }


def ambiguous_object(record, graph):
    """Keep the original uncertain reading beside the full alternative identifier."""
    details = record["details"]
    key = details["linked_object"]
    if not registered_pair(graph, key):
        return
    table = graph[2][key]
    obj, _ = bm.source(table)
    alt = {"id": key, "url": bm_rdf.OBJECT + key, "status": "candidate",
           "museum_no": obj["museum_no"], "accession_no": obj["accession_no"]}
    if "dimensions" in obj:
        alt["dimensions"] = obj["dimensions"]
    details["alternative_inventory"] = alt
    record["basis"] = "Uncertain CDLI inventory and linked registration identify different BM objects"


def audit(row, cdli, witnesses, printed, graph, shared):
    p = row["source_id"]
    key = object_id(row)
    details = {
        "credit": bm.CREDIT, "cdli_inventory": row["details"]["cdli_museum_no"],
        "cdli_accession": cdli.get("accession_no"), "cdli_type": cdli.get("artifact_type"),
        "prior_bm_status": row["status"], "catalogues": witnesses,
    }
    if key:
        details["prior_bm_inventory"] = row["object"]["museum_no"]
        details["prior_bm_registration"] = row["object"]["accession_no"]
        details["prior_bm_object"] = key
    if printed and printed["details"].get("scope") == "acquisition batch":
        details["batch_reference"] = printed["url"]
    elif printed:
        details["printed_record"] = bm.prune({
            "museum_no": printed["object"].get("museum_no"), "url": printed["url"],
            "accession_no": printed["object"].get("accession_no"),
            "case_evidence": printed["details"].get("printed_facts", {}).get("case_state"),
        })
    if row["details"].get("scope"):
        details["scope"] = row["details"]["scope"]
    record = {
        "source": SOURCE, "source_id": p, "status": row["status"], "url": row["url"],
        "basis": row.get("basis", "No exact 2014 inventory match"), "details": bm.prune(details),
    }
    details = record["details"]
    print_witness(p, details)
    for issue in row.get("issues", []):
        if issue["kind"] not in REVIEW:
            continue
        details["cdli_link"] = issue["value"]
        details["review_category"] = issue.get("category", issue["kind"])
        if issue.get("observed"):
            obs = issue["observed"][0]
            table = graph[2][obs["id"]]
            details["linked_inventory"] = obs["museum_no"]
            details["linked_registration"] = obs["accession_no"]
            details["linked_object"] = obs["id"]
            if (bm_catalogues.museum_pair(row) == bm_catalogues.REUSED and
                    (obs["museum_no"], obs["accession_no"], obs["id"]) == bm_catalogues.CORRECTED):
                details.update(linked_object_status="candidate", linked_object_source_id="P413868")
            if case := evidence_of_case(table):
                details["linked_object_case_evidence"] = case
            if issue.get("category") == "nonmatching_prefix":
                details["linked_object_series"] = obs.get("series", [])
        if issue.get("suffixed_inventory"):
            details["unregistered_alternative"] = issue["suffixed_inventory"]
        if issue.get("objects"):
            details["shared_objects"] = issue["objects"]
    if row["status"] == "unresolved":
        review_unlocated(record, details["cdli_inventory"], witnesses, graph, shared)
    elif row["status"] == "candidate":
        confirm_disputed(record, row, cdli, witnesses, printed, graph, shared)
    if key in shared:
        record["issues"] = [{"kind": "bm_object_reused", "other_source_ids": sorted(shared[key] - {p}),
                             "detail": "Another P record also points to this historical BM object."}]
    if "alternative_inventory" in details and record.get("object"):
        details["alternative_inventory"]["status"] = record["status"]
    if details.get("review_category") == "other" and "?" in details["cdli_inventory"]:
        ambiguous_object(record, graph)
    if details.get("printed_alternative") and record.get("object"):
        alt = details["printed_alternative"]
        if printed_match({"object": alt}, bm.inventory(record["object"]["museum_no"]),
                         record["object"]["accession_no"]):
            details["printed_alternative"]["status"] = record["status"]
    return record


def competing_numbers(folder):
    """BDTNS explicitly reports a conflicting BM number with its own registration."""
    numbers = defaultdict(set)
    for row in read(folder / "bdtns.jsonl.gz"):
        obj = row.get("object", {})
        if (row["status"] != "confirmed" or not (number := mark(obj.get("museum_no", "")))
                or not (link := bm.locator(obj.get("accession_no", "")))):
            continue
        ids = {(i["scheme"], i["value"]) for i in row["identifiers"]
               if i.get("status", "asserted") in ("confirmed", "asserted")}
        for issue in row.get("issues", ()):
            if (issue["kind"] == "inventory_number_conflict" and ("bm", link) in ids
                    and ("bdtns", issue.get("value")) in ids):
                numbers[row["source_id"]].add((number, obj["accession_no"], issue["value"]))
    return {p: next(iter(items)) for p, items in numbers.items() if len(items) == 1}


def competing_registration(record, alternative, graph):
    """Require two distinct registration pairs. The alternative stays a candidate."""
    number, reg, bid = alternative
    d = record["details"]
    prior = d.get("prior_bm_object")
    keys = graph[0].get(number, ())
    if len(keys) != 1 or not prior or not registered_pair(graph, prior):
        return False
    key = next(iter(keys))
    if key == prior or not registered_pair(graph, key):
        return False
    table = graph[2][key]
    if table["regno"] != [reg] or not any(
            x["source"] == "bdtns" and corroborates(x, bm.inventory(d["prior_bm_inventory"]),
                                                   d["prior_bm_registration"]) for x in d["catalogues"]):
        return False
    record.update(status="candidate", basis=f"BDTNS {bid} gives the inventory and registration of "
                  "a different 2014 BM object. Its association with this P is disputed.")
    add_assignment(record, key, table)
    registration(record, key, bm.locator(reg))
    record["object"], details = bm.source(table)
    d.update(bm.prune(details), edition="2014", scope="alternative", competing_bdtns=bid)
    return True


def possible_component(record, graph):
    """Keep the unsuffixed registration separate from a possible second part."""
    d = record["details"]
    alt = d.get("unregistered_alternative")
    if not alt or d.get("cdli_type") != "tablet & envelope":
        return
    printed = d.get("printed_record", {})
    mark = d.get("prior_bm_inventory", "")
    if not (mark.isdecimal() and d.get("cdli_link") == "W_-" + mark + "-a"
            and printed.get("case_evidence") == "case unopened"
            and printed.get("museum_no") == mark and printed.get("accession_no")
            and printed["accession_no"] == d.get("prior_bm_registration")
            and alt["museum_no"] == mark + ",a" and alt["status"] == "candidate"):
        return
    key = alt["id"]
    table = graph[2][key]
    if (graph[0][mark + "a"] != {key} or table.get("bigno") != [alt["museum_no"]]
            or table.get("regno") or key == d.get("prior_bm_object")):
        return
    # Do not transfer a description or assert any case-of relationship.
    record.setdefault("identifiers", []).append(dict(
        scheme="bm_rdf", value=key, url=alt["url"], status="candidate", scope="component",
        unregistered=True, basis="Suffixed inventory only. The printed registration covers the unopened case."))


def records(folder, cache):
    rows = []
    users = defaultdict(set)
    competing = competing_numbers(folder)
    for row in read(folder / "bm.jsonl.gz"):
        if key := object_id(row):
            users[key].add(row["source_id"])
        if relevant(row) or row["source_id"] in competing:
            rows.append(row)
    shared = {key: ids for key, ids in users.items() if len(ids) > 1}
    subjects = {r["source_id"] for r in rows}
    cdli = {r["source_id"]: r["object"] for r in read(folder / "cdli.jsonl.gz")
            if r["source_id"] in subjects}
    printed = {r["source_id"]: r for r in read(folder / "british.jsonl.gz")
               if r["source_id"] in subjects}
    witnesses = catalogue_witnesses(folder, subjects)
    graph = graph_index(cache, rows, (n for n, _, _ in competing.values()))
    book = bm_catalogues.index(cache)
    exports = bm.current_exports(bm.acquire(cache), graph[2])
    for row in rows:
        p = row["source_id"]
        review = audit(row, cdli[p], witnesses[p], printed.get(p), graph, shared)
        if not relevant(row) and not competing_registration(review, competing[p], graph):
            continue
        if key := object_id(review):
            describe(review, graph[2][key], book, exports)
        possible_component(review, graph)
        yield review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    british.save(args.output, records(args.evidence, args.cache))


if __name__ == "__main__":
    main()
