"""Reconcile CDLI against archived British Museum collection exports. See bm.md."""
import argparse
import collections
import csv
import gzip
import hashlib
import codecs
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import time

REPO = "hayeah/british-museum-dataset"
TAG = "v1.0"
DIGEST = "0fed97fa4de843a2f492a3a17c64254eb3c176f678e61896784384bcb4aa9cf1"
CURRENT = "https://www.britishmuseum.org/collection/object/"
ARCHIVE_CUTOFF = "20261226171559"


class Reader:
    """Stream ordered release ranges for low disk usage and retry after interruption."""
    size = 603208517
    asset = 366635703

    def __init__(self):
        self.pos = 0
        self.buf = memoryview(b"")
        self.sha = hashlib.sha256()

    def read(self, size):
        if not self.buf and self.pos < self.size:
            end = min(self.pos + 24 * 1024**2, self.size)
            command = ["gh", "api", "-H", "Accept: application/octet-stream",
                       "-H", f"Range: bytes={self.pos}-{end-1}",
                       f"repos/{REPO}/releases/assets/{self.asset}"]
            for attempt in range(5):
                res = subprocess.run(command, stdout=subprocess.PIPE)
                if res.returncode == 0 and len(res.stdout) == end-self.pos:
                    self.buf = memoryview(res.stdout)
                    self.sha.update(self.buf)
                    self.pos = end
                    break
                time.sleep(3 * 2**attempt)
            else:
                raise IOError("Failed to fetch release range")
        result = bytes(self.buf[:size])
        self.buf = self.buf[size:]
        return result


def records(src):
    csv.field_size_limit(2**25)
    with gzip.GzipFile(fileobj=src) as gz, tarfile.open(fileobj=gz, mode="r|", bufsize=512*1024) as archive:
        for member in archive:
            if not member.isfile() or not member.name.lower().endswith(".csv") or Path(member.name).name.startswith("._"):
                continue
            with archive.extractfile(member) as f:
                rows = csv.reader(codecs.iterdecode(f, "utf-8-sig"))
                keys = [k.strip() for k in next(rows)]
                print(member.name, member.size, keys[:4],flush=True,file=sys.stderr)
                dep = keys.index("Dept")
                for i, row in enumerate(rows, 2):
                    if len(row)>dep and "Middle East" in row[dep]:
                        if len(row) not in (46,47):
                            print(f"Skipping {member.name} row {i}", file=sys.stderr)
                            continue
                        yield member.name,i,{k:v for k,v in zip(keys,row) if v}


def acquire(cache):
    cache.mkdir(parents=True,exist_ok=True)
    final = cache / f"{DIGEST}.jsonl.gz"
    if not final.exists():
        tmp = final.with_suffix(".part")
        with gzip.open(tmp, "wb", compresslevel=4) as out:
            src = Reader()
            for record in records(src):
                out.write(json.dumps(record,ensure_ascii=False,separators=(",",":")).encode()+b"\n")
            while src.read(1048576):
                pass
            if src.sha.hexdigest()!=DIGEST:
                raise ValueError("Incomplete or unexpected museum archive")
        tmp.replace(final)
    return final


if __package__:
    from . import bm_rdf, bm_catalogues
else:
    import bm_rdf, bm_catalogues

CREDIT = "Source: British Museum"
NUMBER = re.compile(r"\bBM\s+0*(\d+(?:bis|[A-Za-z])?)(?!\w)")


def inventory(raw):
    """Fold only number padding, the suffix separator and case (never drop a suffix)."""
    match = re.fullmatch(r"0*(\d+),?([A-Za-z]|bis)?", raw.strip())
    if match:
        return "".join(match.groups("")).lower()


def locator(regno):
    if re.fullmatch(r"\d{4},\d{4}(?:,[A-Z])?\.\d+(?:\.[a-zA-Z](-[a-zA-Z])?)?|Rm-III\.\d+", regno):
        return "W_" + re.sub(r"[.,]", "-", regno)


def inputs(cdli):
    with gzip.open(cdli) as f:
        for line in f:
            if b"BM " not in line and b"British Museum" not in line:
                continue
            r = json.loads(line)
            raw = r.get("museum_no") or ""
            links = [x["external_resource_key"] for x in r.get("external_resources", [])
                     if x["external_resource_id"] == 92]
            parts = [s.lower() for s in NUMBER.findall(raw)]
            if parts or links or any(t["collection_id"] == 868 for t in r.get("collections", [])):
                kind = (r.get("artifact_type") or {}).get("artifact_type")
                yield f"P{int(r['id']):06d}", raw, parts, links, kind, r.get("accession_no") or ""


