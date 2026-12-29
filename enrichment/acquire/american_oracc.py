"""Reconcile alternate ORACC catalogue and edition keys without equating P-numbers."""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile

from . import edition_audit, oracc
from .corpus import Snapshot
from ..common import ROOT, compact, p_number, read, write


INDEX = "epsd2/catalogue"
UR3 = "epsd2/admin/ur3"
OAKK = "epsd2/admin/oakk"
PUL = re.compile(r"PUL Ex 0*([1-9][0-9]*)(A\+B)?")
NISABA = re.compile(r"Nisaba 33, 0*([1-9][0-9]*)(?: & 0*([1-9][0-9]*))?")

# Individually reviewed links beyond Princeton. The four Rosen entries are
# explicit duplicate catalogue entries. YRBC denotes a publication number.
ROSEN = {
    "P114416": ("P519437", "17", "1202", "1199"),
    "P114427": ("P519433", "3", "1198", "1195"),
    "P114429": ("P519438", "18", "1203", "1200"),
    "P114435": ("P519439", "19", "1204", "1201"),
}
COMPONENTS = {
    "P204817": ("P204818", "BM 028076 & BM 028076A", "BM 028076A"),
    "P380235": ("P413850", "BM 095940", "BM 095940 a"),
}
OTHER_EDITIONS = {
    "P100876": ("P330624", "AAICAB 1/4, Bod S 564", "Bod S 564",
                "The archive and CDLI specify AAICAB 1/4, Bod S 564. BDTNS 001572 lists both P-numbers."),
    "P388391": ("P500165", "Subastas Durán - Ifergan 875304 (unpub.)", "Ifergan 1",
                "The sale designation, date and BDTNS 172943 agree. The ORACC archive records Bonhams 16639, lot 1."),
    "P499281": ("P142585", "CTPSM 1, 006", "PSMFA 0215",
                "CTPSM 1 no. 6 and inventory 215 agree with the Pushkin Museum. Its page cites BDTNS 001530."),
}

# Counterexamples to matching on one inventory or bibliography string.
# No identifier, edition, publication or object is assigned from these.
CONFLICTS = {
    "P480065": ("P480068", UR3, "DMMA AA.TC.66", "AA.TC.66",
                "Both catalogue labels refer to Akkadica 135 no. 1. The alternate edition opens with "
                "144 cattle, matching Niederreiter p. 80 no. 4, Objet-Mandel-99. The printed no. 1 "
                "on pp. 74–76 is a different transaction."),
    "P111741": ("P214850", OAKK, "Ist L 09530", "Ist L 09530",
                "The alternate Old Akkadian entry cites ITT 5, 09356. The Girsu tag is ITT 5, 09530, "
                "also NG 2 no. 216."),
    "P377959": ("P213013", OAKK, "BM 086278 ?", "BM 086278",
                "The questioned CDLI mark also occurs on an Old Akkadian entry for CT 50, 107. "
                "The direct ePSD2 entry for the Girsu record gives BM 086279."),
    "P116013": ("P116012", UR3, "CB 09", "CB 09",
                "MVN 10 no. 246 and no. 245 share the catalogue mark but have different BDTNS numbers, "
                "dates and inscriptions."),
    "P226529": ("P222382", INDEX, "Ist EŞEM 00420", "Ist EŞEM 00420",
                "The alternate entry describes an Early Dynastic inscription of Ur-Nanshe. "
                "The corpus entry describes a cone of Šulgi."),
    "P226535": ("P222511", INDEX, "Ist EŞEM 00490", "Ist EŞEM 00490",
                "The alternate entry describes an Early Dynastic inscription of Enmetena. "
                "The corpus entry describes a canephor of Šulgi."),
    "P226950": ("P232550", INDEX, "TG 1027", "TG 1027",
                "The excavation number recurs on a Gudea cone of uncertain inventory. "
                "The corpus entry describes a cone of Šulgi."),
}


