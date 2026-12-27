"""Measure how equivalent transcription cues are exposed in successive default views.

The unit of observation is a physical occurrence, never an inferred historical
event. A different or absent match is a lead for inspection, not an error.
"""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from itertools import combinations
import json
from math import fsum
from pathlib import Path
import re

from . import consistency, defaults, provenance, registry, review
from .storage import require, rows


def cues(original):
    """Select the comparison population from the witness, without reading its record."""
    previous = ()
    counterpart = False
    for n, words in consistency.numbered_lines(original):
        if not words:
            continue
        # A payroll can cover many grain panels. Count each source once at
        # its first counterpart, including a marked or supplied occurrence.
        if not counterpart:
            for j, word in enumerate(words):
                if re.sub(r"[\[\]#!?<>]", "", word) == "sze-bi":
                    counterpart = True
                    yield n, j, "grain_receipt_with_rate"
                    yield n, j, "receipt_on_rate"
                    break
        if not consistency.MARKED.search(" ".join(words)):
            # A count and a single hyphenated word, optionally followed by
            # filiation. Count the shape even when the word is not a name.
            if (words[0] == "1(disz)" and (len(words) == 2 or len(words) >= 4 and words[2] == "dumu")
                    and "-" in words[1] and "(" not in words[1]):
                yield n, 1, "counted_person"
                yield n, 1, "counted_party"
            if len(words) == 2:
                if words[0] == "ki" and words[1].endswith("-ta"):
                    yield n, 1, "source"
                    yield n, 1, "source_suffix"
                if words[0] in ("giri3", "ugula", "kiszib3"):
                    yield n, 1, {"giri3": "intermediary", "ugula": "supervisor",
                                 "kiszib3": "attribution"}[words[0]]
                if words[1] == "engar":
                    yield n, 0, "farmer_party"
                    yield n, 1, "farmer"
            if words[0] == "szunigin":
                yield n, 0, "recap"
            if words[0] == "iti" and len(words) > 1 and not re.search(r"\d+\(", words[1]):
                yield n, 0, "month"
            if words[0] == "a-ra2" and any(w.endswith("-kam") for w in words):
                yield n, 0, "occasion"
                yield n, 0, "occasion_link"
            if words == ("kaskal-sze3",):
                yield n, 0, "travel"
            if words[-1] in ("zi-ga", "zi-ga-am3") and (
                words[0] == "szunigin" or len(words) == 1 and previous[:1] == ("szunigin",)
            ):
                yield n, len(words) - 1, "completed_issue"
            for j, token in enumerate(words):
                if token in {"zi-ga", "zi-ga-am3"}:
                    yield n, j, "shared_issue"
                    yield n, j, "issue_link"
                if words[j:j + 2] == ("szu", "ba-ti"):
                    yield n, j, "completed_receipt"
                if token in {"gin2", "id-gur2"} and j and consistency.NUMERAL.fullmatch(words[j - 1]):
                    if j + 1 < len(words) and words[j + 1] in {"i3", "i3-gesz"}:
                        yield n, j - 1, "oil_" + token
                if token in {"sze", "kasz", "ninda", "dabin", "udu", "gu4"}:
                    if j and (consistency.NUMERAL.fullmatch(words[j - 1]) or words[j - 1] == "sila3"):
                        yield n, j, "unclassified_" + token
        previous = words


def _receipt_scope(entries):
    """Report co-occurrence, without assuming that two actions have identical scope."""
    grain = workers = applied = False
    for entry in entries:
        if entry["kind"] == "calculation":
            continue
        action = entry.get("action") or {}
        receipt = action.get("type") == "receipt" and action.get("state") == "source_asserts_completed"
        types = {x["type_id"] for x in entry.get("items") or []}
        rate = any(m["function"] == "rate" for m in entry.get("measurements") or [])
        if "personnel" in types and rate:
            workers = True
            applied |= receipt
        elif "barley" in types and "personnel" not in types and not rate and receipt:
            grain = True
    return {"grain_receipt_with_rate": grain and workers, "receipt_on_rate": grain and applied}