def lettered_accession(row):
    """Single bare CDLI inventory with a separately lettered registration."""
    if (len(row) < 6 or row[4] == "tablet & envelope" or len(row[2]) != 1
            or not re.fullmatch(r"BM 0*\d{5,6}", row[1])):
        return
    reg = bm_catalogues.accession(row[5])
    if reg and re.search(r"\.[a-z]$", reg, re.I):
        return reg.lower()


def indexes(rows, identifiers):
    numbers = {n for _,_,parts,_,_,_ in rows for n in parts}
    locators = {l for _,_,_,links,_,_ in rows for l in links}
    numbers.update(m[1]+"a" for key in locators if (m := re.fullmatch(r"W_-(\d+)-a",key)))
    for row in rows:
        if reg := lettered_accession(row):
            numbers.add(row[2][0] + reg[-1])
            locators.add(locator(reg))
    by_num, by_reg = collections.defaultdict(set), collections.defaultdict(set)
    for key, name, value in identifiers:
        if name == "bigno" and (num := inventory(value)) in numbers:
            by_num[num].add(key)
        elif name == "regno" and (url := locator(value)) in locators:
            by_reg[url].add(key)
    return by_num, by_reg


# Controlled lexical features, not inferred document genres or condition scores.
TERMS = re.compile(
    r"(?<!\w)(?:messenger(?:s)?|caravan|receipt|delivery|rations?|account|list|loan|"
    r"barley|emmer|flour|bread|beer|grain|oil|wool|textiles?|garments?|metal|copper|silver|"
    r"wood|reed[s]?|bitumen|dates|fish|sheep|goats?|cattle|oxen|donkeys?|animals|workers?|"
    r"fields?|orchards?|boats?|temple|palace|wages|offerings?|"
    r"unopened|uninscribed|tablet case|case of|case|envelope|round tablet|fragment(?:s)?|mostly illegible|illegible|"
    r"unsealed|sealed|seal impression(?:s)?|seal-impression|impressed|stamp(?:ed)?|"
    r"broken|damaged|chipped|cracked|complete|incomplete|repaired|friable|salt encrustation"
    r")(?!\w)(?:\s*\(\?\)|\?)?", re.I)


ENGLISH = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty"
NUMBERS = {n:i for i,n in enumerate(ENGLISH.split(),1)}
LINE_COUNTS = re.compile(r"\bwith ((?:[a-z]+ and )*[a-z]+) lines? of inscription(?=[.,;]|$)",re.I)
COL_COUNTS = re.compile(r"(?:[.;]|^)\s*(\d{1,2}) col(?:s?\.(?=\s+[A-Z]|\s*[.;]|$)|umns?(?=\s*[.;]|$))",re.I)


def physical_metadata(table):
    # The source often gives two or three counts. It does not label their faces.
    result = {}
    counts, columns = [], []
    for text in table.get("PX_physical_description", []):
        if re.search(r"\bseal:",text,re.I):
            result["seal_label_present"] = True
        for match in LINE_COUNTS.finditer(text):
            terms = match[1].lower().split(" and ")
            if all(word in NUMBERS for word in terms):
                counts.append([NUMBERS[word] for word in terms])
        columns.extend(int(x) for x in COL_COUNTS.findall(text))
    if counts:
        result["line_count_groups"] = counts
    if columns:
        result["column_counts"] = columns
    return result


def descriptors(table):
    tags = {}
    for key in ("PX_physical_description", "PX_condition"):
        results = sorted({m.group().lower() for text in table.get(key, []) for m in TERMS.finditer(text)})
        if results:
            tags[key] = results
    return tags


def condition(table):
    output = {}
    for entry in table.get("PX_condition", []):
        fired = re.fullmatch(r"Fired:\s*(\d{1,2}/\d{1,2}/\d{4})[.]?", entry, re.I)
        if fired:
            output["fired_dd_mm_yyyy"] = fired.group(1)
        grade = entry.partition(";")[0].strip().rstrip(".")
        if re.fullmatch(r"(?:good|fair|poor)(?:\s*/\s*(?:good|fair|poor))?\??|needs conservation",
                        grade, re.I):
            output["condition_grade"] = grade
    return output


def references(table):
    # The export does not explicitly bind each display label to a bibliography URI.
    labels = table.get("Bibliograpic reference", [])
    uris = table.get("P70i_is_documented_in", [])
    out = [{"designation": s, "type":"citation"} for s in labels]
    if len(uris) == len(labels) == 1:
        out[0].update(key="bm:bibliography:" + uris[0].rsplit("/",1)[1], url=uris[0])
    return out