def extract_catalogue(archive, project, wanted):
    """Stream the pinned, indented JSON member with bounded memory."""
    data = {}
    with archive.open(f"{project}/catalogue.json") as src:
        header = bytearray()
        for line in src:
            if line == b'  "members": {\n':
                break
            header.extend(line)
            if len(header) > 8192:
                raise ValueError(f"Unknown ORACC catalogue layout for {project}")
        meta = oracc.loads(bytes(header) + b'"members": {}}')
        if meta["project"] != project or "CC0" not in meta["license"]:
            raise ValueError(f"Unexpected project or rights statement for {project}")
        buf = b""
        # A top-level member ends on the four-space indented closing brace.
        # Restrict parsing to the named cases and Princeton inventories.
        while chunk := src.read(524288):
            parts = (buf + chunk).split(b"\n    }")
            buf = parts.pop()
            for block in parts:
                head, sep, body = block.lstrip(b",\r\n ").partition(b": {")
                if not sep or not re.fullmatch(rb'"P[0-9]{6,}"', head):
                    continue
                q = head[1:-1].decode("ascii")
                if q not in wanted and b'"museum_no": "PUL Ex ' not in block:
                    continue
                item = oracc.loads(b"{" + body + b"}")
                if q in data or q != item["id_text"]:
                    raise ValueError(f"Invalid catalogue key {q}")
                data[q] = item
    return meta["UTC-timestamp"], data


def registered(repository, wanted):
    originals = {}
    for row in Snapshot(repository).rows("originals"):
        p = row["source_id"]
        if p in wanted and row["kind"] == "registered":
            raw = base64.b64decode(row["original_bytes_b64"], validate=True)
            if sha256(raw).hexdigest() != row["sha256"] or p in originals:
                raise ValueError(f"Check registered original for {p}")
            originals[p] = edition_audit.registered(raw.decode())
    return originals


def line_groups(doc):
    """Keep actual line locators, including column, edge and seal boundaries."""
    groups = []
    stack = list(reversed(doc["cdl"]))
    obj, face, column, section = None, None, None, None
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.get("cdl", [])))
        kind = node.get("type")
        if kind == "object":
            obj, face, column, section = node.get("subtype"), None, None, None
        elif kind == "surface":
            face, column, section = node.get("subtype"), None, None
        elif kind == "column":
            column, section = node.get("n") or node.get("label"), None
        elif kind == "line-start":
            if section is None:
                section = compact(dict(object=obj, face=face, column=column,
                                       first_label=node.get("label"), first_ref=node.get("ref"), lines=0))
                groups.append(section)
            section["lines"] += 1
            section.update(compact(dict(last_label=node.get("label"), last_ref=node.get("ref"))))
    return groups


def entry(q, project, archives, entries, dates, original):
    """Return publication metadata and check the actual CDL word forms."""
    item = entries[project][q]
    url = f"{oracc.HOST}/{project}/{q}"
    facts = {k: item[k] for k in ("designation", "museum_no", "excavation_no", "primary_publication",
             "object_type", "date_of_origin", "provenience", "period", "bdtns_id", "external_id",
             "publication_history") if item.get(k)}
    facts.update(oracc_key=project + "/" + q, url=url, catalogue_timestamp=dates[project])
    if project == INDEX:
        return facts, []
    if q in entries[INDEX]:
        other = entries[INDEX][q]
        for k in ("designation", "museum_no", "primary_publication", "date_of_origin", "provenience"):
            if item.get(k) != other.get(k):
                raise ValueError(f"Conflicting ORACC catalogues for {q} at {k}")
        facts.update(index_timestamp=dates[INDEX], index_url=f"{oracc.HOST}/{INDEX}/{q}")
    member = f"{project}/corpusjson/{q}.json"
    body = archives[project].read(member)
    doc = oracc.loads(body)
    stats = oracc.edition_stats(doc, q, project)
    facts.update(edition_timestamp=doc["UTC-timestamp"], member=member, member_sha256=sha256(body).hexdigest(),
                 line_groups=line_groups(doc),
                 text_check=edition_audit.compare(original, edition_audit.edition_lines(doc)))
    if sum(g["lines"] for g in facts["line_groups"]) != stats["lines"]:
        raise ValueError(f"Check ORACC line boundaries in {member}")
    editions = oracc.resources(project, q, stats)
    for edition in editions:
        edition.update(scope="edition", oracc_key=facts["oracc_key"], identity_merge=False,
                       locator=facts.get("primary_publication", facts["designation"]))
    return facts, editions