def observations(original, record):
    """Test direct physical bindings and the explicitly document-wide payroll indicators."""
    signals = list(cues(original))
    if not signals:
        return {}
    wanted = {(n, pos) for n, pos, _ in signals}
    anchors = {a["id"]: {(s["line"], pos) for s in a["spans"]
                          for pos in range(s["token_start"], s["token_end"])
                          if (s["line"], pos) in wanted}
               for a in record["document"]["evidence"]}
    hits = defaultdict(set)
    completed = Counter()
    spans = {a["id"]: a["spans"] for a in record["document"]["evidence"]}

    def on_line(name, obj):
        # The selected span can start on the month name or ordinal numeral,
        # excluding its immediately preceding cue.
        hits[name].update((s["line"], 0) for k in obj["evidence"] for s in spans[k])

    def places(refs):
        return set().union(*(anchors[k] for k in refs or []))

    def mark(name, obj):
        hits[name].update(places(obj.get("evidence")))

    mentions = {m["id"]: m for m in record["mentions"]}
    for m in mentions.values():
        if m["kind"] == "person":
            mark("counted_person", m)
            if (m["search_form"] or "").endswith("-ta"):
                mark("source_suffix", m)
    for r in record["relations"]:
        if r["type"] == "title" and (r["value"] or {}).get("code") == "farmer":
            mark("farmer", r)
        if r.get("subject_id") in mentions and "kiszib3" in (r.get("native_label") or ""):
            mark("attribution", mentions[r["subject_id"]])
        if r["type"] == "unclassified" and "a-ra2" in (r.get("native_label") or ""):
            mark("occasion_link", r)
    for date in record["document"]["dates"]:
        if date["kind"] == "calendar" and (date.get("month_name") or date.get("month_number")):
            on_line("month", date)
        if (date.get("occurrence") or {}).get("value"):
            on_line("occasion", date["occurrence"])
    purposes = {p["id"]: p for p in record["document"]["purposes"]}
    for entry in record["entries"]:
        for p in entry.get("participants") or []:
            if p["ref"] in mentions:
                role = "farmer_party" if p["role"] == "document_party" else p["role"]
                mark(role, mentions[p["ref"]])
                if p["role"] == "document_party" and mentions[p["ref"]]["kind"] == "person":
                    mark("counted_party", mentions[p["ref"]])
                if p["role"] == "unclassified" and "kiszib3" in (p.get("native_label") or ""):
                    mark("attribution", mentions[p["ref"]])
        action = entry.get("action") or {}
        if action.get("state") == "source_asserts_completed":
            mark("completed_" + str(action["type"]), action)
        if action.get("type") == "issue":
            mark("issue_link", action)
            if action.get("state") == "source_asserts_completed":
                completed.update(places(action["evidence"]))
        if entry["kind"] in {"total", "subtotal", "balance"}:
            mark("recap", entry)
        if (entry.get("occurrence") or {}).get("value"):
            on_line("occasion", entry["occurrence"])
        for link in entry.get("purposes") or []:
            purpose = purposes.get(link["ref"], {})
            if purpose.get("category") == "travel_provision":
                mark("travel", purpose)
        for item in entry.get("items") or []:
            if item["type_id"] == "unclassified":
                hits["unclassified"].update(places(item["designation"]))
        for m in entry.get("measurements") or []:
            if m["function"] == "amount" and (m["adopted"] or {}).get("dimension"):
                for term in (m.get("expression") or {}).get("terms", []):
                    if not term.get("deleted"):
                        mark("oil", term)
    hits["shared_issue"] = {p for p, count in completed.items() if count > 1}
    hits["occasion_link"].update(hits["occasion"])
    scope = _receipt_scope(record["entries"]) if any(k == "receipt_on_rate" for _, _, k in signals) else {}
    result = {}
    for n, pos, name in signals:
        prefix = name.partition("_")[0]
        field = prefix if prefix in {"unclassified", "oil"} else name
        result[n, pos, name] = int(scope[name] if name in scope else (n, pos) in hits[field])
    return result


