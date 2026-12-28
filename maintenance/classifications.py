"""Reproduce assessed classifications of participants, actions and objects.

Each row binds an exact version to a list of (kind, ID, prior, result,
construction, grounds). These are decisions about specified occurrences.
A recurring word or the most frequent label is insufficient to make one.
"""

import re
from urllib.parse import unquote

from .author import RecordBuilder
from .storage import decisions_for, require
from .validator import _witness, line_tokens, local_index, native_term_id
from .validator.titles import TITLE_CODES


def decisions():
    return decisions_for("classifications", key=1)


def _extend_role(index, link, claim):
    """The same inferred office applies to the specified posting and its title."""
    q = index[claim]
    require(q["support"] == "well_supported" and "alternatives" not in q
            and len(q["targets"]) == 1, f"{claim}: competing interpretation")
    target = q["targets"][0]
    title = index[target["record_id"]]
    require(target["field"] == "/value" and title["type"] == "title"
            and title["subject_id"] == link["ref"]
            and title["value"] == {"native_term": "ugula", "code": "overseer"},
            f"{claim}: changed office or bearer")
    q["targets"].append(dict(record_id=link["id"], field="/role"))


def _office(index, relation, evidence, term, code):
    """Keep the original bearer and full written form, including case or plural."""
    bearer = index[relation["subject_id"]]
    words = " ".join(evidence[a] for a in relation["evidence"])
    return (relation["type"] == "title" and relation["value"]["native_term"] == term
            and bearer["kind"] in {"person", "unnamed_role_holder", "collective"}
            and TITLE_CODES.get(term) == code
            and re.search(rf"(?:^|\s){re.escape(term)}(?:-me|-sze3)?(?:$|\s)", words))


def _supported(q):
    return q["support"] == "well_supported" and "alternatives" not in q


def _role_note(q, index, roles, changes):
    """A name or commodity may be unresolved while its roster context is clear."""
    if q["support"] != "unresolved" or "alternatives" in q or not q["targets"]:
        return False
    related = set()
    for kind, key, *_ in changes:
        if kind == "role":
            related.update((index[key]["ref"], field) for field in ("/kind", "/search_form"))
            related.update((i["id"], "/type_id") for i in roles[key].get("items") or [])
    return all((t["record_id"], t["field"]) in related for t in q["targets"])


def _balance(entry, context, lines, index):
    """Check the amount and its local marker, including a shared panel caption."""
    match = re.fullmatch(r"L([1-9][0-9]*) (la2-ia3(?:-am3)?|la2-i3|diri)(?:@([1-9][0-9]*))?", context)
    if not match:
        return False
    line = int(match[1])
    marker = int(match[3] or line)
    words = line_tokens(lines[marker - 1]) if marker <= len(lines) else []
    if not words or words[0].replace("<la2>-", "la2-").strip("<>[]!?#") != match[2]:
        return False
    if marker > line:
        refs = set(entry["evidence"])
        for item in entry.get("items") or ():
            status = (item.get("attributes") or {}).get("status") or {}
            if status.get("value") == "atf:" + match[2]:
                refs.update(status["evidence"])
        if not any(s["line"] == marker for k in refs for s in index[k]["spans"]):
            return False
    if any(not line_tokens(row) for row in lines[min(marker, line) - 1:max(marker, line)]):
        return False
    return _written_amount(entry, index, line)


def _written_amount(entry, index, line):
    return any(span["line"] == line
               for m in entry.get("measurements") or () if m["function"] == "amount"
               for t in (m.get("expression") or {}).get("terms", ()) if not t.get("deleted")
               for ref in t["evidence"] for span in index[ref]["spans"])


def _linked_balance(entry, context, lines, index, evidence, protected):
    """The native deficit or surplus marker can close several different postings."""
    line, marker, word = context["posting"], context["line"], context["word"]
    key, refs = context["relation"], context["refs"]
    rel = index[key]
    if not (1 <= marker <= len(lines) and 1 <= line <= len(lines)):
        return False
    tokens = line_tokens(lines[marker - 1])
    return (word in {"diri", "la2-ia3", "la2-ia3-am3"} and tokens
            and tokens[-1 if marker == line else 0] == word
            and rel["type"] == "unclassified" and word in rel["native_label"].split()
            and (entry["id"] == rel.get("subject_id") or entry["id"] in (rel.get("scope_refs") or []))
            and not any(k == key for k, field in protected)
            and refs == [k for k in rel["evidence"] if any(s["line"] == marker for s in index[k]["spans"])]
            and any(word in evidence[k].split() for k in refs)
            and _written_amount(entry, index, line))


