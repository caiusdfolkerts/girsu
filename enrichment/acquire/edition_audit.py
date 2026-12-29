"""Check the contents of same-P ORACC editions against registered Girsu ATF.

These are editorial diagnostics. Neither a low nor a high match establishes
identity or a join. Only counts, hashes, source pointers and flags are kept.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter, defaultdict
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

from . import oracc
from .corpus import Snapshot
from .text_changes import compared
from ..common import ROOT, compact, encode, read, write


# Cases singled out by edition number, printed plate or displaced text.
# This small table controls diagnostics only, never documentary edges.
PARALLELS = {"P110019": "P110250", "P333949": "P102671"}


def key(word):
    """Compare graphic tokens, ignoring brackets and common ASCII/Unicode variants.

    Preserve sign order, numerals and word boundaries. Damage and editorial
    symbols are ignored for this diagnostic only. This is not a reading.
    """
    s = unicodedata.normalize("NFKC", word).casefold()
    s = s.replace("š", "sz").replace("ṣ", "s,").replace("ṭ", "t,")
    s = s.replace("ḫ", "h").replace("ĝ", "g").replace("ŋ", "g")
    return re.sub(r"[\[\]!?*#<>⸢⸣⌈⌉⸤⸥⸠⸡]", "", s)


def forms(words):
    return [k for word in words if (k := key(word)) and any(c.isalnum() for c in k)
            and k.strip("x.-")]


def registered(text):
    return [forms(line.split()[1:]) for _, kind, line in compared(text) if kind == "numbered"]


def edition_lines(document):
    lines = []
    stack = list(reversed(document["cdl"]))
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.get("cdl", [])))
        if node.get("type") == "line-start":
            lines.append([])
        elif node.get("node") == "l" and node.get("f", {}).get("form"):
            if not lines:
                lines.append([])
            lines[-1].append(node.get("frag") or node["f"]["form"])
    return [forms(line) for line in lines]


def compare(left, right):
    """Compare repeated tokens with multiplicity. Line counts are independent."""
    counts = [Counter(word for line in lines for word in line) for lines in (left or [], right)]
    lines = [Counter(tuple(line) for line in text if line) for text in (left or [], right)]
    l, r = (c.total() for c in counts)
    shared = (counts[0] & counts[1]).total()
    if left is None:
        group = "no_atf"
    elif not left:
        group = "no_numbered_lines"
    elif not r:
        group = "no_comparable_oracc_forms"
    elif not l:
        group = "no_comparable_girsu_forms"
    elif left == right:
        group = "same_normalized_sequence"
    elif min(l, r) >= 8 and 4 * shared < min(l, r):
        group = "low_overlap"
    elif min(l, r) >= 4 and not shared:
        group = "low_overlap"
    else:
        group = "variant"
    return compact(dict(comparison=group, registered_words=l if left is not None else None,
                        oracc_words=r, shared_words=shared if left is not None else None,
                        registered_lines=len(left) if left is not None else None, oracc_lines=len(right),
                        shared_nonempty_lines=(lines[0] & lines[1]).total() if left is not None else None))


def seal_formula(left, right):
    """Screen for distinct material on each side and at most shared formulae.

    The carrier and catalogue checks in reviewed.seal_comparisons decide
    whether this diagnostic warrants an edition warning.
    """
    a, b = ([word for line in text for word in line] for text in (left, right))
    shared = set(a).intersection(b)
    if (min(len(a), len(b)) >= 2 and shared <= {"dumu", "dub-sar", "arad2-zu"}
            and set(a) - shared and set(b) - shared):
        return sorted(shared)


def collect(args):
    with ExitStack() as stack:
        archives = {}
        wanted = {}
        seals = {}
        signatures = defaultdict(list)
        examples = {}
        for record in read(ROOT/"evidence/oracc.jsonl.gz"):
            project = record.get("details", {}).get("edition_project")
            if project:
                if project not in archives:
                    archives[project] = stack.enter_context(ZipFile(oracc.archive_path(project, args)))
                wanted[record["source_id"]] = (project, record["url"])
                details = record["details"]
                if project == "epsd2/admin/ur3" and details.get("object_type") == "seal (not impression)":
                    label = details.get("designation", "")
                    if match := re.match(r"CDLI Seals (\d{6}[a-z]?)(?=\s|$)", label):
                        seals[record["source_id"]] = "S" + match[1]

        def compare_one(pid, left, digest=None):
            project, url = wanted.pop(pid)
            member = f"{project}/corpusjson/{pid}.json"
            body = archives[project].read(member)
            doc = oracc.loads(body)
            stats = oracc.edition_stats(doc, pid, project)
            right = edition_lines(doc)
            data = compare(left, right)
            if data["oracc_words"]:
                fingerprint = sha256(encode(right)).hexdigest()
                signatures[fingerprint].append(pid)
                data["normalized_sha256"] = fingerprint
            if pid in PARALLELS or pid in PARALLELS.values():
                examples[pid] = right
            data.update(project=project, cdl_lines=stats["lines"], cdl_words=stats["words"],
                        member=member, member_sha256=sha256(body).hexdigest())
            alert = []
            if data["comparison"] == "low_overlap":
                alert.append(dict(kind="oracc_low_overlap", value=project,
                                  assessment="Check versions and object labels before using this edition"))
            elif data["comparison"] == "variant" and pid in seals:
                shared = seal_formula(left, right)
                if shared is not None:
                    data["seal_screen"] = dict(symbol=seals[pid], registered_sha256=digest,
                                               shared_forms=shared)
            return compact(dict(source="edition_audit", source_id=pid, url=url, status="asserted",
                            basis="Same P identifier on registered catalogue and ORACC CDL",
                            details=data, issues=alert))

        rows = []
        for record in Snapshot(args.repository).rows("originals"):
            pid = record["source_id"]
            if pid in wanted and record["kind"] == "registered":
                body = base64.b64decode(record["original_bytes_b64"], validate=True)
                if sha256(body).hexdigest() != record["sha256"]:
                    raise ValueError(f"Girsu original hash mismatch for {pid}")
                rows.append(compare_one(pid, registered(body.decode()), record["sha256"]))
        for pid in sorted(wanted):
            rows.append(compare_one(pid, None))
        for row in rows:
            data, pid = row["details"], row["source_id"]
            matching = signatures.get(data.get("normalized_sha256"), ())
            if len(matching) > 1:
                # Many short royal formulae and seal texts legitimately
                # recur. A shared hash is only a way to retrieve the group.
                data["normalized_group_size"] = len(matching)
            other = PARALLELS.get(pid)
            if other in examples:
                common = compare(examples[pid], examples[other])
                data["oracc_parallel"] = dict(other=other, other_lines=common["oracc_lines"],
                           other_words=common["oracc_words"], shared_words=common["shared_words"],
                           shared_nonempty_lines=common["shared_nonempty_lines"],
                           assessment="edition comparison only")
        print(Counter(r["details"]["comparison"] for r in rows))
        return sorted(rows, key=lambda row: row["source_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path("."))
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--ur3", type=Path)
    parser.set_defaults(download=False)
    args = parser.parse_args()
    print(write(ROOT/"evidence/edition_audit.jsonl.gz", collect(args)))
