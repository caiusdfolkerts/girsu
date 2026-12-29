"""Cross-source adjudications. Keep all raw evidence and never merge P numbers."""
from __future__ import annotations

from collections import defaultdict
import csv
import json
from pathlib import Path

from ..common import ROOT, compact, encode, read, write
from . import attributions
from .cdli import artifact
from .cdli_gaps import verified_redirects
from .cdli_targets import museum_pointers
from .inventory_review import associations, bm_number, bm_registration
from .publication_review import comparisons, pinches, rosen, suter


def selected(directory, filename, pids):
    return {r["source_id"]:r for r in read(directory / (filename + ".jsonl.gz")) if r["source_id"] in pids}


def ids(row, scheme):
    return {i["value"] for i in row.get("identifiers", ()) if i["scheme"] == scheme}


def pair(a, b, predicate, basis, url, *, issues=None, status="asserted"):
    for left, right in ((a, b), (b, a)):
        yield compact({"source": "reviewed", "source_id": left, "basis": basis,
                       "status": status, "url": url,
                       "relations": [{"kind": predicate, "target": right,
                                      "status": status, "identity_merge": False}],
                       "issues": (issues or {}).get(left)})


def shared_records(directory):
    # The holdings have incompatible P-to-database mappings. Check the
    # published evidence again on each refresh before applying the review.
    a, b = "P142584", "P500235"
    print_row = selected(directory, "museums_pushkin", {b}).get(b, {})
    bdtns = next((r for r in read(directory / "bdtns.jsonl.gz")
                  if r["source_id"] == a and "001529" in ids(r, "bdtns") and
                  r["status"] == "confirmed"), {})
    girsu = selected(directory, "girsu", {a}).get(a, {})
    if ("i2b_219" in ids(print_row, "pushkin") & ids(bdtns, "pushkin")
        and "001529" in ids(print_row, "bdtns") & ids(bdtns, "bdtns")
        and any(r["kind"] == "documentary_alias_only_no_duplicate_transaction" and
                r["target"] == b for r in girsu.get("relations", ()))):
        issues = {pid:[{"kind": "shared_museum_record", "value": "i2b_219",
            "detail": "Pushkin points to P500235 and BDTNS 001529 points to P142584. "
                      "Both cite CTPSM 1 no. 51. The Girsu documentary alias is retained."}]
            for pid in (a, b)}
        yield from pair(a, b, "shared_museum_record",
            "Pushkin I2б 219, BDTNS 001529 and the Girsu documentary alias",
            print_row["url"], issues=issues, status="confirmed")
    a, b = "P110021", "P110050"
    chicago = selected(directory, "american_isac", {a, b})
    uuid = "1e6f9127-449d-47e8-898f-9561ef4e460e"
    if (uuid in ids(chicago.get(a, {}), "isac_uuid") & ids(chicago.get(b, {}), "isac_uuid")
        and chicago[b].get("object", {}).get("museum_no") == "A31840B"
        and any(i["kind"] == "registration_disagreement" for i in chicago[b].get("issues", ()))):
        yield from pair(a, b, "shared_component_reference",
            "ISAC A31840B appears in the compound P110021 inventory. P110050 has unsuffixed A31840.",
            "https://isac-idb.uchicago.edu/id/" + uuid, status="candidate",
            issues={b:[{"kind": "disputed_identifier", "scheme": "isac_uuid", "value": uuid,
                "detail": "The linked component appears under another P number."}]})


def seal_audit(directory):
    missing = defaultdict(list)
    for row in read(directory / "cdli.jsonl.gz"):
        for issue in row.get("issues", ()):
            if issue["kind"] == "cdli_inverse_unobserved":
                missing[row["source_id"]].append(issue)
    for row in read(directory / "cdli_media.jsonl.gz"):
        pid = row["source_id"]
        observed = set(row.get("details", {}).get("rdf_verified_impression_ids", ()))
        support = [event for event in missing.get(pid, ()) if event["link_id"] in observed]
        if support:
            yield {"source": "reviewed", "source_id": pid, "status": "asserted",
                   "url": row["details"]["linked_data"],
                   "basis": "CDLI RDF names both endpoints of the event. The catalogue lacks its inverse link.",
                   "details": {"scope": "cross_check", "matched_events": [
                       {"event": event["link_id"], "target": event["target"]} for event in support]}}


def former_numbers(directory):
    """Report externally issued redirects as such. They do not prove physical identity."""
    inside = {row["source_id"] for row in read(directory / "girsu.jsonl.gz")}
    for old, new, check in verified_redirects(directory, inside):
        yield {"source": "reviewed", "source_id": new, "status": "confirmed",
               "url": artifact(old), "basis": "Direct CDLI redirect to the Girsu P number",
               "details": {"record_check": check, "scope": "historical"},
               "identifiers": [{"scheme": "cdli_former", "value": old, "url": artifact(old)}],
               "relations": [{"kind": "redirected_from", "target": old, "identity_merge": False}]}


