"""Index named museum cases and joins, including parts listed under one P.

The primary BM pass starts with the tablet's catalogue identifiers. Here
we start with the other direction of an explicit museum statement. A
matching stem, or the presence of a suffix, is never enough to make a link.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from pathlib import Path
import re

from . import bm, bm_catalogues, bm_rdf
from ..common import ROOT, compact, read, write

# The inventory number can be followed by a spaced suffix ("13949 a").
# Consume the letter as a whole word, never as the beginning of "and".
NUMBER = r"(?:BM )?(\d{5,6}(?:[ ,]?[a-z](?!\w))?)(?!\w)"
FIRST = re.compile(
    r"(?P<phrase>\bnot (?:the )?(?:case of (?:tablet )?|envelope for tablet )|"
    r"\bcase of |\benvelope for tablet |\bjoined to ?|\bjoin(?:ed)? \+|"
    r"\bpart of same tablet as |\bcast from a mould of the same Ur III tablets? as )" + NUMBER, re.I)
MORE = re.compile(r"(?:, | and |\+)" + NUMBER, re.I)
CAST_COMPARISON = re.compile(
    r'\bcast from a mou?ld of an Ur III tablet\b[^.;="\n]{0,120} = ' + NUMBER, re.I)
SOURCE = "PX_physical_description"
SEAL = re.compile(r"\bsame seal as on " + NUMBER, re.I)


def statements(description):
    """Retain the literal number, including the suffix. Do not copy the prose."""
    for match in FIRST.finditer(description):
        phrase = match["phrase"].lower()
        kind = ("rejected_envelope" if phrase.startswith("not ") else
                "case_of" if phrase.startswith(("case", "envelope")) else
                "cast_from_same_tablet" if phrase.startswith("cast") else "joined_to")
        yield kind, match[2]
        if kind in ("case_of", "rejected_envelope"):
            continue
        end = match.end()
        while item := MORE.match(description, end):
            yield kind, item[1]
            end = item.end()
    for match in CAST_COMPARISON.finditer(description):
        yield "cast_comparison", match[1]


def inventory(mark):
    return bm.inventory(mark.replace(" ", ""))


def one(values):
    if len(values) == 1:
        return next(iter(values))


def graph(archive, wanted, extra=()):
    """Read the selected department once for references, then the named objects."""
    ids = set(extra)
    with gzip.open(archive, "rb") as file:
        for line in file:
            if b"PX_physical_description>" not in line:
                continue
            key, _, statement = line.partition(b"> ")
            if not key.startswith(b"<" + bm_rdf.OBJECT.encode()) or not re.search(rb"\d{5,6}", statement):
                continue
            text = statement.decode("utf-8")
            if SEAL.search(text) or any(re.match(r"\d+", n)[0] in wanted or inventory(n) in wanted
                                        for _, n in statements(text)):
                ids.add(key.split(b"/")[-1])
    return bm_rdf.values(archive, ids)


def anchors(folder):
    """Only unambiguous, accepted readings can identify an endpoint."""
    numbers, owners, registrations = (defaultdict(set) for _ in range(3))
    pairs = set()
    for name in ("bm", "british_review", "cdli", "bdtns"):
        for row in read(folder / f"{name}.jsonl.gz"):
            pid = row["source_id"]
            if row["status"] not in ("confirmed", "asserted"):
                continue
            obj = row.get("object", {})
            mark = obj.get("museum_no", "")
            if name == "bdtns" and row.get("details", {}).get("object_type") == "Tablet and Envelope":
                if m := re.fullmatch(r"BM 0*(\d{5,6})", mark):
                    pairs.add((pid, m[1]))
            for item in row.get("identifiers", []):
                if item.get("status", "asserted") not in ("confirmed", "asserted"):
                    continue
                if item["scheme"] == "bm" and name in ("cdli", "bdtns"):
                    registrations[pid, item["value"]].add(name)
                if item["scheme"] == "bm_rdf" and row["status"] == "confirmed":
                    owners[item["value"]].add(pid)
                    if number := bm.inventory(mark):
                        numbers[number].add(pid)
    return numbers, owners, registrations, pairs


def observation(pid, key, relation):
    return dict(source="bm", source_id=pid, url=bm_rdf.OBJECT + key, status="asserted",
                basis="Explicit reference to the numbered object in the 2014 BM description",
                details=dict(credit=bm.CREDIT, edition="2014", scope="component"),
                relations=[relation])


def identify(record, key, table, reg, witnesses, book, exports, *, case_link=True):
    obj, details = bm.source(table)
    record.update(status="confirmed", object=obj, publications=bm.references(table),
                  identifiers=[dict(scheme="bm_rdf", value=key, url=bm_rdf.OBJECT + key)])
    details.update(case_link=case_link, registration_sources=sorted(witnesses))
    if witnesses:
        url = bm.CURRENT + reg
        record.update(url=url)
        record["identifiers"].append(dict(scheme="bm", value=reg, url=url))
    for value in table.get("codexid", ()):
        record["identifiers"].append(dict(scheme="bm_codexid", value=value))
    record["details"].update(bm.prune(details))
    record["issues"] = bm.museum_flags(table)
    bm_catalogues.add_edition(record, bm_catalogues.locate(
        book, bm.inventory(obj["museum_no"]), obj["accession_no"]))
    bm.supplement(record, exports)


def listed_components(rows, numbers):
    """Unassigned, explicitly numbered pieces with their own BDTNS museum link."""
    for row in rows:
        if row["status"] != "confirmed":
            continue
        obj = row.get("object", {})
        marks = obj.get("museum_no", "").split(" + ")
        regs = obj.get("accession_no", "").split(" + ")
        if len(marks) < 2 or not all(re.fullmatch(r"BM \d+|\d+ unnumb\. frg\.", m) for m in marks):
            continue
        pid = row["source_id"]
        parts = [bm.inventory(m[3:]) for m in marks if m.startswith("BM ")]
        if not any(numbers.get(n) == {pid} for n in parts):
            continue
        bdtns = one([i["value"] for i in row.get("identifiers", ()) if i["scheme"] == "bdtns"])
        if not bdtns:
            continue
        for n in parts:
            if not numbers.get(n):
                yield pid, n, bdtns, regs


def extra_objects(archive, listed, paired=()):
    missing = {n for _, n, _, _ in listed}
    for pair in paired:
        missing.update((pair["number"], pair["number"] + "a"))
    if not missing:
        return set()
    return {key.encode() for key, field, value in bm_rdf.identifiers(archive)
            if field == "bigno" and bm.inventory(value) in missing}


def paired_sources(folder):
    """Look for a second registration only when the catalogues actually give it."""
    bdtns = defaultdict(list)
    for r in read(folder / "bdtns.jsonl.gz"):
        pid = r["source_id"]
        obj, d = r.get("object", {}), r.get("details", {})
        mark = re.fullmatch(r"BM 0*(\d{5,6})\+A", obj.get("museum_no", ""))
        if (mark and r["status"] == "confirmed" and d.get("linked_p_ids") == [pid]
                and d.get("cdli_external_key") and obj.get("accession_no")):
            fragment = any(i["scheme"] == "ebl" and i["value"] == "BM." + mark[1] + ".A"
                           and i.get("status", "asserted") in ("confirmed", "asserted")
                           for i in r.get("identifiers", ()))
            bdtns[pid].append((mark[1], obj["accession_no"], d["cdli_external_key"], fragment))
    cdli = {r["source_id"]:r["object"] for r in read(folder / "cdli.jsonl.gz")
            if r["source_id"] in bdtns and r["status"] == "confirmed"}
    ebl = {}
    # Only use primary eBL fragments. The supplemental index is itself
    # checked against the results of this pass.
    for r in read(folder / "ebl.jsonl.gz"):
        pid = r["source_id"]
        if pid in bdtns and r["status"] == "confirmed" and r.get("object"):
            obj = r["object"]
            if obj.get("museum_no") and obj.get("accession_no"):
                ebl[pid, obj["museum_no"]] = obj["accession_no"]
    for r in read(folder / "bm.jsonl.gz"):
        pid = r["source_id"]
        if pid not in cdli or r["status"] != "confirmed" or len(bdtns[pid]) != 1:
            continue
        n, acc, bid, fragment = bdtns[pid][0]
        obj = r.get("object", {})
        reg = obj.get("accession_no", "")
        if (obj.get("museum_no") != n or "tablet" not in obj.get("object_type", ())
                or not re.fullmatch(r"BM 0*" + n, cdli[pid].get("museum_no", ""))
                or not re.fullmatch(r"\d{4},\d{4}\.\d+", reg)):
            continue
        separate = ebl.get((pid, "BM." + n)) == reg + ".A"
        if acc == reg + "+a" or (acc == reg and separate):
            yield dict(pid=pid, number=n, registration=reg, bdtns=bid, reported=acc,
                       combined=cdli[pid].get("artifact_type") == "tablet & envelope",
                       ebl_component=fragment, ebl_accession=separate)


def paired_components(tables, links, book, exports, pairs):
    """Verify both numbered subjects. A letter alone never identifies a case."""
    numbers, owners, registrations, _ = links
    keyed = defaultdict(set)
    for k, table in tables.items():
        if mark := one(table.get("bigno", ())):
            keyed[bm.inventory(mark)].add(k)
    for pair in pairs:
        pid, n, reg = pair["pid"], pair["number"], pair["registration"]
        base = one(keyed[n])
        if (not base or owners.get(base) != {pid} or numbers.get(n) != {pid}
                or tables[base].get("regno") != [reg] or numbers.get(n + "a")):
            continue
        route = bm.locator(reg + ".a")
        witnesses = registrations.get((pid, route), set())
        if "bdtns" not in witnesses and not pair["ebl_accession"]:
            continue
        details = dict(credit=bm.CREDIT, edition="2014", scope="component", bdtns=pair["bdtns"],
                       tablet_subject=base, component_registration=route, bdtns_accession=pair["reported"])
        if pair["ebl_accession"]:
            details.update(ebl_number="BM." + n, ebl_accession=reg + ".A")
        if not keyed[n + "a"]:
            if (pair["combined"] and "bdtns" in witnesses and
                    any(re.search(r"\btablet in (?:unopened )?case\b", s, re.I)
                        for s in tables[base].get(SOURCE, ()))):
                yield dict(source="bm", source_id=pid, status="asserted", url=bm_rdf.OBJECT + base,
                           basis="BM reports a tablet in a case. The second BDTNS link concerns "
                                 "a component. No separate 2014 museum subject was identified.",
                           details=details)
            continue
        key = one(keyed[n + "a"])
        if not key or owners.get(key) or tables[key].get("regno") != [reg + ".a"]:
            continue
        table = tables[key]
        # Leave numbered, rejected or conflicting cases to the explicit
        # references pass. A tablet fragment does not imply a case.
        case = table.get("Object type") == ["tablet case"]
        if not case and not (pair["ebl_component"] and witnesses == {"cdli", "bdtns"}
                             and table.get("Object type") == ["tablet"]
                             and table.get(SOURCE) == ["Clay tablet. Fragment"]):
            continue
        if any(re.search(r"\b(?:not|of (?:tablet )?\d{5,6})\b", s, re.I) for s in table.get(SOURCE, ())):
            continue
        row = dict(source="bm", source_id=pid, details=details, url=bm_rdf.OBJECT + key,
                   basis="BDTNS gives the combined inventory. The separately reported registration "
                         "and lettered mark identify a distinct object in the 2014 BM catalogue.")
        identify(row, key, table, route, witnesses, book, exports, case_link=case)
        if not witnesses:
            row["identifiers"].append(dict(scheme="bm", value=route, source_object=key,
                resolver_status="unverified", basis="2014 BM registration corroborated by the eBL accession"))
        if not pair["combined"]:
            row["status"] = "candidate"
            row.setdefault("issues", []).append(dict(kind="source_inventory_conflict", value="BM " + n + "a",
                detail="BDTNS lists the lettered part and BM identifies a case. "
                       "The CDLI object type is tablet, so the case association remains uncertain."))
        yield compact(row)


def shared_seals(tables, key):
    """A reciprocal BM report supports a seal comparison, never a join."""
    obj = tables[key]
    mark = one(obj["bigno"])
    for text in obj.get(SOURCE, ()):
        for ref in SEAL.finditer(text):
            raw = ref[1]
            partners = [(k, other) for k, table in tables.items() if k != key and
                        one(table.get("bigno", ())) == raw for other in table.get(SOURCE, ())
                        if any(m[1] == mark for m in SEAL.finditer(other))]
            if match := one(partners):
                partner, reverse = match
                yield dict(kind="same_seal_report", status="asserted", identity_merge=False,
                           origin_bm=mark, target_bm=raw, target="BM " + raw, target_scheme="bm_inventory",
                           source_field=SOURCE, source_object=key, target_object=partner,
                           partner_url=bm_rdf.OBJECT + partner, reciprocal_report=True,
                           description_sha256=sha256(text.encode()).hexdigest(),
                           counterpart_sha256=sha256(reverse.encode()).hexdigest())


def additional(tables, links, book, exports, listed):
    numbers, owners, registrations, _ = links
    for pid, number, bdtns, regs in listed:
        if numbers.get(number):
            continue
        for key, table in tables.items():
            if owners.get(key) or one(table.get("bigno", ())) != number:
                continue
            reg = one(table.get("regno", ()))
            if not reg or reg not in regs or not (url_key := bm.locator(reg)):
                continue
            if "bdtns" not in registrations.get((pid, url_key), ()):
                continue
            row = dict(source="bm", source_id=pid,
                       basis="BDTNS lists this component by inventory, registration and museum link. "
                             "Both numbers agree with the 2014 BM catalogue.",
                       details=dict(credit=bm.CREDIT, edition="2014", scope="component", bdtns=bdtns),
                       relations=list(shared_seals(tables, key)))
            identify(row, key, table, url_key, {"bdtns"}, book, exports, case_link=False)
            yield compact(row)


def subjects(tables, numbers):
    for key, table in sorted(tables.items()):
        mark = one(table.get("bigno", ()))
        if not mark or not (number := bm.inventory(mark)):
            continue
        for description in table.get(SOURCE, ()):
            for kind, raw in statements(description):
                target = inventory(raw)
                pid = one(numbers.get(target, ()))
                if not pid or target == number:
                    continue
                yield key, number, pid, dict(
                    kind=kind, target=pid, origin_bm=mark, target_bm=raw,
                    source_field=SOURCE, source_object=key, identity_merge=False,
                    description_sha256=sha256(description.encode()).hexdigest(), status="asserted")


def records(tables, links, book, exports):
    numbers, owners, registrations, pairs = links
    # A join partner may itself be an envelope. Resolve the explicit
    # cases before considering joins between their fragments.
    facts = list(subjects(tables, numbers))
    for key, number, pid, edge in facts:
        if edge["kind"] != "case_of":
            continue
        target = inventory(edge["target_bm"])
        assigned = one(owners.get(key, ()))
        if assigned and assigned != pid and number.isdecimal():
            continue  # The primary BM pass already recorded this cross-P link.
        row = observation(assigned or pid, key, edge)
        reg = bm.locator(one(tables[key].get("regno", ())) or "")
        evidence = registrations.get((pid, reg), set())
        lettered = bool(target and re.fullmatch(re.escape(target) + r"[a-z]", number))
        if lettered and reg and (
                assigned or evidence or (pid, target) in pairs):
            if not assigned:
                if owners.get(key) or numbers.get(number):
                    continue
                row["basis"] = ("The BM names the tablet inside this lettered case. "
                                "The registration is supplied for this P." if evidence else
                                "The BM names this tablet and BDTNS lists a tablet and envelope.")
                identify(row, key, tables[key], reg, evidence, book, exports)
                numbers[number].add(pid)
                owners[key].add(pid)
            yield compact(row)
        elif not number.isdecimal():
            # A different numeric stem might be a catalogue error, or
            # the correct case can have an independent inventory number.
            # Do not transfer a case's identifiers to the named tablet.
            row["status"] = edge["status"] = "candidate"
            warning = ("bm_case_unassigned", "No independent case registration or tablet and envelope record.") if lettered else (
                "bm_case_number_difference", "The case and tablet numbers differ. Check the BM description.")
            row["issues"] = [dict(kind=warning[0], value=edge["origin_bm"], other=edge["target_bm"],
                                  target=pid, object=key, detail=warning[1])]
            if not assigned:
                edge.update(target="BM " + edge["origin_bm"], kind="has_case", target_scheme="bm_inventory")
            elif assigned != pid:
                # The primary pass retains the statement. This row
                # qualifies that same observation in the lookup index.
                row.pop("relations")
            yield row

    rest = [item for item in subjects(tables, numbers) if item[3]["kind"] != "case_of"]
    joins = {(bm.inventory(mark), inventory(raw)) for table in tables.values()
             if (mark := one(table.get("bigno", ())))
             for text in table.get(SOURCE, ()) for kind, raw in statements(text)
             if kind == "joined_to"}
    added = set()
    for key, number, pid, edge in rest:
        assigned = one(owners.get(key, ()))
        # A denial and an equals sign in a cast description each concern
        # two independently identified records. Neither assigns components.
        if edge["kind"] in ("rejected_envelope", "cast_comparison"):
            if assigned and assigned != pid and one(numbers.get(number, ())) == assigned:
                row = observation(assigned, key, edge)
                row["details"]["scope"] = "record"
                yield row
            continue
        if assigned and assigned != pid:
            continue
        row = observation(pid, key, edge)
        if not assigned:
            if edge["kind"] == "cast_from_same_tablet":
                # A different cast from the same mould is not a second
                # identifier of the local item or a cast of the local item.
                row["details"]["scope"] = "related"
                edge.update(target="BM " + edge["origin_bm"], target_scheme="bm_inventory")
            else:
                reg = bm.locator(one(tables[key].get("regno", ())) or "")
                evidence = registrations.get((pid, reg), set())
                if (not evidence or not reg or numbers.get(number) or owners.get(key)
                        or (inventory(edge["target_bm"]), number) not in joins):
                    continue
                row["basis"] = "Reciprocal BM join descriptions and a registration supplied for this P"
                identify(row, key, tables[key], reg, evidence, book, exports)
                numbers[number].add(pid)
                owners[key].add(pid)
                added.add((pid, number, inventory(edge["target_bm"])))
        yield compact(row)
    if added:
        # A partner newly assigned above could not be a target on the
        # first pass. Preserve its reciprocal witness without growing the
        # set of assigned objects by transitivity.
        for key, number, pid, edge in subjects(tables, numbers):
            if (edge["kind"] == "joined_to" and one(owners.get(key, ())) == pid and
                    (pid, inventory(edge["target_bm"]), number) in added):
                yield observation(pid, key, edge)


def verify_pairs(archive, data):
    """Recheck each new number against all department W identifier labels."""
    expected = {}
    for row in data:
        if not (obj := row.get("object")):
            continue
        key = row["identifiers"][0]["value"]
        expected["bigno", obj["museum_no"]] = key
        expected["regno", obj["accession_no"]] = key
    owners = defaultdict(set)
    for key, field, value in bm_rdf.identifiers(archive):
        if (field, value) in expected:
            owners[field, value].add(key)
    for identifier, key in expected.items():
        if owners[identifier] != {key}:
            raise ValueError(f"Check BM identifier {identifier} on {key}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, default=ROOT/"evidence")
    args = parser.parse_args()
    links = anchors(args.evidence)
    archive = bm_rdf.acquire(args.cache)
    listed = list(listed_components(read(args.evidence / "bdtns.jsonl.gz"), links[0]))
    pairs = list(paired_sources(args.evidence))
    tables = graph(archive, links[0], extra_objects(archive, listed, pairs))
    exports = bm.current_exports(bm.acquire(args.cache), tables)
    book = bm_catalogues.index(args.cache)
    data = list(records(tables, links, book, exports))
    data.extend(additional(tables, links, book, exports, listed))
    data.extend(paired_components(tables, links, book, exports, pairs))
    verify_pairs(archive, data)
    print(write(args.evidence/"bm_components.jsonl.gz", data),
          Counter(r["kind"] for row in data for r in row.get("relations", ())),
          sum("object" in r for r in data), "new component descriptions")


if __name__ == "__main__":
    main()