def new(p, status, basis, scope="edition"):
    return {"source": "american_oracc", "source_id": p, "status": status, "basis": basis,
            "identifiers": [], "resources": [], "issues": [],
            "details": {"scope": scope, "identity_merge": False, "concordances": []}}


def attach(row, facts, resources):
    row.setdefault("url", facts["url"])
    row["details"]["concordances"].append(facts)
    row["identifiers"].append({"scheme": "oracc", "scope": row["details"]["scope"],
                               "value": facts["oracc_key"], "url": facts["url"]})
    row["resources"].extend(resources)


def issue(row, kind, message):
    row["issues"].append({"kind": kind, "detail": message})


def pul_key(item):
    mark = PUL.fullmatch(item.get("museum_no", ""))
    ref = NISABA.fullmatch(item.get("primary_publication", ""))
    if mark and not mark[2] and ref:
        return mark[1], " and ".join(filter(None, ref.groups()))


def princeton(article, current, admin, fetch):
    editions = defaultdict(list)
    for q, item in admin.items():
        if q not in current and (key := pul_key(item)):
            editions[key].append(q)
    results = {}
    for p, link in article.items():
        cdli = current[p]
        mark = PUL.fullmatch(cdli.get("museum_no", ""))
        if not mark:
            continue
        data = link["details"]
        ref = data["nisaba_33"]
        if p in admin and (mark[1], ref) not in editions:
            continue
        refs = [str(x["exact_reference"]).lstrip("0").replace(" & ", " and ")
                for x in cdli["publications"] if x["publication_id"] == 234847]
        printed = PUL.fullmatch(data["inventory_as_printed"])
        if (refs != [ref] or not printed or mark[1] != printed[1] or
                not any(c["collection_id"] == 366 for c in cdli["collections"])):
            raise ValueError(f"Check CDLI, article and Princeton inventory on {p}")
        keys = [(mark[1], ref)]
        if p == "P361861":
            keys.insert(0, ("266", "829"))
        if p == "P362379":
            alt = data["alternative_entry"]
            if (alt["nisaba_33"], alt["inventory_as_printed"], alt["article_link"]) != ("584", "PUL Ex 929", p):
                raise ValueError("Check alternative Princeton assignment")
            keys.insert(0, ("929", "584"))
        disputed = link["status"] == "candidate"
        if not disputed and data["article_link"] != p:
            raise ValueError(f"Check article target {p}")
        row = new(p, "candidate" if disputed else "confirmed",
                  "Competing or component references in the Princeton concordance" if disputed else
                  "CDLI, Földi and Molina §4 and two ORACC catalogues agree on the Princeton inventory "
                  "and Nisaba 33 item. The link applies to the edition.")
        row["details"].update(article_url=link["url"], article_link=data["article_link"],
                              article_inventory=data["inventory_as_printed"], nisaba_33=ref)
        if printed[2]:
            row["details"]["component_note"] = "The article marks the inventory A+B. Match at the combined item only."
        for key in keys:
            if len(editions[key]) != 1:
                raise ValueError(f"Check ORACC edition keys for {p} {key}")
            q, = editions[key]
            facts, resources = fetch(p, q, UR3)
            if (not resources or "index_url" not in facts or
                    (not disputed and facts["text_check"]["comparison"] == "low_overlap")):
                raise ValueError(f"Check ORACC edition for {p} / {q}")
            if p == "P361893":
                facts["component_note"] = "No. 862 only. Földi and Molina n. 32 exclude no. 863 as its tablet."
            if p == "P362379":
                facts["comparison_note"] = {
                    "584": "The nine-line grain account agrees with Ex929, the article link and the CDLI designation.",
                    "585": "The 19-line livestock text agrees with Ex930, the CDLI inscription and primary publication.",
                }[key[1]]
            attach(row, facts, resources)
        if p == "P361847":
            row["details"]["inventory_check"] = {
                "reference": "Chiera 1921 p. 12, Ex252",
                "url": "https://archive.org/details/cataloguebabylo00chiegoog/page/n22/mode/1up",
                "comparison": "Igi-tur-tur, A-hu-a and the year after Kimash agree with P517990 "
                              "obverse 4, 3 and 6. Chiera counts seven obverse lines and one edge line.",
            }
            issue(row, "competing_records", "The article points to P361857. The ePSD2 edition has six obverse "
                  "lines about grain plus a seal. Chiera 1921 p. 12 describes a bronze object for Ex252.")
        if p == "P361861":
            row["details"]["inventory_check"] = {
                "reference": "Chiera 1921 p. 14, Ex266",
                "url": "https://archive.org/details/cataloguebabylo00chiegoog/page/n24/mode/1up",
                "comparison": "Both editions record eleven minas (P518004 obverse 3 and P518005 obverse 2). "
                              "P518005 reverse 3–4 also gives the month and year formula reported by Chiera. "
                              "His tablet line counts differ from the ORACC layouts.",
            }
            issue(row, "component_scope", "Separate ORACC files cite 829 alone and 829 & 830. The article "
                  "links to PP361861 and identifies 830 as a case. No file is assigned to a specific component.")
        if p == "P362379":
            issue(row, "competing_records", "Ex929 and Ex930 are distinct. See the Chiera 1921 p. 76 comparison "
                  "in american_princeton. The two alternate links remain separate.")
        if p == "P361796":
            row["details"]["inventory_check"] = {
                "reference": "Chiera 1921 p. 6, Ex198",
                "url": "https://archive.org/details/cataloguebabylo00chiegoog/page/n16/mode/1up",
                "comparison": "The two columns on each face agree with Chiera’s four columns. "
                              "His catalogue records a broken tablet with date lost.",
            }
        results[p] = row
    return results


