"""Generate the readable release report from the machine-readable tables."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from .common import ROOT, read


def rows(path):
    with path.open(encoding="utf-8", newline="") as src:
        yield from csv.DictReader(src)


def metrics(directory):
    proof = json.loads((directory / "verification.json").read_bytes())
    total = proof["scope"]["tablets"]
    result = {}
    for item in rows(directory / "coverage.csv"):
        n = {k:int(v) for k,v in item.items() if k not in ("group", "metric")}
        if (n["accepted"] != n["numbered"] + n["no_atf"] + n["no_numbered_lines"]
                or n["accepted"] != n["confirmed"] + n["asserted_only"]
                or total != n["accepted"] + sum(n[k] for k in (
                    "candidate_only", "unresolved_only", "historical_only", "context_only", "absent"))):
            raise ValueError(f"Inconsistent coverage for {item['group']} {item['metric']}")
        result[item["group"] + "." + item["metric"]] = n
    states = defaultdict(Counter)
    ids = set()
    for item in rows(directory / "availability.csv"):
        pid = item.pop("source_id")
        if pid in ids:
            raise ValueError(f"Duplicate availability row for {pid}")
        ids.add(pid)
        for key, value in item.items():
            states[key][value] += 1
    if len(ids) != total:
        raise ValueError("Check catalogue population")
    for label, totals in states.items():
        if label not in result:
            continue
        metric = result[label]
        for state, field in (("confirmed", "confirmed"), ("asserted", "asserted_only"),
                             ("candidate", "candidate_only"), ("unresolved", "unresolved_only"),
                             ("historical", "historical_only"), ("context", "context_only"),
                             ("not_observed", "absent")):
            if totals[state] != metric[field]:
                raise ValueError(f"Availability and coverage disagree for {label} {state}")
    return proof, result, states


def references(folder):
    """Count BDTNS detail records once, even when two P associations survive."""
    seen, counts = set(), Counter()
    for row in read(folder/"bdtns.jsonl.gz"):
        number = row["identifiers"][0]["value"]
        if number in seen:
            continue
        seen.add(number)
        for pub in row.get("publications", ()):
            counts["references"] += 1
            if not pub.get("key"):
                counts["unkeyed"] += 1
    counts["records"] = len(seen)
    return counts


def fragment_checks(folder):
    """Count requests by eBL key, including endpoints outside this catalogue."""
    receipts = {}

    def remember(key, status):
        if receipts.setdefault(key, status) != status:
            raise ValueError(f"Different eBL responses for {key}")

    for name in ("ebl", "ebl_supplement"):
        for item in read(folder / f"{name}.jsonl.gz"):
            for key, details in item["details"].items():
                if isinstance(details, dict) and "http_status" in details:
                    remember(key, details["http_status"])
            for edge in item.get("relations", ()):
                if "partner" in edge:
                    remember(edge["target_ebl_number"], edge["partner"]["http_status"])
    return Counter(receipts.values())


def acquisition(folder, states, works):
    def meta(name):
        return json.loads((folder / (name + ".json")).read_bytes())
    cdli, media = meta("cdli_works"), meta("cdli_media")
    supplement = meta("cdli_bibliography")
    pairs = Counter((r["method"], "candidate" if r["status"] == "candidate" else
                     "same" if r["relation"].startswith("same_work") else "part")
                    for r in read(folder / "cdli_matches.jsonl.gz"))
    if pairs.total() != supplement["pairs"]:
        raise ValueError("Inconsistent CDLI publication comparison totals")
    canonical = {k: w["key"] for w in works for k in w["keys"].split(" | ")}
    reviews = {(canonical[r["key"]], canonical[r["target"]])
               for r in read(folder / "work_links.jsonl.gz") if r["relation"] == "reviews"}
    imprints = Counter(r["ref"].partition(":")[0] for r in
                       read(folder.parent / "inputs/imprints.jsonl.gz"))
    with (folder.parent / "acquire/work_pages.tsv").open(encoding="utf-8", newline="") as src:
        pages = Counter(r["role"] for r in csv.DictReader(src, delimiter="\t"))
    extra = len(meta("cdli_targets")["targets"])
    checks = Counter(x["status"] for x in cdli["checks"].values())
    browse, detail = meta("bdtns_index"), meta("bdtns_details")
    refs = references(folder)
    keys = {r["key"] for r in read(folder / "bdtns_works.jsonl.gz")}
    matches = {r["key"]: r["scope"] for r in read(folder / "bibliography.jsonl.gz")}
    if not keys.issuperset(matches):
        raise ValueError("Bibliography evidence without a BDTNS source record")
    scopes = Counter(matches.values())
    unpublished = {k for w in works if w["publication_status"] == "unpublished"
                   for k in w["keys"].split(" | ")}
    unmatched = keys - matches.keys()
    bd = states["bdtns_detail"]
    frags, register, traditional = meta("ebl_search"), meta("afo"), meta("ebl_references")
    fragments = sum(p.get("length", 0) for p in frags)
    endpoints = fragment_checks(folder)
    api = states["ebl_detail"]
    discussions = Counter(p.get("key_status", "unassigned")
                          for r in read(folder / "afo.jsonl.gz")
                          for p in r["publications"] if p["type"] == "discussion")
    links = json.loads((folder.parent / "inputs/bibliography_links.json").read_bytes())
    access = Counter(x["status"] for x in links["observations"])
    if access != links["summary"]:
        raise ValueError("Bibliography access receipts disagree with their summary")
    samples, bdtns = media["http_samples"], meta("bdtns_links")["receipts"]
    jpeg = sum(r["status"] == 200 and (r.get("type") or "").split(";")[0] == "image/jpeg" for r in samples)
    headers = sum(r["status"] == 200 and r.get("method") == "HEAD"
                  and (r.get("mime") or "").startswith("image/") for r in bdtns)
    return f"""## What was obtained