def museum_links(directory):
    """Tell a crossed historical catalogue link from a retired P number."""
    links = list(museum_pointers(directory))
    if not links:
        return
    targets = json.loads((directory / "cdli_targets.json").read_bytes())["targets"]
    current = selected(directory, "cdli", {p for _, _, p in links})
    for row, item, target in links:
        pid = row["source_id"]
        record = targets.get(target, {})
        check = record.get("record_check", {})
        if check.get("target") == pid:
            continue  # verified_redirects handles this separately
        cdli = current.get(target, record.get("catalogue", {})).get("object", {})
        museum = row.get("object", {})
        number, other = (bm_number(r.get("museum_no")) for r in (museum, cdli))
        reg = bm_registration(museum.get("accession_no") or "")
        basis = "Historical CDLI number on the British Museum record differs from the catalogue match."
        if number and other and number != other:
            basis = (f"The museum pointer on BM {number} leads to {target}, catalogued as "
                     f"BM {other} by CDLI.")
            if reg and reg == bm_registration(cdli.get("accession_no") or ""):
                basis += f" The registration {reg} agrees but the inventory differs."
        issue = dict(kind="bm_cdli_pointer", detail=basis, value=target,
                     cited_as=item["designation"], target_inventory=cdli.get("museum_no"),
                     target_registration=cdli.get("accession_no"))
        yield dict(source="reviewed", source_id=pid, url=row["url"], status="candidate",
                   basis="Comparison of museum registration and inventory with the linked CDLI entry",
                   details=compact(dict(scope="historical", record_check=check)),
                   identifiers=[dict(scheme="cdli", value=target, url=artifact(target),
                                     status="candidate" if cdli else "unresolved")],
                   issues=[compact(issue)])


def photograph_checks(directory):
    """Keep the exact viewed file and its credit under the source record."""
    entries = json.loads((directory.parent/"inputs/visual_checks.json").read_bytes())
    studied = {r["source_id"] for r in entries}
    source = selected(directory, "cdli_media", studied)
    for item in entries:
        pid = item["source_id"]
        row = source.get(pid)
        if not row:
            continue
        assets = [r for r in row.get("resources", ()) if r["url"] == item["url"]]
        if not assets:
            continue
        asset = assets[0]
        yield dict(source="reviewed", source_id=pid, url=item["url"], status="confirmed",
                   basis="Visual inspection of the CDLI photograph and the physical inventory mark",
                   details=dict(scope="cross_check", credit=asset.get("credit"), rights=asset.get("rights"),
                                observed=item))


def chicago_locator(directory):
    a, b = "P110019", "P110250"
    if not (directory / "relations_culbertson.jsonl.gz").exists():
        return
    ink = {r["source_id"]:r["details"]["observed"]["ink"] for r in photograph_checks(directory)}
    if ink.get(a) != "A31810 / 143" or ink.get(b) != "A32035":
        return
    labelled = selected(directory, "cdli", {a,b})
    appendix = selected(directory, "relations_culbertson", {a})
    if not (a in appendix and any(i.get("target") == b for i in appendix[a].get("relations", ()))
            and any(p["key"] == "cdli:52942" and p.get("reference") == "200"
                    for p in labelled[a]["publications"])):
        return
    yield dict(source="reviewed", source_id=a, status="asserted", url=appendix[a]["url"],
               basis="Barton HLC I pl. 18 no. 143 and III pl. 143 no. 381, compared with both photographs "
                     "and the conflicting inventory and edition at Culbertson 2009, Appendix 1, p. 185.",
               details=dict(scope="cross_check", marks={a: ink[a], b: ink[b]}),
               issues=[dict(kind="disputed_publication", key="cdli:52942", reference="200",
                            target=b, detail="Check NG 2 no. 200. No. 143 and plate 143 denote different "
                                             "tablets. BDTNS places NSGU 200 with HLC 381.")])


