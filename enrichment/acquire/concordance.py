"""Compare identifiers and dependent claims after importing the authorities.

Anchor comparisons to explicit identifiers or complete registrations.
A different letter, a join or a cast can account for apparently conflicting
records. Keep the two original readings and limit only the weaker lookup.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from heapq import merge
from itertools import groupby
from operator import itemgetter
import re
from urllib.parse import urlsplit

from ..common import ROOT, compact, encode, normalize, read, write
from ..reconcile import Cautions, scope_of
from . import date_comparison

ACCEPTED = ("confirmed", "asserted")


def registration(value):
    """British Museum registration as used in an object URL, preserving suffixes."""
    match = re.fullmatch(r"([1-9]\d{3})[,.-](\d{4})[.-]0*(\d+)(?:[.-]([a-zA-Z]))?", value)
    if match:
        year, day, number, suffix = match.groups()
        return f"W_{year}-{day}-{number}" + ("-" + suffix.lower() if suffix else "")


def named_components(folder, checks):
    """Keep distinct objects on a combined P, including files and references.

    A registration used in a BM photo credit can occur only in the museum
    data. For an entire BDTNS record require a proper subset of the separately
    attested parts, with each complete mark and registration in agreement.
    """
    objects = defaultdict(dict)
    for row in read(folder / "bm.jsonl.gz"):
        if row["status"] != "confirmed" or scope_of(row) != "component":
            continue
        pid, obj = row["source_id"], row.get("object", {})
        number = obj.get("museum_no")
        route = registration(obj.get("accession_no", ""))
        if not (route and number):
            continue
        mark = "BM " + number
        yield pid, dict(scheme="bm", value=route, inventory=mark)
        if not row.get("details", {}).get("case_link"):
            objects[pid][normalize(mark)] = route
    assigned = {}
    for row in read(folder / "bdtns.jsonl.gz"):
        if checks.association(row) not in ACCEPTED:
            continue
        pid, bid = row["source_id"], row["identifiers"][0]["value"]
        mark = row.get("object", {}).get("museum_no", "")
        if not mark:
            continue
        assigned[pid,bid] = mark
        if mark in checks.specimens.get(pid, {}):
            # A single inventoried member of a cast group, possibly the
            # original. Never extend this to a catalogue for the group.
            yield pid, dict(scheme="bdtns", value=bid, inventory=mark)
            continue
        if len(objects.get(pid, {})) < 2:
            continue
        terms = {normalize(v) for v in re.split(r"\s*[+&]\s*", mark)}
        if terms < objects[pid].keys():
            supplied = {x["value"] for x in row["identifiers"] if x["scheme"] == "bm"
                        and checks.identifier(row, x)[1] in ACCEPTED}
            if supplied == {objects[pid][t] for t in terms}:
                yield pid, dict(scheme="bdtns", value=bid, inventory=mark)
    # Distinct BDTNS numbers on one P can also be two editions of the
    # same object. Only explicit, reciprocal attachment gives two parts.
    path = folder / "bdtns_remarks.jsonl.gz"
    if not path.is_file():
        return
    pairs = set()
    for row in read(path):
        pid, bid = row["source_id"], row["details"]["bdtns"]
        for r in row.get("relations", ()):
            if r["kind"] == "glued_to" and r["status"] in ACCEPTED and r["target"].startswith("bdtns:"):
                other = r["target"][6:]
                if (r.get("source_inventory") and r.get("target_inventory")
                        and assigned.get((pid,bid)) == r["source_inventory"]
                        and assigned.get((pid,other)) == r["target_inventory"]
                        and r["source_inventory"] != r["target_inventory"]):
                    pairs.add((pid,bid,other))
    for pid,bid,other in sorted(pairs):
        if (pid,other,bid) in pairs:
            yield pid, dict(scheme="bdtns", value=bid, inventory=assigned[pid,bid])


def distinct_parts(parts):
    """Keep distinct source labels but omit a redundant, unlabelled route."""
    named = {(p["scheme"], p["value"]) for p in parts if p.get("inventory")}
    return sorted((p for p in parts if p.get("inventory") or
                   (p["scheme"], p["value"]) not in named), key=encode)


def competing_objects(rows, checks):
    """Two linked BDTNS records with independently reviewed, competing marks.

    Two numbers alone can describe a join, a case or another edition. Look
    for an explicit objection to one of the inventories before separating
    the objects. The cross-references themselves remain searchable.
    """
    records = defaultdict(list)
    disputed = {p for p, provider, field, _ in checks.mark_warnings
                if provider == "bdtns" and field == "museum_no"}
    for r in rows:
        pid = r["source_id"]
        if pid not in disputed or checks.association(r) not in ACCEPTED:
            continue
        obj = r.get("object", {})
        if mark := obj.get("museum_no"):
            records[pid].append(compact(dict(bdtns=r["identifiers"][0]["value"], inventory=mark,
                accession=obj.get("accession_no"), status=checks.inventory(r, "museum_no", mark))))
    for pid, objects in sorted(records.items()):
        if (len({i["bdtns"] for i in objects}) > 1 and len({i["inventory"] for i in objects}) > 1
                and any(i["status"] == "candidate" for i in objects)):
            labels = " and ".join(f'BDTNS {i["bdtns"]} ({i["inventory"]})' for i in objects)
            yield pid, dict(kind="competing_objects", objects=objects,
                detail=f"{labels} cite different inventories. Read the descriptions and dates "
                       "with the object named by each source. Neither cross-reference establishes a join.")


def authorities(folder, checks):
    keys = defaultdict(set)
    registrations = defaultdict(set)
    for name in ("bm", "bm_components", "cdli", "ebl", "ebl_search", "ebl_supplement", "louvre", "reviewed"):
        if name == "bm_components" and not (folder / f"{name}.jsonl.gz").is_file():
            continue
        for row in read(folder / f"{name}.jsonl.gz"):
            pid = row["source_id"]
            if row["status"] not in ACCEPTED or scope_of(row) == "historical":
                continue
            for item in row.get("identifiers", ()):
                scheme, status, scope = checks.identifier(row, item)
                if (scheme in ("bm", "ebl", "louvre", "yale_peabody") and status in ACCEPTED
                        and scope in ("record", "object", "component")):
                    keys[scheme, item["value"]].add(pid)
            if name in ("bm","bm_components") and row["status"] == "confirmed":
                obj = row.get("object", {})
                value = registration(obj.get("accession_no", ""))
                if value and obj.get("museum_no"):
                    registrations[pid, normalize("BM " + obj["museum_no"])].add(value)
    return keys, registrations


def secondary_keys(rows, keys, registrations):
    """Compare BDTNS-supplied foreign IDs, independently of its own BDTNS number."""
    for row in rows:
        if row["status"] not in ACCEPTED:
            continue
        pid, obj = row["source_id"], row.get("object", {})
        accession = obj.get("accession_no")
        museum = obj.get("museum_no", "")
        registered = registrations.get((pid, normalize(museum)), set())
        supplied = {i["value"] for i in row["identifiers"] if i["scheme"] == "bm"}
        for item in row["identifiers"]:
            scheme, value = item["scheme"], item["value"]
            if item.get("status", "asserted") not in ACCEPTED or scheme == "bdtns":
                continue
            other = keys.get((scheme, value), set()) - {pid}
            # A multi-component record may cite several valid registrations.
            # Do not let an unsuffixed museum key veto a labelled part.
            conflict = (scheme == "bm" and len(supplied) == 1 and len(registered) == 1
                        and value not in registered)
            if other or conflict:
                yield pid, compact(dict(kind="secondary_identifier_conflict", scheme=scheme, value=value,
                    bdtns=row["identifiers"][0]["value"], other_records=sorted(other),
                    museum_no=museum, accession_no=accession if conflict else None,
                    museum_keys=sorted(registered) if conflict else None,
                    detail=("The British Museum registration differs for this inventory."
                            if conflict else "Another Girsu record carries this external key.")))


def parts(rows):
    for row in rows:
        pid = row["source_id"]
        key = next(x["value"] for x in row["identifiers"] if x["scheme"] == "ebl")
        if row["status"] in ACCEPTED and scope_of(row) == "component":
            for item in row["identifiers"]:
                if item["scheme"] in ("ebl", "bm"):
                    yield pid, dict(scheme=item["scheme"], value=item["value"])
        elif any(x["kind"] == "ebl_component_unconfirmed" for x in row.get("issues", ())):
            yield pid, dict(kind="secondary_identifier_conflict", scheme="ebl", value=key,
                            detail="The BDTNS link does not independently establish a lettered part.")


def epsd_links(bdtns, oracc, checks):
    """A BDTNS T is a pointer. Check the actual P edition in the saved ORACC projects."""
    pid = bdtns["source_id"]
    for link in bdtns.get("resources", ()):
        u = urlsplit(link["url"])
        if (link["kind"] != "transliteration" or u.hostname != "oracc.museum.upenn.edu"
                or u.path != "/epsd2/" + pid):
            continue
        # A Q composite in the same dossier cannot supply this manuscript.
        editions = [r for r in oracc.get("resources", ())
                    if r["kind"] in ("transliteration", "annotated_edition")
                    and r.get("project", "").startswith("epsd2/") and r.get("words")
                    and urlsplit(r["url"]).path.endswith("/" + pid)]
        if any(checks.resource(oracc, r) in ACCEPTED for r in editions):
            continue
        if any((pid, r["project"]) in checks.legend_conflicts for r in editions):
            reason = "The ePSD2 reading differs from the legend of the linked CDLI seal composite."
        elif editions:
            reason = "The corresponding P edition needs review against the registered text."
        elif any(x["kind"] == "unreadable_edition" for x in oracc.get("issues", ())):
            reason = "The archived ORACC P edition contains only unreadable signs."
        elif any(x["kind"] == "empty_edition" for x in oracc.get("issues", ())):
            reason = "The archived ORACC P edition has no word forms."
        elif oracc.get("details", {}).get("status") == "N":
            reason = "The archived ePSD2 catalogue lists this P with status N and no P edition."
        elif not oracc:
            reason = "No matching P record was recovered in the ePSD2 snapshot."
        else:
            reason = "The checked projects supply no populated P edition at this identifier."
        yield dict(kind="bdtns_edition_review", url=link["url"], resource_kind=link["kind"],
                   bdtns=bdtns["identifiers"][0]["value"],
                   detail="BDTNS labels the ePSD2 link as a transliteration. " + reason)


def epsd_comparisons(folder, checks):
    path = folder / "oracc.jsonl.gz"
    if not path.is_file():
        return
    oracc = {r["source_id"]:r for r in read(path)}
    for row in read(folder / "bdtns.jsonl.gz"):
        if checks.association(row) not in ACCEPTED:
            continue
        pid = row["source_id"]
        for issue in epsd_links(row, oracc.get(pid, {}), checks):
            yield pid, issue


# Equivalences for comparing the catalogue fields only. Lagaš can have
# different geographical scopes. Never collapse an archive, a region,
# alternatives such as Ĝirsu / Umma, or a place mentioned in the text.
_CITY = {label: label for label in ("Girsu", "Umma", "Ur", "Nippur", "Adab",
                                    "Puzriš-Dagān", "Uruk", "Susa", "Nineveh")}
_CITY.update({"Ĝirsu": "Girsu", "Girsu (mod. Tello)": "Girsu",
              "Nippur (mod. Nuffar)": "Nippur", "Puzriš-Dagan": "Puzriš-Dagān"})


def locality(row, checks):
    """Keep the original wording, source key and uncertainty on each named city."""
    source, pid = row["source"], row["source_id"]
    obj = row.get("object", {})
    value = obj.get("provenience")
    if source not in ("cdli", "bdtns", "oracc", "ebl") or not isinstance(value, str):
        return
    label = value.removesuffix(" (?)") if source == "bdtns" else value
    if label not in _CITY or checks.scope(row) != "record" or checks.association(row) not in ACCEPTED:
        return
    keys = [x for x in row.get("identifiers", ()) if x["scheme"] == source and
            (source != "oracc" or x["value"] == "epsd2/catalogue/" + pid)]
    if len(keys) != 1:
        return
    item, = keys
    _, status, scope = checks.identifier(row, item)
    if scope != "record" or status not in ACCEPTED:
        return
    key = item["value"]
    if source == "cdli" and (key != pid or status != "confirmed"):
        return
    if source == "ebl" and (status != "confirmed" or key != obj.get("museum_no")):
        return
    details = row.get("details", {})
    reading = compact(dict(source=source, key=key, url=item.get("url") or row.get("url"),
                           field="archaeology.site" if source == "ebl" else "provenience",
                           value=value, uncertain=bool(obj.get("is_provenience_uncertain") or label != value),
                           association=status, project=details.get("catalogue_project"),
                           basis=row.get("basis") if source == "bdtns" and status == "asserted" else None))
    return _CITY[label], reading


def locality_issue(rows, checks):
    """Compare current catalogue attributions without inferring an excavation."""
    readings = []
    prior = {}
    for row in rows:
        if row["source"] == "bdtns_remarks" and checks.association(row) in ACCEPTED:
            # An explicit correction has its own stronger, scoped warning.
            if any(i["kind"] == "remark_provenience_conflict" for i in row.get("issues", ())):
                return
        if row["source"] == "istanbul_journals" and row["status"] in ACCEPTED:
            details = row.get("details", {})
            if details.get("nippur_conflict") and any(
                    i["kind"] == "provenience_difference" for i in row.get("issues", ())):
                prior = {x["source"]: x.get("provenience") for x in details.get("supporting", ())}
                prior["cdli"] = details.get("cdli_provenience")
        if pair := locality(row, checks):
            readings.append(pair)
    current = [city for city, r in readings if r["source"] == "cdli"]
    if len(current) != 1 or not any(city != current[0] and not r["uncertain"] for city, r in readings):
        return
    values = [r for _, r in readings]
    if len(prior) == len(values) and all(prior.get(r["source"]) == r["value"] and not r["uncertain"]
                                        for r in values):
        return
    sentences = []
    for r in values:
        source, value = r["source"], r["value"]
        if source == "cdli":
            verb = "tentatively gives" if r["uncertain"] else "gives"
            sentences.append(f"CDLI {verb} {value}.")
        elif source == "bdtns":
            via = ", linked by CDLI," if r.get("basis") == "CDLI external link" else ""
            sentences.append(f"BDTNS {r['key']}{via} gives {value}.")
        elif source == "oracc":
            project = " (project cdli)" if r.get("project") == "cdli" else ""
            sentences.append(f"The ePSD2 catalogue{project} gives {value}.")
        else:
            sentences.append(f"eBL {r['key']} lists {value} as the site.")
    sentences.append("These catalogue labels alone cannot establish a findspot.")
    return dict(kind="provenience_difference", readings=values, detail=" ".join(sentences))


def locality_comparisons(folder, checks):
    # The eBL search receipts can repeat the full site. Use only the named
    # fragment. Stream the sorted records together to avoid a second index.
    datasets = ("cdli", "bdtns", "oracc", "ebl", "ebl_supplement", "bdtns_remarks", "istanbul_journals")
    streams = [read(path) for name in datasets if (path := folder / (name + ".jsonl.gz")).is_file()]
    key = itemgetter("source_id")
    previous = ""
    for pid, rows in groupby(merge(*streams, key=key), key=key):
        if pid <= previous:
            raise ValueError(f"Unsorted provenience sources at {pid}")
        previous = pid
        if checks.text_reviews.get(pid, {}).get("conflicting_catalogue"):
            continue
        if issue := locality_issue(rows, checks):
            yield pid, issue


def parallel_editions(folder):
    """A P label and a shared text can coexist with different collection claims."""
    path = folder / "bdtns_remarks.jsonl.gz"
    if not path.is_file():
        return
    expected = {("P135253", "006610"), ("P135253", "007046"), ("P127218", "033461")}
    notes = {(r["source_id"], r["details"]["bdtns"]) for r in read(path)
             if r["source_id"] in ("P135253", "P127218") and r["status"] in ACCEPTED
             and any(x.get("sha256") == "a8e04665a33ac8ea6c3ced9414af96c6f4aa9d87350cdae63d42860e34146a73"
                     for x in r["details"].get("remarks", ()))}
    if notes != expected:
        return
    rows = {r["identifiers"][0]["value"]: r for r in read(folder/"bdtns.jsonl.gz")
            if r["source_id"] == "P135253" and r["status"] in ACCEPTED}
    mercer = rows.get("007046", {})
    if (rows.get("006610", {}).get("object", {}).get("museum_no") == "MRAH O. 0329"
            and "Mercer" in mercer.get("object", {}).get("collection", "")
            and not mercer["object"].get("museum_no")
            and any(p["designation"] == "JSOR 14, p. 47 no. 57" for p in mercer.get("publications", ()))):
        yield "P135253", dict(kind="parallel_edition", bdtns="007046", related=["006610", "033461"],
            detail="BDTNS 007046 links Mercer's JSOR 14 p. 47 no. 57 to this P. Molina lists it in "
                   "parallel with TSDU 104 (BDTNS 006610) and Princeton 1 529 (P127218). "
                   "The Mercer collection and drawing cannot be assigned securely to MRAH O. 0329.")


def reviewed(folder):
    """Two competing readings where an eBL P link alone would be misleading."""
    rows = {r["source_id"]:r for r in read(folder / "ebl.jsonl.gz")
            if r["source_id"] in ("P109116", "P134254")}
    cdli = {r["source_id"]:r for r in read(folder / "cdli.jsonl.gz")
            if r["source_id"] in ("P109116", "P109130")}
    marks = {r["object"]["museum_no"] for r in read(folder / "louvre.jsonl.gz")
             if r["source_id"] == "P109130" and r["status"] == "confirmed"}
    a = rows.get("P109116", {})
    if (cdli.get("P109116", {}).get("object", {}).get("museum_no") == "AO 27567"
            and cdli.get("P109130", {}).get("object", {}).get("museum_no") == "AO 27579"
            and {"AO 27579 A", "AO 27579 B"} <= marks
            and a.get("details", {}).get("AO.27579", {}).get("legacy_publication") == "DAS 405"
            and any(i.get("ebl_number") == "AO.27579" and i["scheme"] == "cdli" and
                    i["value"] == "P109116" for i in a.get("identifiers", ()))):
        yield "P109116", dict(kind="disputed_identifier", scheme="ebl", value="AO.27579",
            other_records=["P109130"], detail="eBL reports P109116 and DAS 405 for AO.27579. "
            "CDLI gives AO 27567 for P109116. Louvre AO 27579 A and B correspond to P109130.")
    b = rows.get("P134254", {})
    disputed = {i["value"] for r in read(folder / "bdtns.jsonl.gz") if r["source_id"] == "P134254"
                and r["status"] == "candidate" for i in r.get("issues", ())
                if i["kind"] == "bdtns_assignment_conflict"}
    for i in b.get("identifiers", ()):
        if i.get("ebl_number") and i["scheme"] == "bdtns" and i["value"] in disputed:
            yield "P134254", dict(kind="disputed_identifier", scheme="ebl", value=i["ebl_number"],
                bdtns=i["value"], detail="The eBL fragment cites the disputed LB 142 assignment. "
                "BDTNS separates the two records cited under this inventory.")


def build(folder):
    checks = Cautions.from_sources(folder, include_concordance=False)
    keys, registrations = authorities(folder, checks)
    issues, components = defaultdict(list), defaultdict(list)
    for pid, issue in secondary_keys(read(folder / "bdtns.jsonl.gz"), keys, registrations):
        issues[pid].append(issue)
    for pid, item in parts(read(folder / "ebl_supplement.jsonl.gz")):
        (issues if "kind" in item else components)[pid].append(item)
    for pid, item in named_components(folder, checks):
        components[pid].append(item)
    for pid, issue in competing_objects(read(folder / "bdtns.jsonl.gz"), checks):
        issues[pid].append(issue)
    for pid, issue in epsd_comparisons(folder, checks):
        issues[pid].append(issue)
    for pid, issue in locality_comparisons(folder, checks):
        issues[pid].append(issue)
    for pid, issue in date_comparison.comparisons(folder, checks):
        issues[pid].append(issue)
    for pid, issue in reviewed(folder):
        issues[pid].append(issue)
    for pid, issue in parallel_editions(folder):
        issues[pid].append(issue)
    for pid in sorted(set(issues) | set(components)):
        yield compact(dict(source="concordance", source_id=pid, status="asserted",
            basis="Comparison of records linked by inventory, registration or explicit external identifiers",
            scope="cross_check", issues=sorted(issues[pid], key=encode),
            details=compact(dict(component_identifiers=distinct_parts(components[pid])))))


if __name__ == "__main__":
    folder = ROOT / "evidence"
    records = list(build(folder))
    print(write(folder / "concordance.jsonl.gz", records),
          Counter(i["kind"] for row in records for i in row.get("issues", ())))