* **CDLI** supplied {states['cdli_record']['current']:,} current records. The remaining {states['cdli_record']['redirect']:,} are retained under their earlier P numbers with retirement evidence. [Additional checks](evidence/cdli_targets.json) cover {extra:,} related identifiers outside Girsu. The publication index returned {sum(p.get('rows',0) for p in cdli['pages']):,} records. Of {cdli['counts']['required']:,} works cited directly in CDLI, {cdli['counts']['publication_api']:,} have API descriptions. {checks[404]:,} individual endpoints returned HTTP 404. Their linked-data references remain in the catalogue. The ordered media search checked {len(media['index']['observed']):,} pages and located {media['counts']['api']:,} asset entries in scope.
* **[CDLI publication comparisons](acquire/cdli_bibliography.tsv)** add {supplement['supplemental']:,} distinct catalogue descriptions from the index. The comparisons found {pairs['cdli_index','same']:,} same-work links, {pairs['cdli_index','part']:,} containment links and {pairs['cdli_index','candidate']:,} candidates involving these additional records. Among the original CDLI keys there were {pairs['cdli_pair','same']:,} same-work links, {pairs['cdli_pair','part']:,} containment links and {pairs['cdli_pair','candidate']:,} candidates. Only accepted equivalences combine work entries.
* **BDTNS** supplied {browse['index']['scanned']:,} of {browse['index']['total']:,} Ĝirsu browse rows. The reverse search checked {browse['reverse']['scanned']:,} of {browse['reverse']['total']:,} rows across proveniences. The cache contains {detail['cached_targets']:,} of {detail['targets']:,} requested detail pages. {len(detail['not_cached']):,} targets were uncached and {len(detail['parse_errors']):,} failed parsing. Counting a BDTNS number once gives {refs['references']:,} references from {refs['records']:,} records. {refs['unkeyed']:,} lack a source work key, including unpublished inventories, image notices and auction references.
* **BDTNS correspondence** has a different denominator. {bd['matched']:,} Girsu entries have an accepted match, {bd['review']:,} have only matches requiring review, {bd['empty_record']:,} lead to an empty record and {bd['no_lead']:,} have no identified lead. One BDTNS number can have several proposed correspondences.
* **[BDTNS bibliography](acquire/bibliography.md)** contains {len(keys):,} keys. Independent sources identify {scopes['work']:,} works. They identify only the serial for {scopes['journal']:,}, a host publication for {scopes['host']:,} and a component for {scopes['part']:,}. Of the {len(unmatched):,} without a separate authority in this survey, {len(unmatched & unpublished):,} are unpublished. The [link checks](inputs/bibliography_links.json) classify {access.total():,} publication URLs. There were {access['responded']:,} responses without redirection or error, {access['redirect']:,} redirects, {access['http_error']:,} HTTP errors, {access['restricted']:,} restricted and {access['skipped']:,} skipped checks.
* **Imprints and access** use separate MARC fields for {imprints['k10plus']:,} K10plus and {imprints['bnf']:,} BnF records, including serials and host volumes. The [publication page review](acquire/work_pages.tsv) distinguishes {pages['work']:,} links to a work, part or catalogue record, {pages['host']:,} links to the host and {pages['authority']:,} links to sources that cite or list it. This review and the HTTP checks can cover the same URLs. The [review index](acquire/work_reviews.tsv) connects {len({k for k, _ in reviews}):,} reviews to {len({k for _, k in reviews}):,} reviewed works through {len(reviews):,} directed links. No tablet citation is inherited through a review.
* **eBL** returned {fragments:,} of {frags[0]['total']:,} Ur III search positions. {sum(1 for x in frags if x.get('status')==500):,} offsets failed with HTTP 500 even at the smallest page size. The media pass retrieved {len(meta('ebl_media')['receipts']):,} inventories. Targeted requests for {endpoints.total():,} distinct fragment identifiers, including join partners, gave {endpoints[200]:,} records and {endpoints[404]:,} HTTP 404 responses.
* **[eBL detail](acquire/ebl.md)** is partial. Across Girsu, {api['http_200'] + api['mixed_200_404']:,} P numbers have at least one successful individual response. Another {api['bulk_record']:,} have accepted search evidence and no successful individual response. The count of P numbers with only an HTTP 404 response is {api['http_404']:,}. These are retrieval states and do not decide identity. The search alone cannot supply every dimension, join or editorial change.
* **[AfO](acquire/afo.md)** returned {register['unique_entries']:,} distinct register records from {register['searched']:,} search terms. These give {register['assignments']:,} register assignments and {discussions.total():,} discussion citations. Work assignments are asserted for {discussions['asserted']:,}, tentative for {discussions['candidate']:,} and missing for {discussions['unassigned']:,}. The eBL traditional-reference query checked {traditional['searched']:,} terms and returned matches on {traditional['objects']:,} Girsu records. Matching the wording of a citation alone cannot settle a disputed identification.
* **Access checks** recorded {sum(r['status']==200 for r in samples):,} successful responses to {len(samples):,} [CDLI probes](evidence/cdli_media.json) across media, records and viewers, including {jpeg:,} labelled JPEG. [BDTNS](evidence/bdtns_links.json) returned image headers with HTTP 200 for {headers:,} of {len(bdtns):,} probes. A header can confirm a response without verifying the pictured object. A direct link names a file or image service. Permissions and availability can change.
"""


def summary(root=ROOT, directory=None):
    directory = directory or root / "reports"
    proof, counts, states = metrics(directory)
    total = proof["scope"]["tablets"]
    output, audit = proof["export"], proof["editions"]
    works = list(rows(directory/"works.csv"))
    if (len(works) != output["works"]
            or sum(int(w["tablets"]) for w in works) != output["work_tablet_pairs"]):
        raise ValueError("Publication totals disagree with the reverse index")
    if len(works) != len({w["key"] for w in works}):
        raise ValueError("Duplicated publication key")

    def table(labels):
        table = ["| Evidence | All P numbers | Without ATF | No accepted match |",
                 "|---|---:|---:|---:|"]
        for title, metric in labels:
            v = counts[metric]
            table.append(f"| {title} | {v['accepted']:,} | {v['no_atf']:,} | {total-v['accepted']:,} |")
        return "\n".join(table)

    sources = table([
        ("CDLI current record","source.cdli"), ("BDTNS number","identifier.bdtns"),
        ("BDTNS detail","source.bdtns"), ("ORACC catalogue or edition","source.oracc"),
        ("eBL fragment number","identifier.ebl"), ("eBL search record","source.ebl_search"),
        ("FactGrid item","identifier.factgrid"), ("British Museum object key","identifier.bm"),
        ("Louvre object key","identifier.louvre"), ("Yale Peabody number","identifier.yale_peabody"),
        ("Princeton finding-aid component","identifier.princeton")])
    physical = table([
        ("Collection","documented.collection"), ("Museum record","documented.museum_record"),
        ("Inventory number","documented.museum_no"), ("Accession number","documented.accession_no"),
        ("Excavation mark","documented.excavation_no"), ("Department","documented.department"),
        ("Dimensions","documented.dimensions"), ("Dimensions converted to mm","documented.dimensions_mm"),
        ("Material","documented.material"), ("Preservation","documented.preservation"),
        ("Provenience","documented.provenience"), ("Acquisition","documented.acquisition"),
        ("Date","entry_document.date"), ("Genre","entry_document.genre"),
        ("Located month expression in registered ATF","observation.month_formula"),
        ("Located short Simurrum year formula","observation.year_formula")])
    media = table([
        ("Direct visual resource","direct.visual"), ("Direct photograph","direct.photo"),
        ("Direct photograph with a credit","direct_photo.credit"),
        ("Direct photograph with rights information","direct_photo.rights"),
        ("Direct photograph with a view label","direct_photo.view_label"),
        ("Direct photograph with a named face","direct_photo.face"),
        ("Direct hand copy","direct.hand_copy"), ("Drawing","entry_resource.drawing"),
        ("3D model or viewer","entry_resource.model_3d"), ("3D file","direct.model_3d"),
        ("Reflectance transformation","entry_resource.reflectance_transformation"),
        ("Transliteration","entry_resource.transliteration"),
        ("Annotated edition","entry_resource.annotated_edition"), ("Translation","entry_resource.translation"),
        ("Explicit transliteration excerpt","excerpt.transliteration"),
        ("Explicit translation excerpt","excerpt.translation"),
        ("BDTNS text with display rows","bdtns_reading.text_rows"),
        ("BDTNS text known from credit","bdtns_reading.text_credit"),
        ("BDTNS seal with display rows","bdtns_reading.seal_rows"),
        ("BDTNS seal known from credit","bdtns_reading.seal_credit"),
        ("Resource limited to the seal legend","seal_legend.any"),
        ("Resource labelled publication scan","entry_resource.publication_scan"),
        ("Editorial contribution","editorial.contribution")])
    bibliography = table([
        ("Reference","entry_bibliography.reference"), ("Linked to a work","entry_bibliography.work"),
        ("Work and supplied locator","entry_bibliography.work_locator"),
        ("Work with DOI","entry_bibliography.work_doi"),
        ("Citation linking to a digital page","entry_bibliography.page_link"),
        ("British Museum catalogue with museum marks","entry_bibliography.museum_locator"),
        ("Primary reference role","entry_citation.primary"), ("Discussion role","entry_citation.discussion"),
        ("Collation role","entry_citation.collation"), ("Correction role","entry_citation.correction"),
        ("Translation reported in a citation","publication_format.translation"),
        ("Unpublished work or manuscript","entry_bibliography.unpublished")])
    relations = table([(label, "entry_relationship." + k) for k, label in (
        ("internal","Link to another in-corpus record"), ("join","Join"), ("component","Component"),
        ("envelope","Envelope"), ("duplicate","Duplicate record"), ("copy","Copy"),
        ("edition","Alternative edition"), ("reproduction","Cast or reproduction"),
        ("seal","Seal or impression"), ("composite","Composite or witness"),
        ("rejection","Explicit rejection"))])
    collections = list(rows(directory/"collections.csv"))
    no_holding = Counter(r["object"].get("artifact_type") for r in
                         read(root / "evidence/cdli.jsonl.gz") if not r["object"].get("collection"))
    collection_rows = []
    for r in collections[:12]:
        fields = (r["collection"].replace("|","\\|"), *(f"{int(r[k]):,}" for k in (
            "records","no_atf","source.bdtns","documented.dimensions",
            "direct.photo","direct.hand_copy","entry_bibliography.work_locator")))
        collection_rows.append("| " + " | ".join(fields) + " |")

    institutions = sum(bool(w.get("school") or w.get("institution")) for w in works)

    def has(field):
        return sum(bool(w[field]) for w in works)
    credits = sum(bool(w["authors"] or w["editors"] or w["contributors"]) for w in works)
    issues, affected = Counter(), set()
    for row in read(directory/"issues.jsonl.gz"):
        issues[row["issue"]["kind"]] += 1
        affected.add(row["source_id"])
    work_issues = sum(1 for _ in read(directory/"work_issues.jsonl.gz"))
    inputs = proof["scope"].get("canonical_files_verified")
    canonical = f" {inputs:,} canonical files," if inputs else ""
    original_checks = ""
    if "calendar_lines_verified" in audit:
        original_checks = (f" The comparison checked all {audit['originals_verified']:,} registered originals "
                           f"and {audit['calendar_lines_verified']:,} calendar expressions against their source lines.")
    return f"""# Girsu catalogue coverage