def leiden_envelope(directory):
    tablet, group = "P543834", "P134298"
    cdli = selected(directory, "cdli", {tablet, group})
    ebl = selected(directory, "ebl", {tablet}).get(tablet, {})
    if not (cdli.get(tablet, {}).get("object", {}).get("museum_no") == "LB 0414" and
            cdli.get(group, {}).get("object", {}).get("museum_no") == "LB 0270 & 0414" and
            "The envelope of this tablet is LB 0270" in cdli[tablet]["details"].get("cdli_comments", "") and
            "014503" in ids(ebl, "bdtns") and ebl["status"] == "confirmed" and
            any(i["kind"] == "envelope" and i.get("checked") and (
                    i["target"] == "ebl:LB.270" or
                    (i["target"] == group and i.get("target_ebl_number") == "LB.270"
                     and i.get("partner", {}).get("reciprocal")))
                for i in ebl.get("relations", ()))):
        return
    entry = next((r for r in read(directory / "bdtns.jsonl.gz")
                  if r["source_id"] == group and "014503" in ids(r, "bdtns") and
                  r["status"] == "confirmed"), None)
    if not entry or entry["object"].get("museum_no") != "LB 270 & LB 0414":
        return
    yield dict(source="reviewed", source_id=tablet, status="confirmed", url=entry["url"],
               basis="eBL lists the checked envelope LB.270 for LB.414. CDLI identifies the same "
                     "envelope. BDTNS 014503 points to the combined record P134298.",
               relations=[dict(kind="tablet_in_combined_record", target=group,
                               status="confirmed", identity_merge=False)],
               details=dict(ebl_url=ebl["url"], tablet="LB 0414", envelope="LB 0270",
                            scope="component", bdtns="014503"))


def leiden_partner(directory):
    """Keep the exact Leiden component apart from the two unconfirmed cross-links."""
    pid = "P134200"
    cdli = selected(directory, "cdli", {pid}).get(pid, {})
    ebl = selected(directory, "ebl", {pid}).get(pid, {})
    mark = "LB 2291 & LB 2418"
    if (cdli.get("object", {}).get("museum_no") != mark or ebl.get("status") != "confirmed"
            or "LB.2291" not in ids(ebl, "ebl")):
        return
    if not any(r["source_id"] == pid and r["status"] == "confirmed" and "014406" in ids(r,"bdtns")
               and r.get("object", {}).get("museum_no") == mark
               for r in read(directory / "bdtns.jsonl.gz")):
        return
    for relation in ebl.get("relations", ()):
        other = relation.get("partner", {})
        if (relation["kind"] == "envelope" and relation.get("checked") and other.get("reciprocal")
                and relation["target"] == "ebl:LB.2418" and other.get("http_status") == 200
                and other.get("cdli") == "P389995" and other.get("bdtns") == "174124"
                and other.get("cdli_record_status") == 404):
            yield dict(source="reviewed", source_id=pid, url=other["url"], status="asserted",
                       basis="CDLI and BDTNS 014406 name both inventories. eBL links LB.2418 to "
                             "LB.2291 as its envelope in both directions. Check the partner's P and B numbers separately.",
                       identifiers=[dict(scheme="ebl", value="LB.2418", url=other["url"]),
                                    dict(scheme="bdtns", value="174124", status="candidate")],
                       details=dict(scope="component", tablet="LB 2291", envelope="LB 2418",
                                    partner=other))


def corroborated_seals(directory, screens):
    """Require the same numbered text and seal ID in the two CDLI sources."""
    if not screens:
        return
    history = selected(directory, "history", screens)
    current = selected(directory, "cdli", screens)
    carriers = {link["target"] for row in current.values() for link in row.get("relations", ())
                if link["kind"] == "impressed_on"}
    registered = selected(directory, "girsu", carriers | screens.keys())
    for pid, screen in screens.items():
        base = registered.get(pid, {}).get("details", {})
        old, now = history.get(pid, {}), current.get(pid, {})
        digest = base.get("atf", {}).get("numbered_sha256")
        symbol = screen["symbol"]
        if (digest and base.get("registered_sha256") == screen["registered_sha256"]
                and digest == old.get("details", {}).get("atf", {}).get("numbered_sha256")
                and digest == now.get("details", {}).get("inscription", {}).get("profile", {}).get("numbered_sha256")
                and ids(old, "cdli_seal") == ids(now, "cdli_seal") == {symbol}):
            for link in now.get("relations", ()):
                if (link["kind"] == "impressed_on" and link.get("symbol") == symbol
                        and link.get("reciprocal") and link["status"] == "confirmed"):
                    carrier = registered.get(link["target"], {}).get("details", {}).get("registered_sha256")
                    if carrier:
                        yield (pid, link["target"], link["link_id"], carrier), digest