def prune(rec):
    return {k:v for k,v in rec.items() if v}


def period_pair(table):
    """Compare only sole, unqualified BM labels, including a whole description clause."""
    periods = table.get("Production Period / Culture", [])
    known = {"Third Dynasty of Ur", "Ur III", "Old Babylonian", "Late Babylonian"}
    if len(periods) != 1 or periods[0] not in known:
        return
    descriptions = table.get("PX_physical_description", [])
    labels = {p for p in known if any(p in text for text in descriptions)}
    if len(labels) != 1:
        return
    label, = labels
    if any(clause.strip() in (label, label + ".")
           for text in descriptions for clause in text.split(";")):
        return periods[0], label


def source(table):
    acquisition = prune({
        "date": table.get("Acquisition date"),
        "from": table.get("Acquisition (From)"),
        "type_uris": table.get("P2_has_type"),
        "party_uris": table.get("P23_transferred_title_from"),
        "intermediaries": [k + " :: " + v for k in sorted(table)
                           if k.startswith("Acquisition (Through") for v in table[k]],
    })
    obj = prune({
        "collection": "British Museum",
        "department": "W",
        "museum_no": table.get("bigno", [None])[0],
        "accession_no": table.get("regno", [None])[0],
        "object_type": table.get("Object type"),
        "material": table.get("Consists of"),
        "technique": table.get("Uses technique"),
        "dimensions": {k[10:].lower(): vals for k,vals in table.items() if k.startswith("Dimension ")},
        "preservation": condition(table),
        "provenience": table.get("Found (in)"),
        "production_place": table.get("Production (Made in)"),
        "acquisition": acquisition,
    })
    extra = prune({
        "production_period_culture": table.get("Production Period / Culture"),
        "production_date": table.get("Production date"),
        "authority_association": table.get("Authority Assocication K"),
        "named_in_inscription": table.get("Associated Person (Named in Inscription)"),
        "place_named_in_inscription": table.get("Associated Place (Named in Inscription)"),
        "subject": table.get("Subject"),
        "inscription_script_uris": table.get("PX_inscription_script"),
        "other_ids": table.get("otherid"),
        "description_terms": descriptors(table),
        "physical_description_facts": physical_metadata(table),
        "place_uris": table.get("P7_took_place_at"),
        "bibliography_uris": table.get("P70i_is_documented_in") if len(references(table)) != 1
                             or len(table.get("P70i_is_documented_in", [])) != 1 else None,
    })
    # Keep the qualified authority string. The historical reading explains a
    # name in an Ur III context without assigning the document to a reign.
    authorities = extra.get("authority_association", [])
    if (len(authorities) == 1 and authorities[0].partition(" :: ")[0] == "Bur-Sin"
            and period_pair(table) == ("Third Dynasty of Ur", "Third Dynasty of Ur")):
        extra["authority_note"] = (
            "In this Ur III context, Bur-Sin may reflect the older reading of the name "
            "of Amar-Suen of Ur. See Weißbach, RlA 1, s.v. Amar-Sin.")
        extra["authority_note_url"] = "https://publikationen.badw.de/en/010649617"
    return obj, extra


def inventory_issue(raw, parts, link, disputed, tables):
    obs = []
    category = "other"
    for key in sorted(disputed):
        r = tables[key]
        actual = r.get("bigno", [""])[0]
        if re.fullmatch(r"E\d+", actual) and actual[1:] in parts:
            category = "nonmatching_prefix"
        elif any(re.sub(r"[,A-Za-z-]", "", actual) == re.sub(r"[a-z]", "", n) for n in parts):
            category = "suffix"
            if {"envelope","tablet case"}.intersection(r.get("Object type", [])):
                category = "possible_case"
            for desc in r.get("PX_physical_description", []):
                if any(re.search(rf"\bcase of (?:BM )?{n}(?![a-z0-9,])", desc, re.I) for n in parts):
                    category = "explicit_case_of"
        obs.append(prune(dict(id=key, museum_no=actual, accession_no=r.get("regno", [None])[0],
                              url=bm_rdf.OBJECT + key, object_type=r.get("Object type"),
                              series=r.get("Component of series"))))
    return {"kind":"bm_link_inventory_conflict","category":category,"value":link,
            "expected":raw,"observed":obs,
            "detail":"CDLI's linked registration identifies a different inventory in the 2014 BM data."}