The export contains **{output['catalogue']:,} entries**. Of these, {audit['numbered']:,} have numbered ATF lines, {audit['no_numbered_lines']:,} have registered ATF without numbered lines and **{audit['no_atf']:,} have no registered ATF**. These are catalogue identifiers. One can represent a fragment, a combined record, a seal, a composite or a retired number.

Counts below are distinct P numbers with at least one confirmed or asserted match. A match can concern a named component. The column without ATF is a subset of the total. The last column includes disputed matches, absent evidence and any excluded historical or contextual references. A gap does not establish that the object lacks that feature.

## Catalogue concordances

{sources}

## Object and text

The first twelve rows count documented observations, including identified components and historical museum records. Measurements may be partial. Separate fields preserve the dimensions of impressions, models and reproductions. Date, genre and other documentary fields use the source's reading.

{physical}

## Images and editions

{media}

A credit can name an institution, a photographer or a printed source. Rights information can be a notice or a terms URL. Each row counts P numbers with at least one such photograph. Individual images of the same tablet may have different rights. See [the resource notes](resources.md) before reuse.

A view label can identify an envelope, a detail or a seal impression. The named-face count requires the source to specify an obverse, reverse or particular edge. Both rows count distinct P numbers with a file or image service.

One image can have several sources. A reference to a printed hand copy, translation, plate or photograph need not include a link to the image or text. The edition rows count resource types. They include composite editions and partial readings. The excerpt rows count an explicit excerpt type or scope and can overlap the edition rows. A BDTNS contributor credit identifies a reading even when no line counts were retained for that section. The distinction applies separately to text and seal. It says nothing about completeness. The Marburg AST indexes are historical. They record {counts['source.relations_ast_cdli']['historical_only']:,} Girsu identifiers in the CDLI volume and {counts['source.relations_ast_bdtns']['historical_only']:,} in the BDTNS volume. The two sets overlap.