def seal_comparisons(directory):
    path = directory/"seal_sections.jsonl.gz"
    if not path.exists():
        return
    audits = {r["source_id"]:r["details"] for r in read(directory/"edition_audit.jsonl.gz")
              if r["details"]["comparison"] == "low_overlap" or "seal_screen" in r["details"]}
    screens = {pid:d["seal_screen"] for pid,d in audits.items() if "seal_screen" in d}
    confirmed = dict(corroborated_seals(directory, screens))
    flagged = set()
    for row in read(path):
        for item in row["details"].get("observations", ()):
            pid, carrier = item["target"], row["source_id"]
            if (pid not in audits or item.get("scope") == "historical"
                    or item["comparison"] != "same_normalized_sequence"):
                continue
            result = dict(source="reviewed", source_id=pid, url=row["url"],
                          status=item["status"], basis="The registered impression and the registered composite "
                          "agree after removing damage marks. ePSD2 supplies a different reading.",
                          details=dict(scope="cross_check", carrier=carrier, event=item))
            if pid in screens:
                digest = confirmed.get((pid, carrier, item["link_id"], row["details"].get("registered_sha256")))
                if (not digest or item["status"] != "confirmed" or not item.get("matching_ordinals")
                        or item.get("symbol") != screens[pid]["symbol"]):
                    continue
                result["details"].update(numbered_sha256=digest, member_sha256=audits[pid]["member_sha256"])
                # Several carriers may support one warning about the edition.
                if pid not in flagged:
                    flagged.add(pid)
                    result["issues"] = [dict(kind="oracc_low_overlap", value=audits[pid]["project"],
                        reason="divergent_seal_legend", carrier=carrier, link_id=item["link_id"],
                        detail=f"The registered seal legend agrees with the impression on {carrier}. "
                               "The ePSD2 composite shares at most formulaic words. Check the edition.")]
            yield result


# The current CDLI versions of these four registered @seal-only texts have
# variant numbered lines. Each was checked separately against the full ATF.
CDLI_SEAL_READINGS = {
    "P123154": "f6599c72a4b5f8bdb155637575101fb654aaf066416262de12a05c286a1b5531",
    "P128584": "c4c117a996d5f45e78cfc2f44db9b15292a34ce963ac9d4b78aa7ebca95d8bec",
    "P274280": "5f9e33891bd23659976eb4ff6b08180f7adfb952af0c57b90d3c2be383298cba",
    "P274292": "d914f4264d0a9bf02f56f6433f83da54206174af6ff8d2c80a608186d5310e89",
}

# A conflict concerns use of this edition for the named carrier. Neither
# reading decides which seal was impressed, nor creates another event.
LEGEND_CONFLICTS = {
    "P480961": (625249, "P456437", "e35e92dad928e8c28669a79acb7288f3d8236e9c98a482707cf41c613930ddfb",
                "Ur-gu-enna, scribe, son of Lu-dingira", "Lugal-ušumgal, son of Lu-Baba"),
    "P480967": (625261, "P458104", "b940faf83a831ab7fabc2fe34615cc37c6eabe0c802163ba8c377bbf62c93923",
                "Ur-abba, scribe, son of Ba-zi", "Ur-Šulpae, scribe, son of Lu-Nanna, šabra"),
}


def current_event(current, pid, target, event, symbol=None):
    """Check both current endpoints before relying on a specific event."""
    for p, other, kind in ((pid, target, "impression_of"), (target, pid, "impressed_on")):
        row = current.get(p, {})
        if (row.get("details", {}).get("snapshot") != "update" or row.get("status") != "confirmed"
                or not any(link["kind"] == kind and link["target"] == other and link["link_id"] == event
                           and (symbol is None or link.get("symbol") == symbol)
                           and link.get("reciprocal") and link["status"] == "confirmed"
                           for link in row.get("relations", ()))):
            return False
    return True


# A Q listing can concern a second impression, a different text, or a variant
# reading of the same official's title. These decisions are for the specified
# registered witnesses and the pinned ORACC releases alone.
ROYAL_EXEMPLARS = {
    "P110824": ("Q001799", "Q001800", "P458624", "S005914", 39256,
        "8664ae1f0f3eba3ee5a87162bb41007ee88a1f0146f6229e0b44a36f6a8578d2",
        "e0cf7c4f8b7fd6e5c0322f0e272d0d77f0848e0fed3739498df29cf2c2731bec",
        "ePSD2 lists P110824 under Q001799, a vessel inscription in ETCSRI. "
        "The registered seal names Ur-Baba, son of Amar-Suen. CDLI links the impression "
        "to S005914 and ETCSRI lists the exemplar under Q001800."),
    "P114843": ("Q004291", None, "P455505", "S002795", 47151,
        "1915873c9e9dfd4891aa096d8e50c2364931d00965b8df76da31b12a07228264",
        "3cb8b2f50202bd26a62cf048c40601ab4db86a5e1eca709a605308b59ca5a4c0",
        "ePSD2 lists P114843 under Q004291, the royal legend of En-igi-ni-ib-zu. "
        "The sole registered seal on P114843 names Lu-dingira, son of Ur-li, "
        "as does CDLI seal S002795."),
    "P207514": ("Q004341", "Q004342", "P478011", "S005078", 121052,
        "210540cde39ae6958f0147820641c7fc8a7ef6213be2d70e732431b7a926e6e6",
        "4d0c3744bc7715510e6ee5b9f6ce055ce9e1a45060282509aee8ccf866bbfb45",
        "Ur-Lamma’s title differs across readings of the impression. The registered "
        "P207514 reads di?-[ku₅] and notes ensi₂# in the edition. CDLI seal S005078 "
        "reads di-ku₅. ePSD2 Q004341 reads ša₃-tam and ETCSRI Q004342 reads ensi₂."),
}


