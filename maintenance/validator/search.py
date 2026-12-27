"""Conservative cleanup of previously selected V1 mention search keys."""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import re

from ..storage import digest, encode
from . import _witness
from .common import conservative_search_form, local_index


def loss_only(key):
    """Loss marks, even with the surviving source ending -ta, give no name."""
    return bool(key and re.fullmatch(r"(?:x|\.{3}|…)(?:[- ](?:x|\.{3}|…))*(?:-ta)?", key))


def errors(record):
    for mention in record["mentions"]:
        if loss_only(mention["search_form"]):
            yield f"{mention['id']}/search_form: no readable lexical component"


def _marked(record):
    for i, mention in enumerate(record["mentions"]):
        old = mention["search_form"]
        if old is None:
            continue
        try:
            new = conservative_search_form(old)
        except ValueError:
            new = None
        if new != old:
            yield f"/mentions/{i}/search_form", mention, new


def search_warnings(record) -> list[str]:
    """List noncanonical or unsupported keys for inspection, including held readings."""
    return [path for path, _, _ in _marked(record)]


def repair_search(record, original: bytes) -> list[tuple[str, str, str, str]]:
    """Clean an assessed search spelling in place, retaining literal and qualification.

    The caller records each returned change and validates the successor. This
    cannot establish a reading, choose an omitted suffix or decide an option.
    """
    marked = list(_marked(record))
    if not marked:
        return []
    evidence, _ = _witness(record["document"], original)
    eligible = set()
    excluded = set()
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["field"] == "/search_form":
                ids = eligible if q["support"] == "well_supported" else excluded
                ids.add(target["record_id"])
        for option in q.get("alternatives", {}).get("options", []):
            for assignment in option["assignments"]:
                target = assignment["target"]
                if target["field"] == "/search_form":
                    excluded.add(target["record_id"])
    changes = []
    for path, mention, new in marked:
        if not new or mention["id"] not in eligible or mention["id"] in excluded:
            continue
        literal = "\n".join(evidence[key] for key in mention["evidence"])
        if mention["literal"] != literal:
            raise ValueError(f"{path}: literal disagrees with evidence")
        try:
            full = conservative_search_form(literal)
        except ValueError:
            continue
        # The suffix must already have been separated by the author. Do
        # not infer a boundary from matching the end of the literal alone.
        if full not in {new, new + "-ta", new + "-sze3", new + "-me"}:
            continue
        why = ("Normalize supported transcription marks and spacing in the assessed "
               "search key. Preserve the literal, lexical selection and its qualification.")
        changes.append((path, mention["search_form"], new, why))
        mention["search_form"] = new
    return changes


@lru_cache(maxsize=1)
def _screened():
    """Load the bounded set of previously inspected reading proposals."""
    screened = defaultdict(dict)
    path = Path(__file__).parents[1] / "evidence" / "search.tsv"
    with path.open(encoding="utf-8") as rows:
        for line in rows:
            source, mention, qualification, spelling, fingerprint = line.rstrip("\n").split("\t")
            if mention in screened[source]:
                raise ValueError(f"{source}/{mention}: duplicate search disposition")
            screened[source][mention] = qualification, spelling, fingerprint
    return dict(screened)


def _reading_binding(document, index, mention, q):
    reason = index[q["reasoning_ref"]]
    anchors = sorted(set(mention["evidence"] + reason["evidence_refs"]))
    return digest(encode([document["source_version"], mention, q, reason,
                          [index[key] for key in anchors]]))


def repair_ambiguous_search(record, original: bytes) -> list[tuple[str, str, None, str]]:
    """Withhold individually screened spelling proposals in a new revision.

    Restrict edits to unchanged source readings and single-target ambiguous
    assessments without existing alternatives. Never decide from prose.
    """
    document = record["document"]
    screened = _screened().get(document["source_id"])
    if not screened:
        return []
    evidence, _ = _witness(document, original)
    index = local_index(record)
    assessments = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            if target["field"] == "/search_form":
                assessments[target["record_id"]].append(q)

    changes = []
    for i, mention in enumerate(record["mentions"]):
        key = mention["id"]
        old = mention["search_form"]
        if not old or key not in screened or len(assessments[key]) != 1:
            continue
        q = assessments[key][0]
        if (len(q["targets"]) != 1 or q["support"] != "ambiguous" or "alternatives" in q
                or q.get("null_reason", "unresolved") != "unresolved"):
            continue
        if screened[key] != (q["id"], old, _reading_binding(document, index, mention, q)):
            continue
        literal = "\n".join(evidence[ref] for ref in mention["evidence"])
        full = conservative_search_form(literal)
        if (literal != mention["literal"] or literal == full or conservative_search_form(old) != old
                or full not in {old, old + "-ta", old + "-sze3", old + "-me"}):
            raise ValueError(f"{key}: screened spelling disagrees with original")
        option = "spelling_" + key
        if option in index:
            raise ValueError(f"{option}: existing local ID")
        assignment = dict(target=q["targets"][0].copy(), value=old)
        q["alternatives"] = dict(exhaustive=False, options=[dict(id=option, assignments=[assignment])])
        q["null_reason"] = "unresolved"
        mention["search_form"] = None
        why = (f"Keep the marked reading from {q['id']} as a candidate. The existing "
               "assessment leaves the search spelling ambiguous.")
        changes.append((f"/mentions/{i}/search_form", old, None, why))
    return changes