## Publications

The [work index](reports/works.csv) groups {output['work_keys']:,} keys into {output['works']:,} works and other bibliographic units. {sum(int(w['tablets'])>0 for w in works):,} have an accepted item-level citation. There are {output['work_tablet_pairs']:,} distinct accepted work–tablet pairs, including historical references and unpublished works. {output['context_occurrences']:,} observations refer to wider groups or contexts and stay available separately. In total {output['citation_occurrences']:,} citation occurrences produce {output['publication_claims']:,} grouped claims, including labels and disputed readings.

The reverse lookup reaches **{counts['work_index.item']['accepted']:,} distinct P numbers**, including {counts['work_index.item']['no_atf']:,} without ATF. Of those with accepted item citations, {counts['work_index.reference']['accepted']:,} have a bibliographic reference and {counts['work_index.unpublished']['accepted']:,} have an identified manuscript or other explicitly unpublished work. The groups overlap. The {total-counts['work_index.item']['accepted']:,} others lack an accepted item–work pairing in these sources. They may still have collection references, unkeyed citations, inventory notices or publication candidates.

There are {credits:,} entries with structured author, editor or contributor names, {has('title'):,} with titles, {has('year'):,} with dates, {has('publisher'):,} with publishers, {institutions:,} with a school or institution, {has('doi'):,} with work-level DOIs and {has('isbn'):,} with work-level ISBNs. Serial, host-volume and candidate identifiers do not count as identifiers of a chapter. {has('digital_links'):,} works have a separate repository, media manifest, scan, digital library or full-text pointer in the authority data. {has('scoped_links'):,} have a link to a specific part, host, version group or other qualified source. The two counts can overlap.