def royal_exemplars(directory):
    """Assess one listed exemplar at a time, independently of other uses of its Q."""
    wanted = ROYAL_EXEMPLARS.keys() | {case[2] for case in ROYAL_EXEMPLARS.values()}
    registered = selected(directory, "girsu", wanted)
    current = selected(directory, "cdli", wanted)
    editions = selected(directory, "oracc", ROYAL_EXEMPLARS)
    for pid, (q, alternate, seal, symbol, event, digest, legend, text) in ROYAL_EXEMPLARS.items():
        if (registered.get(pid, {}).get("details", {}).get("registered_sha256") != digest
                or not current_event(current, pid, seal, event, symbol)
                or ids(current[seal], "cdli_seal") != {symbol}):
            continue
        seal_text = registered.get(seal, {}).get("details", {}).get("atf", {})
        profile = current[seal]["details"].get("inscription", {}).get("profile", {})
        links = [r for r in current[pid]["relations"] if r["kind"] == "impression_of"]
        if (len(links) != 1
                or not seal_text.get("numbered_sha256") == profile.get("numbered_sha256") == legend):
            continue
        source = editions.get(pid, {})
        project = "epsd2/royal"
        royal = [r for r in source.get("relations", ()) if r["kind"] == "listed_exemplar"
                 and r.get("project") == project]
        if (len(royal) != 1 or royal[0]["target"] != q or royal[0].get("evidence") != "sources"
                or royal[0].get("catalogue_timestamp") != "2022-12-07T16:23:19"
                or not any(r.get("project") == project and r.get("target") == q
                           and r["url"] == royal[0]["url"] and r["kind"] == "annotated_edition"
                           for r in source.get("resources", ()))):
            continue
        etcsri = [r for r in source["relations"] if r.get("project") == "etcsri"
                  and r["kind"] == "listed_exemplar"]
        expected = [(alternate, seal, symbol, "2026-10-15T21:32:42")] if alternate else []
        if [(r["target"], r.get("cdli_composite_id"), r.get("seal_id"), r.get("catalogue_timestamp"))
                for r in etcsri] != expected:
            continue
        kind = "royal_legend_variant" if pid == "P207514" else "royal_exemplar_conflict"
        yield dict(source="reviewed", source_id=pid, status="asserted", url=royal[0]["url"],
                   basis="Registered seal legend compared with the CDLI impression and ORACC royal editions.",
                   details=dict(scope="cross_check", registered_sha256=digest, seal_numbered_sha256=legend),
                   issues=[compact(dict(kind=kind, project=project, target=q, etcsri=alternate,
                                        seal=seal, symbol=symbol, link_id=event, detail=text))])


def legend_conflict(pid, project, current, registered):
    if pid not in LEGEND_CONFLICTS:
        return
    event, target, digest, carrier_text, seal_text = LEGEND_CONFLICTS[pid]
    if not current_event(current, pid, target, event):
        return
    seal = registered.get(target, {}).get("details", {}).get("atf", {})
    profile = current[target]["details"].get("inscription", {}).get("profile", {})
    if seal.get("numbered_sha256") == profile.get("numbered_sha256") == digest:
        return dict(kind="oracc_seal_legend_conflict", value=project, link_id=event,
                    seal=target, numbered_sha256=digest,
                    detail=f"ePSD2 reads {carrier_text}. CDLI event {event} points to {target}, "
                           f"whose registered legend reads {seal_text}. Check the edition against the impression.")


def registered_legend(pid, base, section, registered, current):
    digest = base.get("registered_sha256")
    lines = base.get("atf", {})
    if not digest or not lines.get("numbered_sha256"):
        return
    if (digest == section.get("registered_sha256")
            and sum(s["numbered_lines"] for s in section["sections"]) == lines.get("numbered_lines")):
        return "All registered numbered lines fall in @seal sections."
    if pid != "P128382" or digest != "38d71e8699145b016c29ae501080a0af4208507a601932acfb8907a1c8ad7ef2":
        return
    target = registered.get("P455254", {}).get("details", {}).get("atf", {})
    if (lines["numbered_sha256"] == target.get("numbered_sha256")
            and current_event(current, pid, "P455254", 74005)):
        return "All three registered lines under @obverse match the seal legend on P455254."


