"""Check repeated assertions and share dates or purposes without coalescing postings."""

from collections import Counter, defaultdict

from .storage import decisions_for, encode, require
from .validator.common import local_index


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from _strings(child)


def _contents(obj, *omit):
    return {k: v for k, v in obj.items() if k != "id" and k not in omit}


def _copies(objects):
    by_content = defaultdict(list)
    for obj in objects:
        # Exact evidence IDs are part of the key, even for equal native wording.
        signature = encode(_contents(obj))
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


def redundant_mentions(record):
    """One written occurrence can have many links, including across postings."""
    anchors = {ev["id"]: ev["spans"] for ev in record["document"]["evidence"]}
    seen = {}
    for mention in record["mentions"]:
        spans = [span for key in mention["evidence"] for span in anchors[key]]
        signature = encode([_contents(mention, "evidence"), spans])
        first = seen.setdefault(signature, mention["id"])
        if first != mention["id"]:
            yield f"duplicate mention occurrence {first} and {mention['id']}"


def redundant_items(record):
    """Flag a bare copy of the same word and class with no independent use."""
    uses = None
    for entry in record["entries"]:
        items = entry.get("items") or []
        if len(items) < 2:
            continue
        by_word = defaultdict(list)
        for item in items:
            if item.get("designation") and item.get("type_id"):
                key = item["type_id"], item["native_term_id"], tuple(item["designation"])
                by_word[key].append(item)
        for group in by_word.values():
            if len(group) < 2:
                continue
            if uses is None:
                uses = Counter(_strings(record))
            for item in group:
                if uses[item["id"]] == 1 and not item.get("attributes"):
                    yield f"unattached duplicate item {item['id']} on {entry['id']}"
                    break


def redundant_relations(record):
    """Match only identical native assertions with no independent use of the copy."""
    captions = [r for r in record["relations"] if r["type"] == "unclassified"]
    if len(captions) < 2 or not (groups := _copies(captions)):
        return
    uses = Counter(_strings(record))
    for keys in groups:
        # Distinct qualifications can express different readings of one phrase.
        # Preserve every used ID, including references in inactive branches.
        keep = next((k for k in keys if uses[k] > 1), keys[0])
        for key in keys:
            if key != keep and uses[key] == 1:
                yield [key, keep]


def remove_redundant_relations(record, plan, original):
    require(plan and plan == list(redundant_relations(record)), "changed or independently used relation")
    retired = {k for k, _ in plan}
    record["relations"] = [r for r in record["relations"] if r["id"] not in retired]
    return [dict(id=k, retained=keep) for k, keep in plan]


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


def decisions():
    return decisions_for("attachments")


def _qualified(record, field, keys):
    """Match the field, support, restrictions and complete grounds on each copy."""
    index = local_index(record)
    uses = Counter(_strings(record))
    important = set(record["document"].get("important_uncertainty", ()))
    links = defaultdict(list)
    for entry in record["entries"]:
        for link in entry.get(field) or ():
            if link["ref"] in keys:
                links[link["ref"]].append((entry["id"], link))
    pairs = [p for k in keys for p in links[k]]
    roles = {link["role"] for _, link in pairs}
    if (not all(links.values()) or len(roles) != 1 or None in roles
            or len({entry for entry, _ in pairs}) != len(pairs)):
        return None
    labels = {link["id"] for _, link in pairs}
    readings = defaultdict(list)
    for q in record["qualifications"]:
        for target in q["targets"]:
            ref = target["record_id"]
            if ref in labels:
                return None
            if ref not in keys:
                continue
            reason = index[q["reasoning_ref"]]
            if ("alternatives" in q or uses[reason["id"]] != 2 or
                    uses[q["id"]] != 1 + (q["id"] in important)):
                return None
            readings[ref].append(encode([target["field"], _contents(q, "reasoning_ref", "targets"),
                                         _contents(reason)]))
    if (any(uses[k] != 1 + len(links[k]) + len(readings[k]) for k in keys)
            or len({tuple(sorted(readings[k])) for k in keys}) != 1):
        return None
    return links


def repair(record, plan, original=None):
    """Share qualified assertions, preserving separate postings and distinct joint claims."""
    changes = []
    for field, keys in plan:
        objects = record["document"][field]
        require(field in {"dates", "purposes"} and keys in _copies(objects),
                f"{field}: different evidence or content")
        links = _qualified(record, field, keys)
        require(links, f"{field}: changed usage or non-equivalent assessments")
        keep, *others = keys
        for key in others:
            for _, link in links[key]:
                link["ref"] = keep
        record["document"][field] = [o for o in objects if o["id"] not in others]
        index = local_index(record)
        seen, removed = set(), set()
        for q in record["qualifications"]:
            if not any(t["record_id"] in keys for t in q["targets"]):
                continue
            for t in q["targets"]:
                if t["record_id"] in others:
                    t["record_id"] = keep
            q["targets"] = list({encode(t): t for t in q["targets"]}.values())
            reason = index[q["reasoning_ref"]]
            content = encode([_contents(q, "reasoning_ref"), _contents(reason)])
            if content in seen:
                removed.update((q["id"], reason["id"]))
            seen.add(content)
        for group in ("qualifications", "reasoning"):
            record[group] = [o for o in record[group] if o["id"] not in removed]
        changes.append(dict(collection=field, retained=keep, former=others, redundant=sorted(removed)))
    return changes
