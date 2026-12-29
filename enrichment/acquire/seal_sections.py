"""Locate registered seal sections and compare already identified impressions.

A section on a carrier and a composite seal have separate P identities.
Only CDLI relations supply the endpoints. A matching inscription cannot create
a new association or assign an ordinal to an unnumbered impression.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import re

from .cdli import artifact
from .corpus import Snapshot
from .edition_audit import registered
from ..common import ROOT, compact, read, status_of, write


def sections(text):
    """Retain the actual section marker, ATF offsets and numbered line count."""
    parts = text.splitlines()
    # Columns divide a single legend, including when the first column
    # has no heading. Keep offsets in the original, unfiltered ATF.
    tags = [(index, tag) for index, row in enumerate(parts)
            if (tag := row.strip()).startswith("@") and tag.split(None, 1)[0] != "@column"]
    tags.append((len(parts), ""))
    for (start, tag), (stop, _) in zip(tags, tags[1:]):
        if not re.fullmatch(r"@seal(?:\s+\d+)?", tag):
            continue
        lines = registered("\n".join(parts[start+1:stop]))
        yield (dict(marker=tag, atf_lines=[start+1, stop], numbered_lines=len(lines),
                    forms=sum(map(len, lines))), lines)


def observation(row, item, challenged):
    """Keep retired assertions with their source, even when once reciprocal."""
    data = row.get("details", {})
    historical = (row.get("scope") == "historical" or data.get("scope") == "historical"
                  or data.get("snapshot") == "base" or item.get("target_snapshot") == "base"
                  or item.get("scope") in ("historical", "historical catalogue entries"))
    status = status_of(row, item)
    if item["link_id"] in challenged and status != "unresolved":
        status = "candidate"
    if historical and status == "confirmed":
        status = "asserted"
    return dict(item, status=status, scope="historical" if historical else None)


def compare_target(item, original, parts, inside):
    pid = item["target"]
    # Do not use whitespace, structural markers, or a lone unreadable x as
    # positive evidence. Report every textual match in a multi-seal record.
    same = [i+1 for i, (_, body) in enumerate(parts)
            if original and any(original) and body == original]
    if pid not in inside:
        state = "outside_corpus"
    elif original is None:
        state = "no_registered_target"
    elif not any(original):
        state = "no_comparable_target_forms"
    elif not parts:
        state = "no_registered_section"
    elif not any(part[0]["forms"] for part in parts):
        state = "no_comparable_section_forms"
    elif same:
        state = "same_normalized_sequence"
    else:
        state = "not_identical"
    return compact(dict(link_id=item["link_id"], symbol=item.get("symbol"),
                        target=pid, status=item["status"], scope=item.get("scope"),
                        comparison=state, matching_ordinals=same,
                        target_numbered_lines=None if original is None else len(original)))


def collect(directory, repo):
    from .attributions import comparisons
    challenged = {review["event"] for r in comparisons(directory)
                  if (review := r["details"].get("qualifications", {}).get("object_text")) and "event" in review}
    links, unknown = defaultdict(list), {}
    inside, targets = set(), set()
    for row in read(directory/"cdli.jsonl.gz"):
        pid = row["source_id"]
        inside.add(pid)
        if row.get("details", {}).get("unidentified_seal_links"):
            unknown[pid] = row["details"]["unidentified_seal_links"]
        for item in row.get("relations", ()):
            if item["kind"] == "impression_of":
                links[pid].append(observation(row, item, challenged))
                targets.add(item["target"])

    parts, originals, texts = {}, {}, {}
    for item in Snapshot(repo).rows("originals"):
        if item["kind"] != "registered":
            continue
        pid = item["source_id"]
        data = base64.b64decode(item["original_bytes_b64"], validate=True)
        if sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Girsu original hash mismatch for {pid}")
        if pid in targets:
            originals[pid] = registered(data.decode())
        if b"@seal" in data:
            if located := list(sections(data.decode())):
                parts[pid] = located
        if pid in links or pid in parts or pid in unknown:
            texts[pid] = item["sha256"]

    tally = Counter()
    for pid in sorted(set(parts) | set(links) | set(unknown)):
        located = parts.get(pid, [])
        comparisons = [compare_target(item, originals.get(item["target"]), located, inside)
                       for item in links[pid]]
        tally.update(r["comparison"] for r in comparisons)
        details = compact(dict(scope="cross_check", registered_sha256=texts.get(pid),
                               sections=[item for item, body in located], observations=comparisons,
                               unidentified_link_ids=unknown.get(pid)))
        if not located:
            details["section_status"] = ("no_atf" if pid not in texts else "no_seal_marker")
        yield dict(source="seal_sections", source_id=pid, url=artifact(pid), status="asserted",
                   basis="Registered ATF section marks and CDLI impression link IDs", details=details)
    print(tally)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path("."))
    args = parser.parse_args()
    directory = ROOT/"evidence"
    print(write(directory/"seal_sections.jsonl.gz", collect(directory, args.repository)))