def repair(record, changes, original):
    index = local_index(record)
    evidence, lines = _witness(record["document"], original)
    entries = record["entries"]
    roles = {p["id"]: e for e in entries for p in e.get("participants") or []}
    actions = {e["action"]["id"]: e for e in entries if e.get("action")}
    purposes = {link["ref"] for e in entries for link in e.get("purposes") or []}
    items = {i["id"] for e in entries for i in e.get("items") or []}
    protected = {(t["record_id"], t["field"].split("/")[1])
                 for q in record["qualifications"]
                 if not _supported(q)
                 for t in q["targets"]}
    revises_class = any(kind in {"item", "inferred", "role"} for kind, *_ in changes)
    edits = []
    for kind, key, old, new, context, reason in changes:
        obj = index[key]
        field = {"purpose": "category", "state": "state", "role": "role",
                 "title": "value/code", "item": "type_id", "inferred": "type_id",
                 "balance": "kind", "wording": "text"}[kind]
        parent, name = (obj["value"], "code") if kind == "title" else (obj, field)
        require(reason.strip() and parent and parent[name] == old and new and old and old != new
                and (key, field.split("/")[0]) not in protected,
                f"{key}: changed or disputed {field}")
        if kind == "role":
            host = roles[key]
            require((old in {"document_party", "associated_person"} or
                     (old == "referenced_document_party" and new == "associated_person"))
                    and new in {"associated_person", "beneficiary", "intermediary", "supervisor", "source"}
                    and obj["ref"] and (key, "ref") not in protected
                    and (host["id"], "participants") not in protected
                    and sum(p["ref"] == obj["ref"] for p in host["participants"]) == 1,
                    f"{key}: changed or competing participant")
            if context.startswith("implicit_"):
                require(new == "supervisor", f"{key}: unexpected inferred role")
                _extend_role(index, obj, context.removeprefix("implicit_"))
        elif kind == "balance":
            require(old == "detail" and new == "balance" and obj in entries
                    and (_linked_balance(obj, context, lines, index, evidence, protected)
                         if isinstance(context, dict) else _balance(obj, context, lines, index)),
                    f"{key}: expected a marked account balance")
        elif kind == "state":
            words = " ".join(evidence[a] for a in obj["evidence"])
            require(obj["type"] == "issue" and old == "source_asserts_completed" and new == "stated"
                    and (key, "type") not in protected
                    and (actions[key]["id"], "action") not in protected
                    and "zi-ga" in re.sub(r"[\[\]<>#!?]", "", words),
                    f"{key}: expected an attested expenditure caption")
        elif kind == "title":
            require(old == "unclassified" and (key, "subject_id") not in protected
                    and _office(index, obj, evidence, context, new),
                    f"{key}: expected a supported native office")
        elif kind == "item":
            require(key in items and obj["designation"]
                    and obj["native_term_id"] == native_term_id(obj["designation"], evidence)
                    and unquote(obj["native_term_id"][4:]) == context,
                    f"{key}: changed item designation")
        elif kind == "inferred":
            q = index[context]
            require(key in items and obj["designation"] is None and obj["native_term_id"] is None
                    and _supported(q) and dict(record_id=key, field="/type_id") in q["targets"],
                    f"{key}: missing positive assessment of the inferred class")
        elif kind == "wording":
            q = index[context]
            require(revises_class and q["reasoning_ref"] == key
                    and (_supported(q) or _role_note(q, index, roles, changes))
                    and sum(c["reasoning_ref"] == key for c in record["qualifications"]) == 1,
                    f"{key}: expected a single accompanying assessment")
        else:
            require(key in purposes and old == "other" and new == "travel_provision"
                    and obj["native_term"] in {"kaskal", "kaskal-sze3", "kaskal-sze3#"}
                    and any(obj["native_term"] in evidence[a] for a in obj["evidence"]),
                    f"{key}: expected a linked road provision")
        parent[name] = new
        edits.append(dict(id=key, field=field, prior=old, result=new, context=context, reason=reason))
    return edits


def personal_provisions(record, changes, original):
    return provisions(record, changes, original, namespace="provision")


def provisions(record, changes, original, *, namespace=None):
    """Keep the basis of an inferred provision role on its own endpoint."""
    editor = RecordBuilder._for_edit(record, original, namespace=namespace)
    hosts = {p["id"]: (e, p) for e in record["entries"] for p in e.get("participants") or []}
    groups = {}
    edits = repair(record, changes, original)
    for edit in edits:
        if edit["field"] == "text":
            continue
        key = edit["id"]
        require(edit["field"] == "role" and edit["result"] == "beneficiary" and hosts[key][0].get("measurements"),
                f"{key}: expected a quantified provision")
        groups.setdefault(edit["reason"], []).append(edit)
    for text, group in groups.items():
        targets, refs = [], []
        for edit in group:
            key = edit["id"]
            host, link = hosts[key]
            targets.append(dict(record_id=key, field="/role"))
            refs.extend(link["evidence"])
            refs.extend(host["evidence"])
            for m in host["measurements"]:
                refs.extend(m["evidence"])
        claim = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence"],
                               text, list(dict.fromkeys(refs)))
        for edit in group:
            edit["assessment"] = claim
    return edits