def registration_witnesses(path, rows):
    """Gather confirmed BDTNS records for the CDLI rows under review."""
    needed = {row[0] for row in rows if lettered_accession(row) or row[0] == "P207074"}
    found = collections.defaultdict(list)
    if not path or not needed:
        return found
    with gzip.open(path) as f:
        for entry in map(json.loads, f):
            pid = entry["source_id"]
            if pid in needed and entry["source"] == "bdtns" and entry["status"] == "confirmed":
                found[pid].append(entry)
    return found


def stamp_and_tablet(row, by_num, by_reg, tables, witnesses):
    """BM 26168 is a Late Uruk stamp seal. The linked tablet has its own number."""
    reg = "1898,0216.1222"
    route = locator(reg + ".a")
    if (row != ("P207074", "BM 026168", ["26168"], [route], "tablet & envelope", "")
            or by_num.get("26168") != {"WCO24545"} or by_reg.get(route) != {"WCT70132"}):
        raise ValueError("Recheck the BM 26168 inventory and registration pair")
    seal, tablet = tables["WCO24545"], tables["WCT70132"]
    if (seal.get("bigno") != ["26168"] or seal.get("regno") != [reg]
            or seal.get("Object type") != ["stamp-seal"]
            or seal.get("Production Period / Culture") != ["Late Uruk"]
            or tablet.get("bigno") != ["26168,a"] or tablet.get("regno") != [reg + ".a"]
            or tablet.get("Object type") != ["tablet"]
            or tablet.get("Production Period / Culture") != ["Third Dynasty of Ur"]
            or physical_metadata(tablet).get("column_counts") != [10]):
        raise ValueError("Recheck the BM 26168 and 26168,a assignment")
    issue = dict(kind="bm_accession_inventory_conflict", expected=row[1], value=route,
                accession_source="CDLI museum link",
                inventory_match=dict(id="WCO24545", museum_no="26168", accession_no=reg, bm=locator(reg)),
                accession_match=dict(id="WCT70132", museum_no="26168,a", accession_no=reg + ".a", bm=route),
                detail="BM 26168 is a Late Uruk stamp seal. The CDLI museum link identifies BM 26168,a, "
                       "an Ur III tablet with ten columns.")
    if len(witnesses) == 1:
        witness, = witnesses
        obj, details = witness["object"], witness["details"]
        if (details.get("linked_p_ids") == [row[0]] and details.get("cdli_external_key") == "054365"
                and details.get("object_type") == "Tablet" and obj.get("museum_no") == "BM 026168+A"
                and obj.get("accession_no") == reg + "+a"
                and any(i["scheme"] == "bm" and i["value"] == route
                        and i.get("status", "asserted") in ("confirmed", "asserted")
                        for i in witness["identifiers"])
                and any(p.get("key") == "bdtns:B000958" and p.get("reference") == "BM 026168a"
                        for p in witness.get("publications", ()))):
            issue.update(bdtns="054365", bdtns_url=witness["url"])
            issue["detail"] += " BDTNS 054365 cites CBT III under BM 026168a."
    return issue


def registration_conflict(row, by_num, by_reg, tables, witnesses):
    """A CDLI URL can agree with the inventory and contradict its accession.

    Require two distinct, uniquely registered objects. Neither a shared stem
    nor a period on its own supports an assignment to the lettered one.
    """
    if row[0] == "P207074":
        return stamp_and_tablet(row, by_num, by_reg, tables, witnesses)
    reg = lettered_accession(row)
    if not reg:
        return
    stem, suffix = row[2][0], reg[-1]
    bare = reg[:-2]
    if row[3] != [locator(bare)]:
        return
    pair = []
    for number, registration in ((stem, bare), (stem + suffix, reg)):
        keys = by_num.get(number, set())
        route = locator(registration)
        if len(keys) != 1 or keys != by_reg.get(route):
            return
        key, = keys
        table = tables[key]
        if len(table.get("bigno", ())) != 1 or table.get("regno") != [registration]:
            return
        pair.append(dict(id=key, museum_no=table["bigno"][0], accession_no=registration,
                         bm=route, url=bm_rdf.OBJECT + key,
                         period=table.get("Production Period / Culture", [])))
    plain, letter = pair
    if (plain["id"] == letter["id"] or not plain["period"]
            or any(p.startswith("Third Dynasty of Ur") for p in plain["period"])
            or letter["period"] != ["Third Dynasty of Ur"]):
        return
    issue = dict(kind="bm_accession_inventory_conflict", expected=row[1], value=row[5],
                 inventory_match=plain, accession_match=letter,
                 detail="CDLI's inventory and linked registration identify a different BM object "
                        "from the lettered accession. The museum periods differ.")
    if len(witnesses) == 1:
        witness, = witnesses
        obj = witness.get("object", {})
        details = witness.get("details", {})
        if details.get("object_type") == "Tablet and Envelope":
            return
        mark = re.fullmatch(r"BM 0*(\d+)[., ]?([A-Za-z])", obj.get("museum_no", ""))
        keys = {(x["scheme"], x["value"]) for x in witness.get("identifiers", ())
                if x.get("status", "asserted") in ("confirmed", "asserted")}
        bid = details.get("cdli_external_key")
        if (details.get("linked_p_ids") == [row[0]]
                and mark and mark[1] + mark[2].lower() == stem + suffix
                and obj.get("accession_no") == reg and ("bm", letter["bm"]) in keys
                and bid and ("bdtns", bid) in keys):
            issue.update(bdtns=bid, bdtns_url=witness["url"])
    return issue