def seal_only_editions(directory):
    """Distinguish numbered readings of impressions from the carrier text.

    The check applies to each edition independently. Structural counts come
    from the complete ATF or CDL and its non-overlapping sections. Unmarked
    readings require a reviewed member and its specific BDTNS witness.
    """
    def cases(name):
        with Path(__file__).with_name(name).open(encoding="utf-8") as stream:
            return {r["source_id"]:r for r in csv.DictReader(stream, delimiter="\t")}

    unmarked = cases("seal_readings.tsv")
    coverage = cases("edition_coverage.tsv")
    bdtns = {}
    for row in read(directory/"bdtns.jsonl.gz"):
        pid, d = row["source_id"], row["details"]
        case = unmarked.get(pid)
        if (case and row["status"] == "confirmed" and d.get("linked_p_ids") == [pid]
                and ids(row, "bdtns") == {case["bdtns"]} and d.get("sha256") == case["bdtns_sha256"]
                and d.get("oracc_link") and d.get("seal") == "S"
                and (pid == "P128382" or d.get("display_counts", {}).get("seal", {}).get("alphanumeric_rows")
                     or any(c.get("role") == "Transliteration of seal" for c in d.get("contributors", ())))):
            bdtns[pid] = d
    atf = {r["source_id"]:r["details"] for r in read(directory/"seal_sections.jsonl.gz")
           if any(part["forms"] for part in r["details"].get("sections", ()))}
    cdl = {}
    for row in read(directory/"specialist_seals.jsonl.gz"):
        d = row["details"]
        parts = [part for part in d["portions"] if part["role"] == "seal_section"]
        if any(part["words"] for part in parts):
            cdl[row["source_id"]] = (d, parts)
    wanted = atf.keys() | cdl.keys() | bdtns.keys() | coverage.keys()
    check = wanted | {v[1] for v in LEGEND_CONFLICTS.values()} | {"P455254"}
    registered = selected(directory, "girsu", check)
    current = selected(directory, "cdli", check)
    editions = selected(directory, "edition_audit", wanted)
    for pid in sorted(wanted):
        base = registered.get(pid, {}).get("details", {})
        lines = base.get("atf", {})
        digest = base.get("registered_sha256")
        evidence = editions.get(pid, {})
        ed = evidence.get("details", {})
        project = ed.get("project")
        data = dict(scope="cross_check", seal_only=[])
        basis, issues = [], []
        if reason := registered_legend(pid, base, atf.get(pid, {}), registered, current):
            basis.append(reason)
            data["seal_only"].append("girsu")
            data.update(registered_sha256=digest, numbered_sha256=lines["numbered_sha256"])
            now = current.get(pid, {}).get("details", {})
            profile = now.get("inscription", {}).get("profile", {})
            if now.get("snapshot") == "update" and profile.get("headers") == [pid] and profile.get("sha256"):
                if profile.get("numbered_sha256") == data["numbered_sha256"]:
                    basis.append("The CDLI numbered lines agree.")
                elif profile["sha256"] == CDLI_SEAL_READINGS.get(pid):
                    basis.append("The current CDLI ATF also has numbered lines only under @seal.")
                else:
                    profile = None
                if profile:
                    data["cdli_sha256"] = profile["sha256"]
                    data["seal_only"].append("cdli")
        if pid in cdl and ed.get("cdl_words"):
            info, parts = cdl[pid]
            if (info["project"] == project and info["archive_member"] == ed["member"]
                    and all(sum(s[key] for s in parts) == ed["cdl_" + key] for key in ("lines", "words"))):
                basis.append("All ePSD2 line starts and words occur on marked seal surfaces.")
                data["seal_only"].append(project)
        if project == "epsd2/admin/ur3" and ed.get("cdl_words"):
            if (pid in bdtns and pid not in cdl and unmarked[pid]["member_sha256"] == ed["member_sha256"]
                    and (pid != "P128382" or "girsu" in data["seal_only"])
                    and (pid != "P205236" or digest == "7aaef56a4f90a82ff435431565d78bca6708701dcf7575ba80e596e56782bcb5")):
                case = unmarked[pid]
                data.update(bdtns=case["bdtns"], bdtns_sha256=case["bdtns_sha256"])
                if case["reading"] == "fragment":
                    note = "BDTNS displays three seal rows. The unmarked ePSD2 reading is fragmentary."
                    data["edition_coverage"] = dict(project=project, note=note)
                    basis.append("The fragment alone does not establish the scope of the reading.")
                else:
                    basis.append("The unmarked ePSD2 reading contains only the legend, with " + case["reading"] + ".")
                    data["seal_only"].append(project)
                    if conflict := legend_conflict(pid, project, current, registered):
                        issues.append(conflict)
            if pid in coverage:
                case = coverage[pid]
                if (case["member_sha256"] == ed["member_sha256"] and digest == case["registered_sha256"]
                        and lines.get("numbered_lines") == ed.get("registered_lines") == int(case["numbered_lines"])
                        and ed["cdl_lines"] == int(case["line_starts"])):
                    data.update(registered_sha256=digest, edition_coverage=dict(project=project, note=case["note"]))
                    basis.append("Registered ATF section marks and archived ePSD2 headings and line starts.")
        if basis:
            if project in data["seal_only"] or "edition_coverage" in data:
                data["member_sha256"] = ed["member_sha256"]
            yield compact(dict(source="reviewed", source_id=pid, status="asserted",
                               url=evidence["url"] if "member_sha256" in data else artifact(pid),
                               basis=" ".join(basis), details=compact(data), issues=issues))


