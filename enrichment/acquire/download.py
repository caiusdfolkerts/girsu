"""Run one finite, restartable download queue against a seeded working cache.

Use the same arguments after interruption. Successful responses in the cache
are the checkpoints. Run each source at most once and point all clients at
the same cache. This command never rebuilds the public SQLite database.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import errno
import fcntl
import json
from pathlib import Path
import runpy
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import traceback

from ..common import ROOT
from .checkpoint import save, save_json

TRANSIENT = 75
ACCESS = 77
DELAY = {"bdtns": 6, "ebl": 12, "cdli": 0}  # CDLI uses its own shared clock.


def transient(error):
    """Retry transport failures, never a denial, a bad certificate or a new format."""
    import requests
    if isinstance(error, requests.exceptions.SSLError):
        return False
    if isinstance(error, requests.HTTPError):
        return error.response is not None and error.response.status_code in {408, 500, 502, 503, 504}
    if isinstance(error, sqlite3.OperationalError):
        return getattr(error, "sqlite_errorcode", None) in {
            sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_FULL}
    return isinstance(error, (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError,
                              requests.exceptions.ContentDecodingError, TimeoutError, ConnectionError)) or (
        isinstance(error, OSError) and error.errno in {errno.ENOSPC, errno.ENETDOWN, errno.ENETUNREACH})


def worker(module, args):
    """Run an adapter in its own process. Retain the original diagnostic."""
    import requests
    sys.argv = [module, *args]
    try:
        runpy.run_module("enrichment.acquire." + module, run_name="__main__")
    except (Exception, SystemExit) as exc:
        if isinstance(exc, SystemExit) and exc.code in (0, None):
            return 0
        traceback.print_exc()
        if transient(exc):
            return TRANSIENT
        if ((isinstance(exc, requests.HTTPError) and exc.response is not None
             and exc.response.status_code in {401, 403, 429, 451})
                or "robots" in str(exc).casefold() or "access limited" in str(exc).casefold()):
            return ACCESS
        # A new layout halts this endpoint. Independent sources of file
        # information are still useful even if a single index has changed.
        return 1
    return 0


def plan(site, root, cdli, ids, until):
    """Yield the next command *after* examining the preceding step's results."""
    cache = root / site
    base = ("--cache", cache)
    catalogue = (*base, "--cdli", cdli)
    evidence = ROOT / "evidence"
    if site == "bdtns":
        from .bdtns_crosswalk import browse
        from .pipeline import pending_bdtns
        oracc = evidence / "oracc.jsonl.gz"
        details = ("bdtns", *catalogue, "--oracc", oracc, "--evidence", evidence, "--fetch")
        if not (cache / "bdtns.sqlite").exists() or pending_bdtns(cache, cdli, oracc):
            yield details
        for kind, args in (("index", ()), ("reverse", ("--all-for", cdli))):
            state = browse(cache)[1][kind]
            if not state["total"] or state["scanned"] != state["total"]:
                yield ("bdtns_index", *base, *args)
        for _ in range(2):
            pending = pending_bdtns(cache, cdli, oracc)
            if not pending:
                break
            yield details
        pending = pending_bdtns(cache, cdli, oracc)
        save(cache / "outstanding.txt", "".join(k + "\n" for k in pending).encode())
        if pending:
            raise ValueError(f"{len(pending)} BDTNS detail responses outstanding, see outstanding.txt")
    elif site == "ebl":
        leads = ("ebl_leads", "--cache", root, "--cdli", cdli)
        direct = ("ebl", *catalogue, "--fetch", "--output", evidence / "ebl.jsonl.gz")
        media = ("ebl_media", *base, "--fetch")
        # Newly available BDTNS resource labels include alternative eBL keys.
        # Read both the current cache and the larger cache after the main pass.
        if (root / "bdtns/bdtns.sqlite").is_file():
            yield leads
        yield (*direct, "--priority-only")
        yield ("ebl_index", *catalogue, "--fetch", "--retry-gaps")
        yield media
        if (root / "bdtns/bdtns.sqlite").is_file():
            yield leads
        yield (*direct, "--priority-only")
        yield media
        # The remaining single records supply extra joins or reciprocal links.
        if until is not None:
            yield (*direct, "--until", until.isoformat())
    elif site == "cdli":
        linked = root / "linked"
        yield ("cdli_checks", *base, "--linked", linked / "bulk", "--redirects")
        yield ("cdli_targets", *base, "--linked", linked / "targets", "--check-missing")
        yield ("cdli_works", *base, "--linked", linked / "bulk", "--fetch")
        yield ("cdli_photos", *base, "--fetch")
        yield ("cdli_assets", *base, "--ids", ids, "--prioritize", evidence / "cdli_media.jsonl.gz",
               *(("--until", until.isoformat()) if until is not None else ()))
    else:
        raise ValueError(site)