def reconcile(row, by_num, by_reg, tables, conflict=None):
    p, raw, parts, links = row[:4]
    kind = row[4] if len(row)>4 else None
    linked = {k for link in links for k in by_reg.get(link, set())}
    exact = {k for n in parts for k in by_num.get(n, set())}
    issues = []
    for link in links:
        seen = by_reg.get(link,set())
        if not seen:
            issues.append({"kind":"bm_link_not_located","value":link,
                           "detail":"No matching registration in the 2014 BM data."})
        elif not (seen & exact) and not (conflict and conflict.get("bdtns")
                                         and link == conflict["accession_match"]["bm"]):
            issues.append(inventory_issue(raw, parts, link, seen, tables))
        elif len(seen)>1:
            issues.append({"kind":"bm_registration_shared","value":link,"objects":sorted(seen),
                           "detail":"Several 2014 objects carry this registration."})
    choices = {}
    for n in sorted(set(parts)):
        possible = by_num.get(n,set())
        matches = possible & linked or possible
        by_type = {k for k in matches if kind and kind in tables[k].get("Object type", [])}
        typed = len(matches)>1 and len(by_type)==1
        if typed:
            matches = by_type
        for key in sorted(matches):
            status = "confirmed" if len(matches)==1 and "?" not in raw else "candidate"
            basis = "BM inventory and linked registration" if key in linked else "BM inventory within department W"
            if typed:
                basis = "BM inventory and exact CDLI object type within department W"
            if len(matches)>1:
                basis = "nonunique BM inventory within department W"
            choices[key] = (status,basis)
    if conflict:
        bare = conflict["inventory_match"]["id"]
        letter = conflict["accession_match"]["id"]
        choices[bare] = ("candidate", "CDLI inventory and URL disagree with the lettered accession")
        choices[letter] = (("confirmed", "CDLI accession and reciprocal BDTNS inventory, registration "
                            "and museum link agree with the Ur III BM record") if conflict.get("bdtns")
                           else ("candidate", "Lettered accession without a reciprocal inventory check"))
        if conflict.get("accession_source") == "CDLI museum link":
            choices[bare] = ("candidate", "Bare inventory identifies a stamp seal of a different period")
            choices[letter] = (("confirmed", "CDLI museum link, BDTNS citation of CBT III and "
                                "the ten-column Ur III tablet in the museum catalogue agree")
                               if conflict.get("bdtns") else
                               ("candidate", "CDLI museum link without an independent catalogue check"))
    if not choices:
        for key in sorted(linked):
            choices[key] = ("candidate","linked registration only, inventory differs")
    if not choices:
        if not issues:
            issues.append({"kind":"bm_inventory_not_located","value":raw,
                           "detail":"No exact 2014 BM inventory match."})
        yield {"source":"bm","source_id":p,"status":"unresolved","issues":issues,
               "url":bm_rdf.URL,"details":{"cdli_museum_no":raw}}
    for key,(status,basis) in sorted(choices.items()):
        table = tables[key]
        obj, details = source(table)
        reg = locator(obj.get("accession_no",""))
        ids = [{"scheme":"bm_rdf","value":key,"url":bm_rdf.OBJECT+key}]
        ids += [{"scheme":"bm_codexid","value":x} for x in table.get("codexid", [])]
        url = bm_rdf.OBJECT + key
        corroborated = conflict and key == letter and conflict.get("bdtns")
        if reg and (reg in links or corroborated) and len(by_reg.get(reg,set())) == 1:
            url = CURRENT + reg
            ids.append({"scheme":"bm","value":reg,"url":url})
        elif reg and len(by_reg.get(reg,set())) <= 1:
            details["derived_locator"] = {"status":"candidate","basis":"2014 registration, URL untested","value":reg,"url":CURRENT + reg}
        details.update(cdli_museum_no=raw,credit=CREDIT,edition="2014")
        if len(parts)>1 or re.search(r"[+&]",raw):
            details["scope"] = "component"
        local_issues = issues + museum_flags(table)
        if conflict and key == bare:
            local_issues.append(conflict)
        if corroborated:
            details.update(bdtns=conflict["bdtns"], bdtns_url=conflict["bdtns_url"])
            if row[5]:
                details["cdli_accession_no"] = row[5]
        yield prune({"source":"bm","source_id":p,"status":status,"basis":basis,"url":url,
                     "identifiers":ids,"object":obj,"details":details,"issues":local_issues,
                     "publications":references(table)})


