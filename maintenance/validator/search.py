"""Conservative cleanup of previously selected V1 mention search keys."""

from . import _witness
from .common import conservative_search_form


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