def outside_princeton(current, evidence, fetch):
    attestations = {r["source_id"]: r for r in read(evidence / "bdtns.jsonl.gz")
                    if r["source_id"] in ROSEN or r["source_id"] == "P100876"}
    pushkin, = [r for r in read(evidence / "museums_pushkin.jsonl.gz") if r["source_id"] == "P499281"]
    sale, = [r for r in read(evidence / "bdtns_index.jsonl.gz") if r["source_id"] == "P388391"]
    if not any(i.get("scheme") == "bdtns" and i["value"] == "001530" for i in pushkin["identifiers"]):
        raise ValueError("Check Pushkin Museum 215")
    results = {}
    for p, (q, n, ref, second) in ROSEN.items():
        facts, resources = fetch(p, q, INDEX)
        printed = "YRBC " + ref
        alt = "Nisaba 34 " + second
        if (facts["primary_publication"] != printed or facts["museum_no"] != "Rosen RX " + n
                or "duplicate entry" not in facts["publication_history"]
                or current[p]["museum_no"] != "Rosen RX " + n.zfill(2)
                or current[p]["dates_referenced"] != facts["date_of_origin"]
                or not any(x["publication_id"] == 220475 and x["exact_reference"] == ref
                           for x in current[p]["publications"])
                or not any(x.get("designation") == alt for x in attestations[p]["publications"])):
            raise ValueError(f"Check Rosen references for {p}")
        row = new(p, "confirmed", "ORACC marks the alternate catalogue entry as a duplicate. "
                  "Rosen RX number, historic YRBC citation and date agree.", "historical")
        attach(row, facts, resources)
        row["details"].update(bdtns_reference=alt, bdtns_url=attestations[p]["url"])
        issue(row, "publication_number_difference", f"ORACC and CDLI cite {printed}. BDTNS cites {alt}.")
        results[p] = row
    for p, (q, designation, mark, note) in OTHER_EDITIONS.items():
        facts, resources = fetch(p, q, UR3)
        if (current[p]["designation"] != designation or facts["museum_no"] != mark or
                not resources or facts["text_check"]["comparison"] == "low_overlap"):
            raise ValueError(f"Check edition link for {p} / {q}")
        row = new(p, "candidate" if p == "P499281" else "confirmed", note)
        attach(row, facts, resources)
        if p == "P100876":
            if (not {p, q}.issubset(attestations[p]["details"]["linked_p_ids"])
                    or current[p]["museum_no"] != mark or facts["designation"] != designation):
                raise ValueError("Check Bod S 564")
            row["details"]["bdtns_url"] = attestations[p]["url"]
            issue(row, "historical_identifier_difference",
                  "The alternate Ur III entry retains BDTNS 166271. BDTNS 001572 names both P-numbers.")
        if p == "P388391":
            if (facts["designation"] != designation or facts["date_of_origin"] != current[p]["dates_referenced"]
                    or facts["external_id"] != "bdtns:172943"
                    or not any(i.get("scheme") == "bdtns" and i["value"] == "172943" for i in sale["identifiers"])):
                raise ValueError("Check Ifergan 875304")
            row["details"]["bdtns_url"] = sale["url"]
        if p == "P499281":
            if (facts["bdtns_id"] != "001530" or current[p]["museum_no"] != "GMII 0215" or
                    facts["primary_publication"] != "CTPSM 1 006"):
                raise ValueError("Check CTPSM 1 no. 6")
            row["details"]["museum_url"] = pushkin["url"]
            issue(row, "competing_records", "CDLI links BDTNS 194992 and gives Šulgi 27. The alternate "
                  "ORACC record gives BDTNS 001530, a closed envelope and SH48+. The museum cites 001530.")
        results[p] = row
    for p, (q, source, mark) in COMPONENTS.items():
        facts, resources = fetch(p, q, INDEX)
        if facts["museum_no"] != mark or current[p]["museum_no"] != source:
            raise ValueError(f"Check component {p}")
        row = new(p, "candidate", "Separate ORACC catalogue mark for the lettered component of a combined item.",
                  "component")
        attach(row, facts, resources)
        issue(row, "component_scope", f"Check {mark} against the combined record. No independent edition assigned.")
        results[p] = row
    for p, (q, project, source, mark, note) in CONFLICTS.items():
        facts, _ = fetch(p, q, project)
        field = "excavation_no" if p == "P226950" else "museum_no"
        if current[p][field] != source or facts[field] != mark:
            raise ValueError(f"Check conflicting references at {p} / {q}")
        row = new(p, "unresolved", "Conflicting cross-references. No alternate edition assigned.", "review")
        row["url"] = facts["url"]
        row["details"].pop("concordances")
        row["details"]["conflicting_entry"] = facts
        if p == "P480065":
            row["details"]["comparison_url"] = "https://www.academia.edu/8112953/"
        issue(row, "conflicting_edition" if project != INDEX else "shared_historical_mark", note)
        results[p] = row
    return results