def current_exports(path, tables):
    """Match both museum and registration number within Middle East."""
    pairs = collections.defaultdict(list)
    for k,t in tables.items():
        if len(t.get("bigno", [])) == len(t.get("regno", [])) == 1:
            pairs[(t["bigno"][0], t["regno"][0])].append(k)
    refs = collections.defaultdict(list)
    with gzip.open(path) as f:
        for line in f:
            filename, row, r = json.loads(line)
            keys = pairs.get((r.get("BM/Big number"), r.get("Reg number")), [])
            if len(keys) == 1 and r["Dept"] == "Middle East":
                refs[keys[0]].append((filename,row,r))
    return refs


def supplement(rec, refs):
    for issue in rec.get("issues", []):
        for obs in issue.get("observed", []):
            if obs["id"] in refs:
                obs["csv_rows"] = sorted([f,i] for f,i,_ in refs[obs["id"]])
    if not rec.get("identifiers"):
        return
    matches = refs.get(rec["identifiers"][0]["value"], [])
    if not matches:
        return
    rec["details"]["csv_rows"] = sorted([f,i] for f,i,_ in matches)
    # A stable pair can have repeated exports. Never combine unrelated images.
    images = {r.get("Image") for _,_,r in matches}
    if len(images)==1:
        image = images.pop()
        if image and re.fullmatch(r"https://media\.britishmuseum\.org/[^\s;]+", image):
            rec["resources"] = [{"kind":"photo","url":image,
                                 "credit":"© The Trustees of the British Museum",
                                 "rights":"Reference only. See British Museum copyright and permissions.",
                                 "basis":"Image field of BM collection export, preview link untested"}]


def museum_flags(table):
    issues = []
    terms = set(table.get("Object type", []))
    text = " ".join(table.get("PX_physical_description", []))
    for value in ("cast","forgery"):
        if value in terms:
            issues.append({"kind":"bm_"+value, "value":value, "field":"PX_display_wrap/Object type",
                           "detail":"The 2014 British Museum catalogue includes this object type."})
        elif value == "forgery" and re.search(r"\bforgery\b",text,re.I):
            uncertain = bool(re.search(r"\bforgery\s*\?",text,re.I))
            issues.append({"kind":"bm_possible_forgery" if uncertain else "bm_forgery",
                           "value":"forgery?" if uncertain else value,
                           "field":"PX_physical_description",
                           "detail":"Forgery mentioned in the 2014 BM description. Review the source."})
    periods = table.get("Production Period / Culture", [])
    if periods and not any(p.startswith("Third Dynasty of Ur") for p in periods):
        issues.append({"kind":"bm_period_review","value":periods,
                       "detail":"BM period labels do not include Third Dynasty of Ur."})
    if pair := period_pair(table):
        production, description = pair
        if production != description and set(pair) != {"Third Dynasty of Ur", "Ur III"}:
            issues.append(dict(kind="bm_period_conflict", field="PX_physical_description",
                               description_period=description, production_period=production,
                               detail=f"The 2014 BM description gives {description}. "
                                      f"The production period field gives {production}."))
    for spot in table.get("Found (in)", []):
        if spot.partition(" ::")[0] not in {"Iraq, South","Telloh","Girsu","Lagash"}:
            issues.append({"kind":"bm_findspot_review","value":spot,
                           "detail":"Review BM findspot alongside CDLI provenience."})
    return issues


