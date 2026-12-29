"""Resume the three main catalogues and verify a local build.

Run in a working copy. A bare invocation with --db builds offline from the
shipped evidence. Select --fetch or --replay to regenerate major sources.
Each adapter commits individual responses or pages before the next request.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

from ..common import ROOT, read, sha


def step(module, *args):
    print("Running", module, flush=True)
    subprocess.run([sys.executable, "-u", "-m", "enrichment.acquire." + module,
                    *map(str, args)], check=True)


def pending_bdtns(cache, catalogue, oracc):
    """Use exactly the same union of leads as the record reader."""
    from . import bdtns
    ids, links = bdtns.mapping(catalogue)
    wanted = set(links) | bdtns.index_targets(cache, ids) | bdtns.LEADS
    labels = bdtns.oracc_mapping(oracc, ids)
    wanted.update(labels)
    wanted.update(bdtns.additional_links(oracc.parent, ids, links, labels))
    db = sqlite3.connect((cache / "bdtns.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    try:
        cached = {bid for bid, in db.execute("SELECT bid FROM pages")}
    finally:
        db.close()
    return sorted(wanted - cached)


def bdtns_run(cache, current, fetch):
    folder = ROOT / "evidence"
    oracc = folder / "oracc.jsonl.gz"
    args = ("--cache", cache, "--cdli", current, "--oracc", oracc, "--evidence", folder)
    if fetch:
        from .bdtns_crosswalk import browse
        for name, options in (("index", ()), ("reverse", ("--all-for", current))):
            state = browse(cache)[1][name]
            if not state["total"] or state["scanned"] < state["total"]:
                step("bdtns_index", "--cache", cache, *options)
                time.sleep(5)
        step("bdtns", *args, "--fetch")
        # Access refusals, format changes and repeated failures stop the
        # adapter. Only isolated, uncached requests reach this second pass.
        if pending_bdtns(cache, current, oracc):
            time.sleep(60)
            step("bdtns", *args, "--fetch")
    pending = pending_bdtns(cache, current, oracc)
    (cache / "outstanding.txt").write_text("".join(bid + "\n" for bid in pending))
    print(len(pending), "BDTNS records still outstanding", flush=True)
    step("bdtns_crosswalk", "--cache", cache)
    links = folder / "work_links.jsonl.gz"
    previous = sha(links) if links.exists() else None
    extraction = ("--output", folder / "bdtns.jsonl.gz")
    step("bdtns", *args, *extraction, *(["--work-links", links] if previous else ()))
    step("bdtns_remarks", "--cache", cache, "--pending", cache / "unreviewed.tsv")
    step("work_links", "--cache", cache)
    if sha(links) != previous:
        # A newly cited B number can supply a reviewed concordance for the
        # very record that introduced it. Compare again against those pairs.
        step("bdtns", *args, *extraction, "--work-links", links)


def ebl_run(cache, current, fetch, limit):
    options = ["--cache", cache, "--cdli", current]
    net = ["--fetch"] if fetch else []
    # The hosts' crawl delay also applies across command boundaries.
    def stage(module, *args):
        if fetch:
            time.sleep(12)
        step(module, *args, *net)
    if not (cache / "all").exists():
        if not fetch:
            raise FileNotFoundError(cache / "all")
        stage("ebl", *options, "--limit", 0)
    stage("ebl_index", *options)
    stage("afo", "--cache", cache / "afo")
    budget = [] if limit is None else ["--limit", limit]
    stage("ebl", *options, "--priority-prefix", "AO.27506", *budget,
          "--output", ROOT / "evidence/ebl.jsonl.gz")
    stage("ebl_references", "--cache", cache)


def remaining_ebl(cache, current, fetch, limit):
    """Reconcile the cross-links only after all selected primary exports exist."""
    if not (cache/"all").is_file():
        return
    args = ("--cache", cache)
    if fetch:
        time.sleep(12)
    # A caller's explicit request cap includes all new fragment checks.
    step("ebl_supplement", *args, "--cdli", current,
         *(["--fetch","--components","--partners"] if fetch and limit is None else []))
    if fetch and limit is None:
        # A partner can supply its own reciprocal P number.
        step("ebl", *args, "--cdli", current, "--output", ROOT / "evidence/ebl.jsonl.gz")
        step("ebl_supplement", *args)
    if fetch:
        time.sleep(12)
    step("ebl_media", *args, *(["--fetch"] if fetch else []))


def cdli_run(cache, linked, ids, current, fetch, assets):
    folder = ROOT / "evidence"
    args = ("--cache", cache)
    if fetch:
        step("cdli_api", *args, "--single", "--url", "https://cdli.earth/robots.txt",
             "--label", "robots", "--mime", "text/plain")
        step("cdli_gaps", *args, "--ids", ids, "--facets")
        step("cdli_inputs", *args, "--ids", ids)
    step("cdli", *args)
    step("current", "--output", current)
    if fetch:
        step("cdli_rdf", "--cache", linked, "--cdli", current, "--ids", ids)
        step("cdli_checks", *args, "--linked", linked, "--redirects")
        step("cdli", *args)
    step("cdli_works", *args, "--linked", linked, *(["--fetch"] if fetch else []))
    step("cdli_media", *args, "--linked", linked)
    if fetch or any(cache.glob("page-P*.gz")):
        step("cdli_photos", *args, *(["--fetch"] if fetch else ()))
        if fetch and assets:
            step("cdli_assets", *args, "--ids", ids, "--prioritize", folder / "cdli_media.jsonl.gz")
        step("cdli_media", *args, "--linked", linked)
    step("factgrid_aliases")


def museum_links(cache, current=None):
    """Recheck numbered cases before using their registrations in eBL."""
    from . import bm, bm_rdf
    from .relations_ast_index import local
    museum = cache / "bm"
    evidence = ROOT / "evidence"
    if not local(museum / f"{bm_rdf.SHA}.nq.gz"):
        print("BM RDF not cached. Keeping the separate BM review and case snapshots.")
        return
    if all(local(museum / name) for name in (f"{bm.DIGEST}.jsonl.gz", "cbt1.txt.gz", "cbt2.txt.gz")):
        # Re-evaluate the independent number and registration fields against
        # the same BDTNS snapshot. Replay only previously observed URL receipts.
        if current and local(current) and local(evidence / "bm.jsonl.gz"):
            archive = evidence / "bm.jsonl.gz"
            step("bm", "--cache", museum, "--cdli", current, "--archived-locators", archive,
                 "--bdtns", evidence / "bdtns.jsonl.gz", "--output", archive)
            step("british", "--cache", museum, "--bm", archive, "--output", evidence / "british.jsonl.gz")
        step("british_review", "--cache", museum, "--evidence", evidence,
             "--output", evidence / "british_review.jsonl.gz")
        step("bm_components", "--cache", museum)
    else:
        print("BM collection export or printed catalogue absent. Keeping the review and case snapshots.")


def comparisons(cache, selected):
    """Recompute cross-source checks from the same observation snapshot.

    The historical PDF and museum RDF comparisons need their own private
    inputs. Never start an independent download during an offline replay.
    """
    from .relations_ast_index import filename, local
    if "bdtns" in selected:
        ast = cache / "relations"
        if all(local(ast / filename("bdtns", i)) for i in range(5)):
            step("relations_ast", "--cache", ast, "--only", "bdtns")
        else:
            print("AST PDFs not cached. Keeping the separate Marburg snapshot.")
    if "cdli" in selected:
        step("edition_nsgu")
        step("jagersma", "--cdli", cache / "current.jsonl.gz")
    if "bdtns" in selected or "cdli" in selected:
        step("glyptic_flags")
        # These print indexes require the full, inspected edition or
        # original. Recheck their anchors when refreshing their inputs.
        for module in ("headbands", "textiles"):
            if (ROOT / "evidence" / (module + ".jsonl.gz")).exists():
                step(module)
    step("reviewed")
    step("documentary")
    step("inventory_review")
    step("concordance")
    step("cdli_bibliography", *(["--cache", cache / "cdli"] if "cdli" in selected else []))
    # Store line references after all observation writers have stopped.
    step("measurements")


def assemble(db, reports, repo, replace, data=None):
    from .. import Catalogue
    from ..build import build
    from ..report import report
    from ..verify import verify
    build(db, replace=replace)
    with Catalogue(db) as catalogue:
        result = verify(catalogue, ROOT / "evidence", repo)
        if data:
            from ..entry import export
            from ..audit import audit
            print("Exporting work and tablet catalogues", flush=True)
            export(catalogue, data)
            result["export"] = audit(catalogue, data)
        print(report(catalogue, reports, data))
        (reports / "verification.json").write_text(json.dumps(result, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--data", type=Path, help="also export and verify both standard JSONL files")
    parser.add_argument("--repo", type=Path, help="verify against the Girsu repository")
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--cache", type=Path)
    group = parser.add_mutually_exclusive_group()
    for flag in ("fetch", "replay"):
        group.add_argument("--" + flag, nargs="+", choices=("cdli", "ebl", "bdtns"))
    parser.add_argument("--assets", action="store_true", help="also browse the slow CDLI asset index")
    parser.add_argument("--ebl-limit", type=int, help="cap new individual fragment requests")
    args = parser.parse_args()
    selected = args.fetch or args.replay or []
    if args.db.exists() and not args.replace:
        parser.error("Choose a new --db or specify --replace")
    if selected and not args.cache:
        parser.error("--fetch and --replay require --cache")
    if selected:
        import fcntl
        cache = args.cache
        cache.mkdir(parents=True, exist_ok=True)
        with (cache / "campaign.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            ids, current = cache / "ids.txt", cache / "current.jsonl.gz"
            online = bool(args.fetch)
            if args.repo and online and "cdli" in selected:
                step("corpus", "--repo", args.repo, "--ids", ids)
            else:
                ids.write_text("".join(r["source_id"] + "\n" for r in read(ROOT / "evidence/girsu.jsonl.gz")))
            if "cdli" in selected:
                cdli_run(cache / "cdli", cache / "linked/bulk", ids, current, online, args.assets)
            if "ebl" in selected or "bdtns" in selected:
                step("current", "--output", current, "--priority", cache / "ebl/priority-current.tsv")
            if "ebl" in selected:
                ebl_run(cache / "ebl", current, online, args.ebl_limit)
            if "bdtns" in selected:
                bdtns_run(cache / "bdtns", current, online)
            museum_links(cache, current)
            if args.repo and ("cdli" in selected or "bdtns" in selected):
                step("seal_sections", "--repository", args.repo)
                step("date_lines", "--repository", args.repo)
            if "ebl" in selected or "bdtns" in selected:
                remaining_ebl(cache / "ebl", current, online and "ebl" in selected, args.ebl_limit)
            targets = cache / "linked/targets"
            if "cdli" in selected and (online or (targets / "batches.json").exists()):
                step("cdli_targets", "--cache", cache / "cdli", "--linked", targets,
                     "--check-missing" if online else "--offline")
            comparisons(cache, selected)
    assemble(args.db, args.reports or args.db.parent / "reports", args.repo, args.replace, args.data)


if __name__ == "__main__":
    main()
