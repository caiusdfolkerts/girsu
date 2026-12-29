"""Locate whole calendar expressions in registered ATF without dating an account.

The same words can occur in two provincial calendars, in the body of an
account, or on both tablet and envelope. Retain the component, section,
column, original label and physical line offset of each whole numbered line.
"""
from __future__ import annotations

import argparse
import base64
from hashlib import sha256
from pathlib import Path
import re

from .corpus import Snapshot
from .paris_years import URL as MOLINA
from ..common import ROOT, compact, read, write


SALLABERGER = "https://epub.ub.uni-muenchen.de/6382/1/6382.pdf#page=26"
VENTURA = "https://fileserver-az.core.ac.uk/download/pdf/19932921.pdf#page=157"
SIMURRUM = "mu si-mu-ru-um{ki} ba-hul"
# A closed concordance of spellings, not a calendar conversion. Sallaberger
# 1993 I, pp. 9–10 and nn. 24–25. For the readings of IZI see García Ventura
# 2012, p. 131. Umma entries mark possible parallels of the same month name.
GIRSU = {
    "GAN2-masz": 1, "gu4-ra2-bi2-mu2": 2, "gu4-ra2-bi2-mu2-mu2": 2,
    "gu4-ra2-izi-mu2": 2, "gu4-ra2-izi-mu2-mu2": 2, "ezem-{d}li9-si4": 3,
    "szu-numun": 4, "munu4-gu7": 5, "ezem-{d}dumu-zi": 6, "ezem-{d}szul-gi": 7,
    "ezem-{d}ba-ba6": 8, "mu-szu-du7": 9, "mu-szu-du8": 9, "amar-a-a-si": 10,
    "sze-sag11-ku5": 11, "sze-KIN-ku5": 11, "sze-kin-ku5": 11, "sze-il2-la": 12,
}
UMMA = {3: 9, 4: 6, 6: 12, 7: 10, 11: 1}
SECTIONS = {"obverse": "obv.", "reverse": "rev.", "left": "left edge", "right": "right edge",
            "top": "top edge", "bottom": "bottom edge"}


def formula(text):
    if text == SIMURRUM:
        return dict(kind="year_formula", reference="Molina 2023, pp. 285–286, AMB-02a", url=MOLINA,
                    alternatives=["SH25", "SH32", "SH44", "IS03"])
    if text == "iti UR":
        return dict(kind="month_formula")
    marker, _, name = text.partition(" ")
    if marker not in ("iti", "[iti]", "iti#"):
        return
    intercalary = name == "diri sze-sag11-ku5"
    n = 11 if intercalary else GIRSU.get(name)
    if n:
        return compact(dict(kind="month_formula", girsu_month=n,
                            umma_parallel=None if intercalary else UMMA.get(n),
                            intercalary=intercalary or None, restored=marker == "[iti]" or None,
                            damaged_marker=marker == "iti#" or None,
                            reference="Sallaberger 1993 I, pp. 9–10", url=SALLABERGER,
                            spelling_url=VENTURA if n == 2 and "bi2" in name else None))


def marked_formula(text):
    """Recognize a qualified reading while keeping the editor's complete line.

    Only the fixed spellings above qualify. Reject erasures, glosses, gaps,
    doubled or unbalanced marks and changes within the letters of a sign.
    Never supply a sign, month or year missing from the transcription.
    """
    if not text.startswith(("iti", "[iti", "<iti", "mu", "[mu", "<mu")):
        return
    if not any(mark in text for mark in "[<#?!*"):
        return
    if re.search(r"\w[\[\]<>#?!*]+\w|(?:^|[- {])[#?!*]", text):
        return
    # Double angles denote superfluous signs. A supplied sign can fall
    # inside a restoration. Braces still delimit determinatives.
    if not re.fullmatch(r"(?:[^<>]|<[^<>\[\]]+>)+", text):
        return
    if not re.fullmatch(r"(?:[^\[\]]|\[[^\[\]]+\])+", text):
        return
    bare = re.sub(r"[\[\]<>#?!*]", "", text)
    if not (item := formula(bare)) or bare == "iti UR":
        return
    labels = [word for mark, word in (("[", "restored"), ("<", "supplied"), ("#", "damaged"),
                                      ("?", "uncertain"), ("!", "corrected"), ("*", "collated"))
              if mark in text]
    return dict(item, sign_qualifications=labels)


def locate(text):
    part = face = column = None
    for offset, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("@"):
            tag = line[1:]
            if tag.startswith("column "):
                column = tag[7:]
            elif tag.rstrip("?") in ("tablet", "envelope", "bulla") or tag.startswith("object "):
                part, face, column = tag, None, None
            else:
                face, column = tag, None
            continue
        if not (m := re.fullmatch(r"(\d+'?)\.\s+(.+)", line)):
            continue
        item = formula(m[2]) or marked_formula(m[2])
        if not item:
            continue
        if face and face.startswith("seal"):
            continue
        label = " ".join(x for x in (part, SECTIONS.get(face, face), column and "col. " + column, m[1]) if x)
        yield compact(dict(**item, value=m[2], part=part, face=face, column=column,
                           line=m[1], location=label, atf_line=offset))


def collect(folder, repo):
    expected = {r["source_id"]:r["details"]["registered_sha256"]
                for r in read(folder/"girsu.jsonl.gz") if r["details"].get("registered_sha256")}
    rows = []
    for r in Snapshot(repo).rows("originals"):
        if r["kind"] != "registered":
            continue
        pid = r["source_id"]
        raw = base64.b64decode(r["original_bytes_b64"], validate=True)
        if sha256(raw).hexdigest() != r["sha256"] or expected.pop(pid, None) != r["sha256"]:
            raise ValueError(f"Different registered originals for {pid}")
        text = raw.decode()
        if items := list(locate(text)):
            # Multiple expressions, ranges and other year formulae are not
            # comparable as one date. Count even incomplete month markers.
            body = "\n".join(s for s in text.splitlines() if not s.startswith(("#", "&")))
            details = dict(registered_sha256=r["sha256"], expressions=items,
                           month_markers=len(re.findall(r"\biti\b", body)),
                           year_markers=len(re.findall(r"^\d+'?\.\s+\[?mu(?=[\s\]#])", body, re.M)))
            rows.append(dict(source="date_lines", source_id=pid, status="asserted",
                             scope="registered ATF", details=details,
                             basis="Whole numbered lines. Calendar tables are comparative references."))
    if expected:
        raise ValueError(f"Missing registered original for {min(expected)}")
    yield from sorted(rows, key=lambda x:x["source_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=ROOT/"evidence/date_lines.jsonl.gz")
    args = parser.parse_args()
    print(write(args.output, collect(ROOT/"evidence", args.repository)), "records with date formulae")
