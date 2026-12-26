"""Regenerate the current release inventory and coverage, without altering Girsu."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

from girsu import Graph
from . import Account, VERSION
from .evidence import parts


def census(graph):
    result = defaultdict(Counter)
    digest = sha256()
    for row in graph.iter_records(current_only=False):
        original = graph._source_original(row["record"])
        if not row["current"]:
            archival = Account(row, original, "conventional")
            result["archival (excluded)"]["records"] += 1
            result["archival (excluded)"]["measurements"] += len(archival.readings)
            for r in archival:
                result["archival (excluded)"][r.reason or "scalar"] += 1
            continue
        digest.update((row["source_id"] + " " + row["version_hash"] + " " +
                       row["default_record_sha256"] + " " + row["original_hash"] + "\n").encode())
        result["population"]["records"] += 1
        strict = Account(row, original)
        book = Account(row, original, "conventional")
        for r in book:
            result["population"]["measurements"] += 1
            for term in (r.measurement.get("expression") or {}).get("terms") or []:
                if term:
                    result["written units"][term.get("unit") or "(null)"] += 1
            for a in parts(r.native):
                dim = a.get("dimension") or "(null)"
                for unit in a.get("components") or {}:
                    result["adopted units/" + dim][unit] += 1
                label = a.get("standard_ref") or (a.get("native_standard") or {}).get("native_term_id")
                if label:
                    result["standards/" + dim][label] += 1
            result["functions"][r.function or "(null)"] += 1
            result["strict"][strict[r.id].reason or "scalar"] += 1
            result["conventional"][r.reason or "scalar"] += 1
            for ev in r.evidence:
                if ev.relations:
                    result["scoped labels"].update(ev.labels)
                if ev.problem:
                    result["evidence cautions"][ev.problem] += 1
            if r.value:
                result["scalars by function"][r.function] += 1
                if r.value.scale.standard.startswith("local:"):
                    result["local units"][r.value.scale.unit] += 1
            if r.function == "rate":
                result["rates"][r.reason or "scalar"] += 1
            if r.function != "amount":
                continue
            a = r.native or {}
            dim = a.get("dimension") or "(null)"
            result["amounts/" + dim][r.reason or "scalar"] += 1
            if dim == "capacity":
                label = "coded" if a.get("standard_ref") else "native" if a.get("native_standard") else "absent"
                result["capacity labels"][label] += 1
                v = strict[r.id].value
                status = ("unresolved" if not v else "royal" if v.scale.standard.startswith("royal:")
                          else "unchanged " + v.scale.unit)
                result["strict capacity/" + label][status] += 1
                if not r.value:
                    result["capacity holds/" + label][r.reason] += 1
                if r.value:
                    origin = "derived" if r.measurement.get("derivation") else "written"
                    result["capacity origin"][origin] += 1
                    result["capacity in sila3"][label] += 1
                    if set(a["components"]) == {"sila3"}:
                        result["unchanged sila3"][label] += 1
            if r.reason and a.get("components"):
                result["held amount units/" + dim].update(a["components"].keys())
        for c in book.checks():
            group = "memberships" if c.pointer.endswith("/membership") else "recipes"
            result[group][c.status] += 1
        if any(rule and rule.condition == "messenger oil" for r in book for _, _, rule in r.rules):
            for r in Account(row, original, "conventional", messenger_oil=True):
                if r.value and not book[r.id].value:
                    result["extra with messenger oil"][r.function] += 1
    return {"rules": VERSION, "population_sha256": digest.hexdigest(), "counts": result}


if __name__ == "__main__":
    print(json.dumps(census(Graph()), sort_keys=True, indent=2))