def collect(root):
    """Recover the same release-baseline cohort for both sides of each comparison."""
    witnesses, kinds = registry.originals(root)
    base = {r["source_id"]: provenance.baseline_source(r) for r in rows(root, "sources")}
    prior = {r["current_version_hash"] for r in base.values() if r["current_version_hash"]}
    versions = {r["version_hash"]: r for r in rows(root, "history") if r["version_hash"] in prior}
    authors = {r["version_hash"]: r["admission"]["author"] for r in rows(root, "admission")
               if r["admission"].get("author") and r["version_hash"] in prior}
    partition, _ = review._recovery(root)
    for r in partition:
        if r["version_hash"] in prior:
            authors.setdefault(r["version_hash"], r["author"])
    for row in rows(root, "default_records"):
        if not row["current"]:
            continue
        sid = row["source_id"]
        old = base.pop(sid)
        version = old["current_version_hash"]
        ledger = old["ledger"]
        text = witnesses[sid, row["original_hash"]]
        after = observations(text.decode(), row["record"])
        if version:
            prior.remove(version)
            if version == row["version_hash"]:
                before = after
                genre = row["record"]["document"]["document_type"]
            else:
                saved = versions.pop(version)
                require(saved["original_hash"] == row["original_hash"], f"{sid}: changed transcription")
                record = defaults.materialize(saved, text)["record"]
                before = observations(text.decode(), record)
                genre = record["document"]["document_type"]
            head = ledger["canonical"]
            date = datetime.fromtimestamp(head["created"], timezone.utc).date().isoformat()
            decision = ledger["current_decision"] or {}
            require(not decision or decision["version_hash"] == version, f"{sid}: misbound reviewer")
            label = decision.get("reviewer")
            group = (str(genre), head["work_kind"], date, label, authors.get(version))
        else:
            group, before = None, {}
        yield sid, text, group, before, after
    require(not prior and not versions, "missing baseline comparisons")
    for sid in sorted(base):
        text = witnesses[sid, kinds[sid, "registered"]]
        yield sid, text, None, {}, None


def _spread(cells):
    """Within comparable strata, measure mean absolute percentage-point differences.

    Each document contributes its mean hit rate. Only pairs of cohorts with at
    least five documents each enter. Weight by the smaller group's sample size.
    """
    covered = []
    for stratum in sorted(cells):
        groups = cells[stratum]
        for left, right in combinations(sorted(groups), 2):
            a, b = groups[left], groups[right]
            weight = min(len(a), len(b))
            if weight >= 5:
                covered.append((weight, abs(fsum(a) / len(a) - fsum(b) / len(b))))
    if not covered:
        return None
    return round(100 * fsum(n * gap for n, gap in covered) / sum(n for n, _ in covered), 3)


def analyze(population, output=None):
    """Compare the same cues and strata before and after the corrections."""
    totals = defaultdict(Counter)
    count = Counter()
    labels = Counter()
    cells = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for sid, text, group, before, after in population:
        kind = "unselected" if after is None else "paired" if group else "added"
        count[kind] += 1
        if after is None:
            counts = Counter(k for n, pos, k in cues(text.decode()))
            for name, n in counts.items():
                totals[name]["unselected"] += n
            if output:
                for n, pos, name in cues(text.decode()):
                    output.writerow([sid, kind, n, pos, name, None, None])
            continue
        if group:
            require(before.keys() == after.keys(), f"{sid}: mismatched opportunities")
            labels["author"] += group[4] is not None
            labels["reviewer"] += group[3] is not None
        observed = defaultdict(list)
        for key, result in after.items():
            n, pos, name = key
            if output:
                output.writerow([sid, kind, n, pos, name, before.get(key), result])
            if not group:
                totals[name]["added"] += 1
                totals[name]["added_hits"] += result
                continue
            observed[name].append((before[key], result))
        if not observed:
            continue
        length = sum(1 for _ in consistency.numbered_lines(text.decode()))
        genre, route, day, reviewer, author = group
        period = "later" if day >= "2026-10-25" else "earlier"
        stratum = (genre, "short" if length <= 8 else "medium" if length <= 20 else "long")
        for name, pairs in observed.items():
            summary = totals[name]
            summary["paired"] += len(pairs)
            summary["documents"] += 1
            summary["gained"] += pairs.count((0, 1))
            summary["lost"] += pairs.count((1, 0))
            summary["changed_documents"] += int(any(a != b for a, b in pairs))
            for stage, values in zip(("before", "after"), zip(*pairs)):
                summary[stage] += sum(values)
                for label, key in (("route", route), ("period", period), ("day", day),
                                   ("reviewer", reviewer), ("author", author)):
                    if key is not None:
                        bucket = stratum if label == "route" else (*stratum, route)
                        cells[name, stage, label][bucket][key].append(sum(values) / len(values))
    rates = {name: {column: [_spread(cells[name, t, column]) for t in ("before", "after")]
                    for column in ("route", "period", "day", "reviewer", "author")}
             for name in sorted(totals)}
    return dict(sources=dict(count), baseline_labels=dict(labels), signals=dict(totals), matched_gaps_pp=rates)


def validate(root):
    return analyze(collect(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, help="write cue results to this new CSV file")
    args = parser.parse_args()
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["source", "population", "line", "token", "signal", "before", "after"])
            result = analyze(collect(args.root), writer)
    else:
        result = validate(args.root)
    print(json.dumps(result, indent=2, sort_keys=True))