# Only explicit citations with a numbered counterpart. Keep near-duplicates,
# same-model casts and actual joins distinct. No use of textual similarity.
LINKS = (
    ("case_of", r"(?<!\bnot )(?<!\bnot the )\bcase of "),
    ("cast_from_same_tablet", r"\bcast from a mould of the same Ur III tablets? as "),
    ("joined_to", r"\b(?:joined to |join(?:ed)? \+|part of same tablet as )"),
    ("duplicate", r"(?<!near )\bduplicates? (?:of )?"),
    ("near_duplicate", r"\bnear duplicate of "),
)
TARGET = r"(?:BM )?\d{5,6}[a-z]?"
CITATIONS = [(name, re.compile(prefix + "(" + TARGET + r"(?:(?:, | and |\+)" + TARGET + r")*)(?!\w)", re.I))
             for name, prefix in LINKS]


def citations(table, lookup, source_id):
    refs, relations = [], []
    for text in table.get("PX_physical_description", []):
        for kind, rx in CITATIONS:
            for match in rx.finditer(text):
                for number in re.findall(r"\d{5,6}[a-z]?", match.group(1), re.I):
                    targets = lookup.get(inventory(number),set())
                    ref = {"kind":kind,"museum_no":number,"field":"PX_physical_description"}
                    if len(targets)==1 and source_id not in targets:
                        relations.append(dict(ref,target=next(iter(targets)),
                                              evidence="Explicit BM inventory reference in the 2014 description."))
                    else:
                        refs.append(ref)
    return refs, relations


def url_index(cache):
    # URL existence only. This never changes the BM object match or its status.
    import requests
    result = {}
    for prefix in ("189","190","191"):
        path = cache / f"cdx{prefix}.gz"
        if not path.exists():
            params = {"url":"www.britishmuseum.org/collection/object/W_" + prefix + "*",
                      "output":"json","fl":"timestamp,original,statuscode",
                      "collapse":"urlkey","filter":"statuscode:200"}
            r = requests.get("https://web.archive.org/cdx/search/cdx",params=params,timeout=90)
            r.raise_for_status()
            if r.json()[0] != ["timestamp","original","statuscode"]:
                raise ValueError("Unexpected CDX response")
            path.write_bytes(gzip.compress(r.content,mtime=0))
            time.sleep(8)
        with gzip.open(path) as f:
            for stamp, url, status in json.load(f)[1:]:
                if status=="200" and stamp<=ARCHIVE_CUTOFF:
                    result[url] = stamp
    return result


def prior_locators(path):
    """Replay only the timestamped, successful URL checks in earlier evidence."""
    index = {}
    with gzip.open(path) as f:
        for row in map(json.loads, f):
            details = row["details"]
            archive = details.get("archived_locator")
            if not archive:
                continue
            url = details.get("derived_locator", {}).get("url", row["url"])
            stamp = archive["timestamp"]
            if (archive["source"] != "Internet Archive CDX" or archive["status_code"] != 200
                    or not re.fullmatch(r"[0-9]{14}", stamp) or stamp > ARCHIVE_CUTOFF
                    or archive["url"] != "https://web.archive.org/web/" + stamp + "/" + url
                    or index.get(url, stamp) != stamp):
                raise ValueError(f"Check archived locator for {row['source_id']}")
            index[url] = stamp
    return index


def add_archive(rec,index):
    url = rec["details"].get("derived_locator",{}).get("url",rec["url"])
    if url in index:
        stamp=index[url]
        rec["details"]["archived_locator"] = {
            "url":"https://web.archive.org/web/"+stamp+"/"+url,
            "timestamp":stamp, "status_code":200, "source":"Internet Archive CDX",
            "scope":"URL only, content not checked",
        }