{bibliography}

The first six rows omit catalogue labels, unpublished material, broader contexts and historical-only citations. A locator is the source's supplied reference, which can include a range or a qualified reading. A digital page link points to a PDF leaf or a specific Internet Archive page in a citation. This count overlaps the separate scan resources. It does not imply that every page was inspected. British Museum inventory and registration marks are independent of printed locators. {proof['records']['empty_cdli_locators']:,} CDLI references contained only a separator, publication note or repeated abbreviation. The original strings remain in the evidence. Citation roles include explicit secondary roles, such as a study reporting a collation. A correction can also occur under a general discussion role. A role count measures distinct P numbers, so several versions of a deposited reading count once.

## Documentary relationships

{relations}

These counts describe the records touched by a relationship, without assuming that each endpoint represents a different tablet. They include both directions where available. A rejection is an attested objection. There are {output['source_relations']:,} original observations and {output['relationships']:,} grouped relationships as seen from the entries. Unidentified impression pointers are separate. The verification found {proof['relationships']['one_way_cdli_within_scope']:,} one-way CDLI observations and {proof['relationships']['unidentified_composites']:,} dummy composite pointers. Identical normalised numbered lines occur in {audit['equal_numbered_groups']:,} groups covering {audit['equal_numbered_tablets']:,} records. Textual agreement by itself establishes no physical identity.