def hanel(directory):
    """Use the chapter body for page locators, the index only for variants."""
    if not (directory / "edition_nsgu.jsonl.gz").is_file():
        return
    doi = "10.1163/9789047402091_005"
    url = "https://doi.org/" + doi
    copy = ("https://www.academia.edu/22450946/A_HISTORY_OF_ANCIENT_NEAR_EASTERN_LAW_BY_H_"
            "ALTENM%C3%9CLLER_ET_AL_whole_volume_")
    # NG 21 on p. 201 is already correctly cited by BDTNS. Only the
    # misleading index pointer on that tablet needs a qualification.
    cases = {
        "P111314": (15, 277063151, "Ist L 06444", ["pp. 201, 202, 204"], "201, 202, 204"),
        "P111540": (21, 276478433, "Ist L 06832", [], "201, 220"),
        "P110818": (22, 276795651, "Ist L 00948", ["p. 201 n. 72", "p. 202 n. 73", "p. 204"],
                    "201, 202 n. 73, 204, 207, 220"),
        "P111342": (28, 276800716, "Ist L 06534", ["p. 207"], None),
    }
    key = "bdtns:B007429"
    for pid, row in selected(directory, "edition_nsgu", cases).items():
        number, link, inventory, references, index = cases[pid]
        data = row["details"]
        if (row["status"] != "confirmed" or data["number"] != number
                or data.get("ng2_link") != dict(source_id=pid, link_id=link)
                or data["cdli_anchor"]["museum_no"] != inventory):
            continue
        issues = []
        if number in (21, 22):
            issues.append(dict(kind="index_locator_difference", key=key, reference="p. 220",
                detail=f"The index on p. 1190 lists p. 220 under NG {number}. "
                       "In §8.4.1 on p. 220, 21–22 are lines of NG 203."))
        if number in (22, 28):
            issues.append(dict(kind="index_locator_difference", key=key, reference="p. 207",
                detail="The index on p. 1190 lists p. 207 under NG 22. "
                       "The passage on redemption of a slave on p. 207 cites NG 28."))
        pubs = [dict(key=key, type="study", status="asserted", url=url, doi=doi,
                     authors="Bertrand Lafont and Raymond Westbrook", year="2003",
                     designation="HANEL", reference=ref, cited_as=f"NG {number}") for ref in references]
        yield compact(dict(source="reviewed", source_id=pid, status="asserted", url=url,
            basis="Lafont and Westbrook, Neo-Sumerian Period (Ur III), compared with the "
                  "index of texts cited on p. 1190 and the numbered edition in NSGU II.",
            details=compact(dict(scope="cross_check", chapter_pages="183–226", volume_url=copy,
                                 index_pages=index, index_page=1190, nsgu_number=number,
                                 ng2_link=data["ng2_link"], edition_url=row["url"])),
            publications=pubs, issues=issues))