def contextualize(rec, row, by_num, by_reg, tables, book):
    if rec["status"] == "unresolved":
        bm_catalogues.printed_only(rec, row, book)
        return
    obj, details = rec["object"], rec["details"]
    key = rec["identifiers"][0]["value"]
    table = tables[key]
    reg = obj.get("accession_no", "")
    number = inventory(obj.get("museum_no",""))
    if number:
        bm_catalogues.add_edition(rec, bm_catalogues.locate(book, number, reg, rec))
    for issue in rec.get("issues", []):
        if issue["kind"] == "bm_link_not_located":
            # W_-NNNN-a lacks a batch registration. A separate suffixed
            # inventory can exist without a regno node in the BM graph.
            match = re.fullmatch(r"W_-(\d+)-a", issue["value"])
            if match and row[2] == [match[1]]:
                choices = by_num.get(match[1]+"a", set())
                if len(choices) == 1:
                    candidate = next(iter(choices))
                    t = tables[candidate]
                    if "regno" not in t:
                        issue["suffixed_inventory"] = dict(
                            id=candidate, museum_no=t["bigno"][0],
                            url=bm_rdf.OBJECT + candidate, status="candidate")
    if row[4] != "tablet & envelope" or len(row[2]) != 1 or "?" in row[1]:
        return
    if rec["basis"] != "linked registration only, inventory differs":
        return
    # Do not infer identity by dropping a suffix. The only comparison here
    # concerns two explicitly linked registrations for a tablet with case.
    cdli_number = row[2][0]
    if not number or not (
        (number == cdli_number + "a" and cdli_number.isdecimal()) or
        (cdli_number == number + "a" and number.isdecimal())
    ):
        return
    if locator(reg) not in row[3] or by_reg.get(locator(reg)) != {key}:
        return
    desc = " ".join(table.get("PX_physical_description", []))
    physical = "tablet case" in table.get("Object type", [])
    physical |= bool(re.search(r"\b(?:case|envelope|unopened)\b", desc, re.I))
    if not physical:
        return
    details["scope"] = "component"
    details["cdli_artifact_type"] = row[4]
    details["component_evidence"] = "Case or envelope in BM type or physical description."
    if row[5]:
        details["cdli_accession_no"] = row[5]
    if bm_catalogues.accession(row[5]) == reg:
        rec["status"] = "confirmed"
        rec["basis"] = ("Exact CDLI accession, unique linked registration and BM case "
                        "evidence for the tablet and envelope. Component only.")
        for issue in rec["issues"]:
            if issue["kind"] == "bm_link_inventory_conflict":
                issue["component_registration_confirmed"] = True


def citation_numbers(row, conflict):
    """A disputed inventory cannot resolve other objects' references."""
    if conflict:
        return [inventory(conflict["accession_match"]["museum_no"])] if conflict.get("bdtns") else []
    return [] if "?" in row[1] else row[2]


def build(cdli, cache, output, *, bdtns=None, archived_locators=None):
    rows = sorted(inputs(cdli))
    archive = bm_rdf.acquire(cache)
    by_num, by_reg = indexes(rows, bm_rdf.identifiers(archive))
    wanted = {k.encode() for index in (by_num,by_reg) for keys in index.values() for k in keys}
    tables = bm_rdf.values(archive, wanted)
    if {k.encode() for k in tables} != wanted:
        raise ValueError("Missing selected BM objects")
    refs = current_exports(acquire(cache), tables)
    index = prior_locators(archived_locators) if archived_locators else url_index(cache)
    book = bm_catalogues.index(cache)
    if bdtns is None and output.with_name("bdtns.jsonl.gz").is_file():
        bdtns = output.with_name("bdtns.jsonl.gz")
    witnesses = registration_witnesses(bdtns, rows)
    conflicts = {}
    lookup = collections.defaultdict(set)
    for row in rows:
        p = row[0]
        conflict = registration_conflict(row, by_num, by_reg, tables, witnesses.get(p, ()))
        if conflict:
            conflicts[p] = conflict
        for n in citation_numbers(row, conflict):
            lookup[n].add(p)
    totals = collections.Counter()
    output.parent.mkdir(exist_ok=True,parents=True)
    partial = output.with_suffix(output.suffix + ".part")
    with partial.open("wb") as stream, gzip.GzipFile(fileobj=stream,filename="",mode="wb",mtime=0) as out:
        for row in rows:
            for rec in reconcile(row, by_num, by_reg, tables, conflicts.get(row[0])):
                contextualize(rec,row,by_num,by_reg,tables,book)
                supplement(rec,refs)
                add_archive(rec,index)
                if rec["status"]=="confirmed" and rec.get("identifiers") and not rec["details"].get("component_evidence"):
                    table = tables[rec["identifiers"][0]["value"]]
                    cited, relations = citations(table, lookup, rec["source_id"])
                    if cited:
                        rec["details"]["inventory_references"] = cited
                    if relations:
                        rec["relations"] = relations
                totals[rec["status"]] += 1
                out.write(json.dumps(rec,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()+b"\n")
    partial.replace(output)
    print(dict(totals))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cdli",type=Path,required=True)
    parser.add_argument("--cache",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--bdtns", type=Path, help="BDTNS evidence, by default beside the output")
    parser.add_argument("--archived-locators", type=Path,
                        help="Reuse CDX checks in an earlier bm.jsonl.gz without fetching the URL index")
    args = parser.parse_args()
    build(args.cdli, args.cache, args.output, bdtns=args.bdtns, archived_locators=args.archived_locators)