## Largest CDLI holding groups

| Holding | Records | Without ATF | BDTNS detail | Dimensions | Direct photo | Direct copy | Work and locator |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(collection_rows)}

The [full collection table](reports/collections.csv) covers {len(collections):,} groups, including records without a CDLI holding. Multiple holdings can put one P number in several rows. See [the detailed breakdown](reports/breakdown.csv) for every observed combination of source, collection and field. Dimensions include historical reports. Photo and hand-copy counts require a file or image service.

Of {no_holding.total():,} current CDLI records without a collection, {no_holding['seal (not impression)']:,} are classified as “seal (not impression)”. An impression on a tablet can identify a seal even if the seal itself has no known museum location. The tablet's collection and photographs apply to the carrier.

{acquisition(root / 'evidence', states, works)}
## Verification and limits

The [verification record](reports/verification.json) covers {proof['scope']['files']:,} evidence files, {proof['scope']['lookup_tables']:,} lookup tables,{canonical} {proof['lookup']['searchable_aliases']:,} alias rows, {proof['lookup']['indexed_identifiers']:,} indexed identifier observations and every exported citation and relationship endpoint. The registered text comparison found {audit['baseline_tokens_equal']:,} baseline agreements. In the later CDLI snapshot {audit['latest_tokens_differ_or_absent']:,} editions differ or are absent. The canonical files remain unchanged.

The local reverse lookup checked {proof['lookup']['identifier_urls']:,} distinct accepted identifier URLs against {proof['lookup']['identifier_url_pairs']:,} URL–record pairs, excluding project names. {proof['lookup'].get('reference_only_urls',0):,} URLs returned contextual references alone. Exact digital page lookup returned the recorded {output['page_occurrences']:,} citation occurrences for {output['page_queries']:,} distinct leaf addresses, including disputed references at those addresses. The audit also compared {output['resource_urls']:,} distinct file, viewer and edition addresses against the exported resources. Of these, {output['accepted_resource_urls']:,} have an accepted match and {output['shared_resource_urls']:,} occur on several records.{original_checks} Live service responses are recorded separately where tested.

The [export audit](audit.py) searched every accepted museum, accession, excavation or other inventory mark containing digits. All {output['searched_marks']:,} observations on {output['records_with_marks']:,} records returned their own record, including {output['no_atf_marks']:,} observations on {output['no_atf_with_marks']:,} records without ATF. The audit also tested {output['short_istanbul']:,} short L forms against their Istanbul entries.

All {output['work_queries']:,} unambiguous work labels with accepted tablet references and {output['item_queries']:,} short item queries in recognised series returned the expected records. Of these, {output['work_queries_with_other_hits']:,} work labels and {output['item_queries_with_other_hits']:,} item queries returned additional readings, including overlapping publication keys, volume titles and museum series. The test checks retrieval of cited records. It makes no claim that each label denotes a unique object. A further {output['ambiguous_work_labels']:,} labels had no unique work assignment.

The audit also searched {output['compound_queries']:,} complete references whose headings resolve to a single work and whose printed wording falls outside the usual page or item pattern. Every expected P number was retrievable. In {output['compound_queries_with_other_hits']:,} cases the same search found further readings. The result can include the edition of one tablet and comparisons with other tablets. See [compound and indirect references](citations.md#compound-and-indirect-references) for examples.

The [object and text review register](reports/issues.jsonl.gz) contains {sum(issues.values()):,} observations affecting {len(affected):,} P numbers. The [work register](reports/work_issues.jsonl.gz) contains {work_issues:,} observations. These include formatting differences, attribution limits and explicit source warnings. They cannot be treated as counts of catalogue errors. Among them are {issues['factgrid_crossed_aliases']:,} warnings about crossed FactGrid alternatives and {issues['bm_link_inventory_conflict']:,} warnings about British Museum keys. Validators test internal consistency and source fidelity. Adjudicating every reading requires scholarly review.

Use [availability by P number](reports/availability.csv) with the [state definitions](AVAILABILITY.md) and [coverage by type](reports/coverage.csv) to distinguish a source's explicit negative from a failed retrieval, a historical or candidate match and a missing lead. Restrictions and reuse conditions are in [the source notes](SOURCES.md).
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, default=ROOT/"reports")
    parser.add_argument("--output", type=Path, default=ROOT/"COVERAGE.md")
    args = parser.parse_args()
    args.output.write_text(summary(ROOT, args.reports), encoding="utf-8")


if __name__ == "__main__":
    main()
