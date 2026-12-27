"""V1 identity domains in a selected record and its alternative readings."""

from ..alternatives import _project


_PERSON = {"person", "unnamed_role_holder"}
_ACTOR = _PERSON | {"collective", "group"}
_LOCATION = {"institution", "place"}

# A group entry can represent a collective. Titles and actual genealogies
# also occur in divine dedications, independently of personal affiliations.
_TITLED = _ACTOR | {"deity"}
_DOMAINS = {
    "affiliation": (_ACTOR, _ACTOR | _LOCATION),
    "nominal_association": (_ACTOR, _LOCATION | {"item"}),
    "title": (_TITLED, set()),
    "person_status": (_ACTOR, set()),
    "child_of": (_TITLED, _TITLED),
    "spouse_of": (_PERSON, _PERSON),
    "sibling_of": (_ACTOR, _ACTOR),
    "on_behalf_of": (_ACTOR, _ACTOR),
}


def kinds(record):
    result = {m["id"]: m["kind"] for m in record["mentions"]}
    for entry in record["entries"]:
        result[entry["id"]] = entry["kind"]
        for item in entry.get("items") or []:
            result[item["id"]] = "item"
    return result


def conflicts(record):
    """Reference existence is checked separately. Do not infer withheld kinds."""
    domains = kinds(record)
    for relation in record["relations"]:
        expected = _DOMAINS.get(relation["type"])
        if expected is None:
            continue
        left = domains.get(relation["subject_id"])
        right = domains.get(relation.get("object_id"))
        if (left and left not in expected[0]) or (right and right not in expected[1]):
            yield relation, left, right


def errors(record):
    def details(view, branch):
        for r, left, right in conflicts(view):
            yield (f"{r['id']}{branch}: incompatible {r['type']} endpoints "
                   f"{left or '?'} -> {right or '?'}")

    yield from details(record, "")
    for q in record["qualifications"]:
        for opt in q.get("alternatives", {}).get("options", []):
            fields = {a["target"]["field"] for a in opt["assignments"]}
            if fields.intersection({"/kind", "/type", "/subject_id", "/object_id"}):
                view, _ = _project(record, q, opt)
                yield from details(view, f" in {q['id']}/{opt['id']}")