def stock(record, plan, original):
    """Preserve native intake and issue predicates, narrowing only their stage."""
    editor = RecordBuilder._for_edit(record, original)
    evidence, _ = _witness(record["document"], original)
    hosts = {e["action"]["id"]: e for e in record["entries"] if e.get("action")}
    assessed = {(t["record_id"], t["field"].split("/")[1])
                for q in record["qualifications"] for t in q["targets"]}
    groups = {}
    for kind, key, prior, result, context, reason in plan:
        host = hosts[key]
        action = host["action"]
        label = "mu-kux(DU)" if context in {"incoming_stock", "incoming_context"} else "zi-ga"
        require(kind == "state" and prior == action["state"] == "source_asserts_completed"
                and result == "stated" and reason.strip()
                and action["type"] == ("receipt" if label == "mu-kux(DU)" else "issue")
                and context in {"incoming_stock", "incoming_context", "shared_stock", "stock_classes"}
                and not any(i == key or (i, attr) == (host["id"], "action") for i, attr in assessed)
                and all(p["role"] in {"associated_person", "document_party", "supervisor"}
                        for p in host.get("participants") or ()), f"{key}: changed or qualified stock stage")
        phrases = [evidence[ref] for ref in action["evidence"]]
        require(not {"i3-dab5", "szu ba-ti", "kiszib3"}.intersection(phrases),
                f"{key}: independent act in stock classification")
        if context == "stock_classes":
            require(host["kind"] in {"subtotal", "total"} and len(phrases) == 1
                    and phrases[0].startswith("szunigin ") and phrases[0].endswith(" zi-ga"),
                    f"{key}: expected a stock recap")
        else:
            require(phrases.count(label) == 1 and (context != "incoming_stock" or phrases == [label])
                    and host["kind"] in {"group", "detail"}, f"{key}: missing stock caption")
        groups.setdefault(reason, []).append((key, action, host, context))
    changes = []
    for text, rows in groups.items():
        targets = [dict(record_id=k, field="/state") for k, *_ in rows]
        refs = [ref for _, a, e, _ in rows for ref in a["evidence"] + e["evidence"]]
        claim = editor.qualify(targets, "well_supported", ["meaning", "permitted_use"],
                               text, list(dict.fromkeys(refs)))
        for key, action, host, context in rows:
            action["state"] = "stated"
            changes.append(dict(id=key, field="state", prior="source_asserts_completed",
                                result="stated", assessment=claim, context=context))
    return changes


def status(record, plan, original):
    """Classify a roster status independently of its subject and any dated event."""
    items, text = plan
    editor = RecordBuilder._for_edit(record, original, namespace="roster")
    evidence, _ = _witness(record["document"], original)
    index = local_index(record)
    targets, refs = [], []
    expected = {"usz2": "deceased", "ba-usz2": "deceased", "ba-usz2-sze3": "deceased", "zah3": "absent"}
    for key, subject, term, old, new, anchors, line, prior in items:
        rel = index[key]
        claims = [q for q in record["qualifications"] if any(t["record_id"] == key for t in q["targets"])]
        require([q["id"] for q in claims] == prior
                and all("alternatives" not in q and (q["support"] == "well_supported" or
                        all(t["field"] == "/subject_id" for t in q["targets"])) for q in claims),
                f"{key}: changed or disputed status")
        require(rel["type"] == "person_status" and subject and rel["subject_id"] == subject
                and rel["value"] == dict(native_term=term, code=old)
                and old == "unclassified" and expected.get(term) == new and text.strip()
                and set(rel["evidence"]) <= set(anchors) <= evidence.keys()
                and any(term in evidence[k] and any(s["line"] == line for s in index[k]["spans"])
                        for k in rel["evidence"]), f"{key}: changed status or source wording")
        refs.extend(anchors)
        targets.append(dict(record_id=key, field="/value/code"))
        rel["value"]["code"] = new
    qid = editor.qualify(targets, "well_supported", ["meaning", "evidence_dependence", "permitted_use"],
                         text, list(dict.fromkeys(refs)))
    return [dict(id=k, prior=old, result=new, assessment=qid) for k, _, _, old, new, *_ in items]


def counted_stock(record, plan, original):
    """Preserve the following comparison, age or status wording in a head count."""
    amounts = {m["subject_ref"] for e in record["entries"] for m in e.get("measurements") or ()
               if m["function"] == "amount" and (m.get("adopted") or {}).get("dimension") == "count"
               and not m.get("derivation")}
    classes = {"gu4-gesz": "ox", "ansze": "donkey", "kir11": "lamb"}
    for kind, key, old, new, label, _ in plan:
        if kind != "wording":
            require(kind == "item" and key in amounts and old == "unclassified"
                    and new == classes.get(label.split()[0]) and "hi-a" not in label.split(),
                    f"{key}: changed counted class")
    return repair(record, plan, original)
