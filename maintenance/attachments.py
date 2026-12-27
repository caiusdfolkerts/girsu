"""Share a single date or purpose assertion without coalescing any posting."""

from collections import Counter, defaultdict

from .storage import encode


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from _strings(child)


def _copies(objects):
    by_content = defaultdict(list)
    for obj in objects:
        # Exact evidence IDs are part of the key, even for equal native wording.
        signature = encode({k: v for k, v in obj.items() if k != "id"})
        by_content[signature].append(obj["id"])
    return [keys for keys in by_content.values() if len(keys) > 1]


def share(record):
    """Reuse exact copies whose only references are separate, like-role entry links."""
    document = record["document"]
    changes = []
    for field in ("dates", "purposes"):
        objects = document.get(field, [])
        if len(objects) < 2 or not (groups := _copies(objects)):
            continue
        uses = Counter(_strings(record))
        links = defaultdict(list)
        for entry in record["entries"]:
            for link in entry.get(field, []):
                links[link["ref"]].append((entry["id"], link))
        remove = set()
        for keys in groups:
            # One definition plus the links. A qualification, branch, interval,
            # premise or other reference needs an individual scope assessment.
            if any(not links[k] or uses[k] != 1 + len(links[k]) for k in keys):
                continue
            refs = [ref for key in keys for ref in links[key]]
            if len({eid for eid, _ in refs}) != len(refs):
                continue
            roles = {link["role"] for _, link in refs}
            if len(roles) != 1 or None in roles:
                continue
            keep, *others = keys
            for key in others:
                remove.add(key)
                changes.append(dict(collection=field, former=key, retained=keep,
                                    links=[link["id"] for _, link in links[key]]))
                for _, link in links[key]:
                    link["ref"] = keep
        if remove:
            document[field] = [obj for obj in objects if obj["id"] not in remove]
    return changes