def pause(cache, seconds, deadline):
    end = min(deadline, time.time() + seconds)
    while time.time() < end and not (cache / "stop-queue").exists():
        time.sleep(max(0, min(15, end - time.time())))


def invoke(step, log, lock, cache, deadline):
    """No competing writer even if the driver is killed before its child."""
    cmd = [sys.executable, "-B", "-u", "-m", "enrichment.acquire.download", "_step", *map(str, step)]
    with log.open("ab", buffering=0) as out:
        out.write((datetime.now(timezone.utc).isoformat() + "  " + " ".join(cmd[5:]) + "\n").encode())
        with subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, pass_fds=(lock.fileno(),)) as proc:
            try:
                while True:
                    try:
                        return proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        if time.time() > deadline or (cache / "stop-queue").exists():
                            proc.terminate()
                            return TRANSIENT
                        # The sparsest progress log normally advances every 220 s.
                        if time.time() - log.stat().st_mtime > 1800:
                            out.write(b"No progress for 30 minutes. Reopening cached queue.\n")
                            proc.terminate()
                            return TRANSIENT
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        proc.kill()


def run(args, lock):
    cache = args.cache / args.site
    path = cache / "queue.json"
    log = cache / "queue.log"
    deadline = args.until.timestamp() if args.until else float("inf")
    stages, deferred = [], {}
    state = {"source": args.site, "until": args.until.isoformat() if args.until else None,
             "completed": stages, "deferred": deferred}

    def update(status, **extra):
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        save_json(path, dict(state, status=status, updated=stamp, **extra))
        print(stamp, args.site, status, extra, flush=True)

    def halted():
        if (cache / "stop-queue").exists():
            update("stopped")
            return True
        if time.time() >= deadline:
            update("time_limit")
            return True
        return False

    if path.exists() and json.loads(path.read_bytes()).get("status") == "access_review":
        raise RuntimeError(f"Review the site's policy and the response in {log} before retiring {path}")
    if halted():
        return 0
    update("checking_cache")
    try:
        for step in plan(args.site, args.cache, args.cdli, args.ids, args.until):
            if step[0] in deferred:
                continue
            failures = 0
            while not halted():
                if shutil.disk_usage(cache).free < 1024**3:
                    update("waiting_for_space", stage=step[0])
                    pause(cache, 120, deadline)
                    continue
                pause(cache, DELAY[args.site], deadline)
                if halted():
                    return 0
                update("running", stage=step[0], attempt=failures + 1)
                result = invoke(step, log, lock, cache, deadline)
                if halted():
                    return 0
                if result == 0:
                    stages.append(step[0])
                    break
                optional = step[0] in {"cdli_checks", "cdli_targets", "cdli_works", "cdli_photos",
                                        "ebl_index", "ebl_leads", "ebl_media"}
                if optional and (result == 1 or (result == TRANSIENT and failures >= 4)):
                    deferred[step[0]] = result
                    update("stage_review", stage=step[0])
                    break
                if result not in {TRANSIENT, -signal.SIGKILL, -signal.SIGTERM, -signal.SIGABRT}:
                    update("access_review" if result == ACCESS else "review", stage=step[0], code=result)
                    return result
                delay = min(1800, 90 * 2**min(5, failures))
                update("retry", stage=step[0], delay=delay, code=result)
                pause(cache, delay, deadline)
                failures += 1
            else:
                return 0
    except Exception as exc:
        update("review", error=str(exc))
        raise
    update("review" if deferred else "finished")
    return 1 if deferred else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", choices=DELAY)
    parser.add_argument("--cache", type=Path, required=True, help="parent of the three working caches")
    parser.add_argument("--cdli", type=Path, required=True, help="scoped current catalogue JSONL.gz")
    parser.add_argument("--ids", type=Path, required=True)
    parser.add_argument("--until", type=datetime.fromisoformat, help="Optional explicit cutoff. By default run to completion.")
    args = parser.parse_args()
    if args.until and args.until.tzinfo is None:
        parser.error("--until must include the timezone")
    cache = args.cache / args.site
    cache.mkdir(parents=True, exist_ok=True)
    with (cache / "queue.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("A worker already holds this cache", file=sys.stderr)
            return TRANSIENT
        return run(args, lock)


if __name__ == "__main__":
    if sys.argv[1:2] == ["_step"]:
        sys.exit(worker(sys.argv[2], sys.argv[3:]))
    sys.exit(main())
