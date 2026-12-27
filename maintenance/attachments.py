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


def _bindings(record, field):
    """Match exact copies without independent qualifications, branches or interval uses."""
    objects = record["document"].get(field, [])
    if len(objects) < 2 or not (groups := _copies(objects)):
        return
    uses = Counter(_strings(record))
    links = defaultdict(list)
    for entry in record["entries"]:
        for link in entry.get(field) or []:
            links[link["ref"]].append((entry["id"], link))
    for keys in groups:
        if all(uses[k] == 1 + len(links[k]) for k in keys):
            yield {k: links[k] for k in keys}


def redundant_purposes(record):
    """Report only identical assertions with demonstrably redundant applicability."""
    for group in _bindings(record, "purposes"):
        if not any(group.values()):
            continue
        seen = {}
        for key, links in group.items():
            if not links:
                yield f"unattached duplicate purpose {key}"
            for entry, link in links:
                scope = (entry, link["role"], tuple(link["evidence"]))
                if scope in seen:
                    yield f"duplicate purpose links {seen[scope]} and {link['id']} on {entry}"
                else:
                    seen[scope] = link["id"]


def share(record):
    """Reuse exact copies whose only references are separate, like-role entry links."""
    document = record["document"]
    changes = []
    for field in ("dates", "purposes"):
        remove = set()
        for links in _bindings(record, field):
            if not all(links.values()):
                continue
            refs = [ref for group in links.values() for ref in group]
            if len({eid for eid, _ in refs}) != len(refs):
                continue
            roles = {link["role"] for _, link in refs}
            if len(roles) != 1 or None in roles:
                continue
            keep, *others = links
            for key in others:
                remove.add(key)
                changes.append(dict(collection=field, former=key, retained=keep,
                                    links=[link["id"] for _, link in links[key]]))
                for _, link in links[key]:
                    link["ref"] = keep
        if remove:
            document[field] = [obj for obj in document[field] if obj["id"] not in remove]
    return changes