def collect(args):
    evidence = args.evidence
    article = {r["source_id"]: r for r in read(evidence / "american_nisaba.jsonl.gz")}
    cases = {**ROSEN, **OTHER_EDITIONS, **COMPONENTS, **CONFLICTS}
    needed = {x[0] for x in cases.values()}
    wanted = article.keys() | cases.keys()
    current = {}
    for r in read(args.cdli):
        p = p_number(r["id"])
        current[p] = r if p in wanted else None
    if not wanted <= current.keys() or needed & current.keys():
        raise ValueError("Check revised Girsu membership")
    originals = registered(args.repository, wanted)
    dates, catalogues, archives = {}, {}, {}
    with ExitStack() as stack:
        for project in (INDEX, UR3, OAKK):
            archives[project] = stack.enter_context(ZipFile(oracc.archive_path(project, args)))
            dates[project], catalogues[project] = extract_catalogue(archives[project], project, needed)

        def fetch(p, q, project):
            return entry(q, project, archives, catalogues, dates, originals.get(p))

        rows = princeton(article, current, catalogues[UR3], fetch)
        rows.update(outside_princeton(current, evidence, fetch))
    return [compact(rows[p]) for p in sorted(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path("."))
    parser.add_argument("--cdli", type=Path, default=ROOT / "inputs/cdli.jsonl.gz")
    parser.add_argument("--evidence", type=Path, default=ROOT / "evidence")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--ur3", type=Path)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/american_oracc.jsonl.gz")
    args = parser.parse_args()
    if args.download:
        args.cache.mkdir(parents=True, exist_ok=True)
    rows = collect(args)
    print(write(args.output, rows), Counter(r["status"] for r in rows))


if __name__ == "__main__":
    main()
