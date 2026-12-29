"""Recheck explicit eBL targets from BDTNS and traditional reference searches.

This is the residual set after the primary eBL import. Keep links to other
objects, unlisted keys and conflicting lettered components out of the accepted
concordance unless separate evidence for that association warrants it.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import quote

from ..common import ROOT, compact, read, write
from . import ebl


def remaining(folder):
    main = defaultdict(set)
    for row in read(folder / "ebl.jsonl.gz"):
        for i in row["identifiers"]:
            if i["scheme"] == "ebl":
                main[i["value"]].add(row["source_id"])
    extra = {}
    for stem in ("bdtns", "ebl_references"):
        for row in read(folder / f"{stem}.jsonl.gz"):
            pid = row["source_id"]
            for i in row["identifiers"]:
                key = i["value"]
                if i["scheme"] == "ebl" and pid not in main[key]:
                    extra.setdefault((pid, key), []).append(row)
    return main, extra


def checks(folder, cache):
    _, extra = remaining(folder)
    public = set(ebl.loads((cache / "all").read_bytes()))
    seen = {item["key"] for item in ebl.stored(cache)}
    # Sample the recurrent omitted suffix once, in addition to the complete
    # list of public keys. An unlisted key is not proof of an HTTP error.
    absent = sorted({key for _,key in extra if key not in public and key + ".A" in public})
    controls = {absent[i] for i in (0, len(absent)//2, -1)} if absent else set()
    public.update(controls)
    return {key: pid for pid, key in sorted(extra) if key not in seen and key in public}


def partner_checks(snapshots, pids):
    """One hop from fragments naming a Girsu P number, never a new assignment."""
    for key, snapshot in snapshots.items():
        fragment = snapshot.get("fragment", {})
        pid = fragment.get("externalNumbers", {}).get("cdliNumber")
        if pid not in pids or ebl.number(fragment.get("museumNumber")) != key:
            continue
        for group in fragment.get("joins", []):
            for member in group:
                other = ebl.number(member.get("museumNumber"))
                if other and member.get("isInFragmentarium") and other not in snapshots:
                    yield other, pid


def component_key(mark, key):
    """Require a letter listed as a component, including an explicit plus sign."""
    m = re.fullmatch(r"BM\.([0-9]+)\.([A-Z])", key)
    return bool(m and re.fullmatch(rf"BM 0*{m[1]}\s*\+\s*{m[2]}", mark, re.I))


def component_checks(folder, cache):
    """Revisit combined marks and lettered parts in the search inventory.

    The search summary supplies the museum number and registration, but
    the separate fragment record is needed for an eBL join group.
    """
    fetched = {row["key"] for row in ebl.stored(cache)}
    for row in read(folder/"ebl_search.jsonl.gz"):
        info = row["details"]
        if row["status"] != "confirmed" or not info.get("bm_registration_checked"):
            continue
        key = next(x["value"] for x in row["identifiers"] if x["scheme"] == "ebl")
        if key in fetched:
            continue
        if info.get("scope") == "component" or re.fullmatch(r"BM\.\d+\.[A-Z]", key):
            yield key, row["source_id"]


def assessment(pid, key, leads, fragment, known):
    """Check the direction of a printed link and the exact registration of a part."""
    ext = fragment.get("externalNumbers") or {}
    direct = ext.get("cdliNumber")
    reasons = []
    authority = {row["identifiers"][0]["value"] for row in leads
                 if row["source"] == "bdtns" and row["status"] in ("asserted", "confirmed")}
    if ebl.number(fragment.get("museumNumber")) != key:
        reasons.append(dict(kind="ebl_number_mismatch", detail=key))
    if direct and direct != pid:
        reasons.append(dict(kind="cdli_mismatch", detail=f"{key} reports {direct}"))
    if authority and ext.get("bdtnsNumber") and ext["bdtnsNumber"] not in authority:
        reasons.append(dict(kind="ebl_bdtns_conflict", value=key, expected=sorted(authority),
                            reported=ext["bdtnsNumber"]))
    accession = ebl.number(fragment.get("accession")) or ""
    matches = known.get((key, accession.casefold()), set())
    if any(other != pid for other, _ in matches):
        reasons.append(dict(kind="ebl_registration_conflict", value=key,
                            records=sorted({other for other,_ in matches})))
    part = (pid, True) in matches or any(
        r["source"] == "bdtns" and r["status"] in ("asserted","confirmed")
        and component_key(r.get("object", {}).get("museum_no", ""), key) for r in leads)
    route = any(i["scheme"] == "bm" and i["value"] == ext.get("bmIdNumber")
                for r in leads if r["source"] == "bdtns" and r["status"] in ("asserted","confirmed")
                for i in r.get("identifiers", ()) if i.get("status", "asserted") in ("asserted","confirmed"))
    scope = "component" if part else "record"
    if reasons:
        return "candidate", scope, "Competing fragment identifier or registration", reasons
    if direct == pid:
        return "confirmed", scope, "Reciprocal eBL P number", []
    if matches:
        return "confirmed", scope, "Matching eBL and British Museum number and full registration", []
    if ext.get("bdtnsNumber") in authority:
        return "asserted", scope, "Reciprocal BDTNS and eBL keys without an eBL P number", []
    if part and route:
        return "asserted", scope, "BDTNS lists the component and the same BM registration as eBL", []
    if any(r["source"] == "ebl_references" and r["status"] in ("asserted", "confirmed")
           and r["details"]["traditional_reference"] in fragment.get("traditionalReferences", ())
           for r in leads):
        return "asserted", scope, "Exact traditional reference on the eBL fragment", []
    return "candidate", scope, "Supplementary link without independent confirmation", [
        dict(kind="ebl_component_unconfirmed", value=key, registration=accession)]


def observation(pid, key, leads, snapshot, public, known, main):
    url = ebl.LANDING + quote(key, safe="")
    info = {"public_inventory": key in public,
            "supplied_by": sorted({row["source"] for row in leads})}
    ids = sorted({row["identifiers"][0]["value"] for row in leads if row["source"] == "bdtns"})
    if ids:
        info["bdtns_leads"] = ids
    if snapshot:
        info.update(compact(dict(api=ebl.API + quote(key, safe=""), http_status=snapshot["status"],
                                 retrieved=snapshot.get("date"))))
    fragment = snapshot.get("fragment") if snapshot else None
    data = {}
    if fragment:
        status, scope, basis, issues = assessment(pid, key, leads, fragment, known)
        info["fragment_sha256"] = sha256(ebl.compact(fragment)).hexdigest()
        # A link to a different P is useful negative evidence. Do not copy
        # that object's bibliographic or physical assertions onto this tablet.
        if any(s["kind"] in ("cdli_mismatch", "ebl_number_mismatch") for s in issues):
            ext = fragment.get("externalNumbers", {})
            info.update(compact(dict(reported_cdli=ext.get("cdliNumber"),
                                     reported_bdtns=ext.get("bdtnsNumber"))))
        else:
            data = ebl.fragment_entry(fragment, key, {})
            info.update(data.pop("details", {}))
            if warning := ebl.case_warning(key, data.get("object", {})):
                issues.append(warning)
                # The lead may be just a +A on the tablet's BDTNS record
                # with a link to the lettered case. Keep direct P matches
                # and independently checked museum registrations separate.
                if scope == "component" and status == "asserted":
                    status = "candidate"
                    disputed = [dict(scheme="ebl", value=key)]
                    disputed.extend(i for i in data.get("identifiers", ()) if i["scheme"] == "bm")
                    for item in disputed:
                        issues.append(dict(kind="disputed_identifier", scheme=item["scheme"], value=item["value"],
                                           detail=f"{key}: {warning['reading']}. Check the proposed case association."))
    else:
        status, scope = "candidate", "record"
        basis = "Published link absent from eBL inventory" if key not in public else "Fragment not retrieved"
        issues = []
        if key not in public:
            issues.append(dict(kind="absent_public_inventory", detail=key))
            if pid in main.get(key + ".A", set()) and key + ".A" in public:
                info["separately_listed_key"] = key + ".A"
        if snapshot and snapshot["status"] == 404:
            issues.append(dict(kind="api_not_found", detail=key))
    if not fragment and key in public and not snapshot:
        return
    data.setdefault("identifiers", []).append(dict(scheme="ebl", value=key, url=url, status=status))
    return compact(dict(**data, source="ebl", source_id=pid, url=url, basis=basis, status=status,
                        details={key: info, "scope": scope}, issues=issues))


def collect(folder, cache):
    from .ebl_index import registrations
    main, extra = remaining(folder)
    public = set(ebl.loads((cache / "all").read_bytes()))
    wanted = {k for _,k in extra}
    snapshots = {r["key"]: r for r in ebl.stored(cache) if r["key"] in wanted}
    known = registrations(r for path in (folder / "bm.jsonl.gz", folder / "bm_components.jsonl.gz")
                          if path.exists() for r in read(path))
    for (pid,key), rows in sorted(extra.items()):
        if row := observation(pid, key, rows, snapshots.get(key), public, known, main):
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="eBL cache directory")
    parser.add_argument("--cdli", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--components", action="store_true",
                        help="include registration-matched component and lettered BM records")
    parser.add_argument("--partners", action="store_true",
                        help="include missing join partners of identified Girsu fragments")
    args = parser.parse_args()
    folder = ROOT / "evidence"
    if args.fetch:
        if not args.cdli:
            parser.error("--fetch requires --cdli")
        pending = checks(folder, args.cache)
        if args.components:
            pending.update(component_checks(folder, args.cache))
        if args.partners:
            snapshots = {r["key"]: r for r in ebl.stored(args.cache)}
            pids = {r["source_id"] for r in read(folder/"girsu.jsonl.gz")}
            pending.update(partner_checks(snapshots, pids))
        if pending:
            ebl.fetch(args.cache, *ebl.inputs(args.cdli), specific=pending)
    data = list(collect(folder, args.cache))
    print(write(folder / "ebl_supplement.jsonl.gz", data),
          Counter((r["status"], r["details"]["scope"]) for r in data))


if __name__ == "__main__":
    main()