def ebl_date_comparisons(directory):
    """Compare one fragment at a time. Never count its search observation twice."""
    from .ebl_dates import AUTHORITY, comparison, different_dynasty, ruler

    fragments = {}
    seen = set()
    for row in read(directory / "ebl.jsonl.gz"):
        keys = [i for i in row["identifiers"] if i["scheme"] == "ebl"]
        if any(row["details"].get(i["value"], {}).get("date") for i in keys):
            seen.add(row["source_id"])
        if row["status"] != "confirmed" or len(keys) != 1 or keys[0]["status"] != "confirmed":
            continue
        key = keys[0]["value"]
        fragment = row["details"][key]
        if fragment.get("fragment_sha256") and fragment.get("date"):
            fragments[row["source_id"]] = (key, keys[0]["url"], fragment)
    search = directory / "ebl_search.jsonl.gz"
    if search.is_file():
        # A search result on its own is insufficient. Here both the full
        # museum number and registration have been checked independently.
        for row in read(search):
            pid = row["source_id"]
            info = row.get("details", {})
            if (pid in seen or row["status"] != "confirmed" or not info.get("date")
                    or not info.get("bm_registration_checked") or not info.get("query_page")):
                continue
            keys = [i for i in row["identifiers"] if i["scheme"] == "ebl"]
            if len(keys) != 1 or keys[0].get("status", row["status"]) != "confirmed":
                continue
            if pid in fragments:
                fragments.pop(pid)
                seen.add(pid)
                continue
            fragments[pid] = (keys[0]["value"], keys[0]["url"], info)
    for pid, row in selected(directory, "cdli", fragments).items():
        key, url, fragment = fragments[pid]
        if row["status"] != "confirmed":
            continue
        date = fragment["date"]
        name = ruler(date)
        label = row["details"].get("dates_referenced")
        direct = bool(fragment.get("fragment_sha256"))
        if dynasty := different_dynasty(fragment):
            code = date["king"]["orderGlobal"]
            issue = dict(kind="ebl_ruler_context", ebl_number=key, ruler=name, order_global=code,
                         dynasty=dynasty, cdli=label, detail=(
                         f"The eBL {key} ruler key {code:g} names {name} ({dynasty}). "
                         "The script field gives Ur III. Check the ruler assignment."))
        elif difference := comparison(fragment, row["details"]):
            field, value = difference
            part = "structured date" if name or field in ("day", "month") else "description"
            if not direct:
                part = "date in the search result"
            issue = dict(kind="ebl_date_comparison", field=field, ebl_number=key, reading=value, cdli=label,
                         detail=f"The eBL {key} {part} gives {value}. CDLI gives {label}.")
        else:
            continue
        yield dict(source="reviewed", source_id=pid, url=url, status="asserted",
                   basis="Comparison of the eBL date fields with the catalogue context",
                   details=compact(dict(scope="cross_check", cdli_url=row["url"],
                                        king_authority=AUTHORITY if name else None,
                                        query_page=fragment.get("query_page"),
                                        fragment_sha256=fragment.get("fragment_sha256"))), issues=[issue])


def qualifications(directory, path=Path(__file__).with_name("qualifications.jsonl")):
    """Apply a reviewed objection only while its cited BDTNS witness agrees.

    The hash covers the attributed note or, for a credit discrepancy without
    a separate note, the complete response. A changed witness requires review.
    """
    cases = {(r["source_id"], r["bdtns"]): r for r in read(path)}
    for dataset in ("bdtns_remarks", "bdtns"):
        for row in read(directory / (dataset + ".jsonl.gz")):
            pid = row["source_id"]
            info = row["details"]
            bid = info["bdtns"] if dataset == "bdtns_remarks" else row["identifiers"][0]["value"]
            case = cases.get((pid, bid))
            if not case or bool(case["remark"]) != (dataset == "bdtns_remarks"):
                continue
            n = case["remark"]
            anchor = next((x for x in info["remarks"] if x["index"] == n), {}) if n else info
            issue = compact(dict(bdtns=bid, remark=n or None))
            details = dict(scope="cross_check", dataset=dataset, sha256=case["sha256"])
            if anchor.get("sha256") == case["sha256"] and row["status"] in ("asserted", "confirmed"):
                issue.update(kind="reviewed_association", detail=case["detail"])
                details["qualifications"] = {k:v for k,v in case.items() if k not in
                    ("source_id", "bdtns", "remark", "detail", "sha256")}
            else:
                issue.update(kind="review_evidence_changed", detail="Recheck the earlier BDTNS objection.")
            yield dict(source="reviewed", source_id=pid, url=row["url"], status="asserted",
                       basis="Specific catalogue designation, inventory or image disputed by a source",
                       details=details, issues=[issue])


def build(directory=ROOT/"evidence"):
    records = [*shared_records(directory), *seal_audit(directory), *former_numbers(directory),
               *attributions.comparisons(directory), *associations(directory),
               *museum_links(directory),
               *photograph_checks(directory), *chicago_locator(directory), *seal_comparisons(directory),
               *seal_only_editions(directory), *royal_exemplars(directory), *hanel(directory),
               *leiden_envelope(directory), *leiden_partner(directory), *ebl_date_comparisons(directory),
               *qualifications(directory),
               *comparisons(directory), *pinches(directory), *rosen(directory), *suter(directory)]
    return write(directory / "reviewed.jsonl.gz", sorted(records, key=lambda x:(x["source_id"], encode(x))))


if __name__ == "__main__":
    print(build())
