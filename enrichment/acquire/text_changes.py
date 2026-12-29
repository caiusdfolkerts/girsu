"""Locate CDLI editorial changes relative to Girsu's registered transcripts.

No changed readings, translations or annotations are redistributed. Coordinates
are one-based line numbers in the two original ATF sources, including blanks.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import difflib
import hashlib
from pathlib import Path
import re

from .cdli import artifact
from .cdli_inputs import snapshots
from .corpus import Snapshot
from ..common import ROOT, compact, p_number, read, write


def kind(line):
    if line.startswith("&"):
        return "header"
    if line.startswith(("#tr.", "#translation:")):
        return "translation"
    if line.startswith("#lem"):
        return "lemmas"
    if line.startswith("#"):
        return "annotation"
    if line[0] not in "@$<>" and re.match(r"\S+\.\s+\S", line):
        return "numbered"
    return "structure"


def compared(text):
    return [(number, kind(line), line) for number, content in enumerate(text.splitlines(), 1)
            if (line := " ".join(content.split()))]


def region(rows):
    if rows:
        return {"lines": [rows[0][0], rows[-1][0]], "types": dict(Counter(x[1] for x in rows))}


def differences(original, current):
    left, right = compared(original), compared(current)
    sequence = difflib.SequenceMatcher(None, [a[2] for a in left], [a[2] for a in right], autojunk=False)
    changes, affected = [], set()
    for op, i, j, k, end in sequence.get_opcodes():
        if op == "equal":
            continue
        old, new = left[i:j], right[k:end]
        changes.append(compact(dict(operation=op, registered=region(old), later=region(new))))
        affected.update(a[1] for a in old + new)
    # This is a conservative notation check. A hyphen can matter in ATF.
    numbered = [[x[2] for x in lines if x[1] == "numbered"] for lines in (left, right)]
    form = [[re.sub(r"[- ]+", "", line) for line in lines] for lines in numbered]
    return compact(dict(affected=sorted(affected), spans=changes,
                        numbered_lines=[len(lines) for lines in numbered],
                        same_numbered_lines=numbered[0] == numbered[1],
                        same_after_removing_spaces_and_hyphens=form[0] == form[1]))


def collect(repo, cache, directory=ROOT):
    anchors = {r["source_id"]:r["details"]["atf"] for r in read(directory/"evidence/girsu.jsonl.gz")
               if "atf" in r["details"]}
    wanted = {}
    counts = Counter()
    for pid, _, row in snapshots(directory/"inputs"):
        if pid not in anchors:
            continue
        if not row:
            counts["not_retrieved"] += 1
            continue
        profile = (row.get("inscription") or {}).get("profile", {})
        if anchors[pid]["tokens_sha256"] == profile.get("tokens_sha256"):
            counts["same"] += 1
        else:
            wanted[pid] = profile
    later = {}
    pages = sorted(cache.glob("girsu-????.gz")) + sorted(cache.glob("current-P*.gz"))
    for page in pages:
        for record in read(page):
            pid = p_number(record["id"])
            if pid not in wanted:
                continue
            atf = (record.get("inscription") or {}).get("atf") or ""
            if atf and hashlib.sha256(atf.encode()).hexdigest() != wanted[pid].get("sha256"):
                raise ValueError(f"Different CDLI snapshot for {pid}")
            later[pid] = atf
    if later.keys() != wanted.keys():
        raise ValueError("Missing updated CDLI search pages")
    rows = []
    for item in Snapshot(repo).rows("originals"):
        pid = item["source_id"]
        if item["kind"] != "registered" or pid not in later:
            continue
        old = base64.b64decode(item["original_bytes_b64"], validate=True).decode()
        if hashlib.sha256(" ".join(old.split()).encode()).hexdigest() != anchors[pid]["tokens_sha256"]:
            raise ValueError(f"Different Girsu registration for {pid}")
        info = differences(old, later.pop(pid))
        if not info.get("spans"):
            raise ValueError(f"No changed span at {pid}")
        n, m = info["numbered_lines"]
        counts["line_count_change" if n != m else "same_numbered" if info["same_numbered_lines"]
               else "numbered_change"] += 1
        info["registered_sha256"] = item["sha256"]
        if sha := wanted[pid].get("sha256"):
            info["later_sha256"] = sha
        evidence = dict(source="text_changes", source_id=pid, url=artifact(pid)+"/history/atf",
                        basis="Girsu registered original and later CDLI ATF on the same P number",
                        status="confirmed", details=info)
        if "header" in info["affected"] or (n and not m):
            evidence["issues"] = [dict(kind="changed_atf_header" if "header" in info["affected"]
                                       else "removed_numbered_content")]
        rows.append(evidence)
    if later:
        raise ValueError(f"No original records for {sorted(later)}")
    print(counts)
    return sorted(rows, key=lambda row: row["source_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path("."))
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    print(write(ROOT/"evidence/text_changes.jsonl.gz", collect(args.repository, args.cache)))
