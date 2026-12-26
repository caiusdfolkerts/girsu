"""Generate account rows, exact linear systems, bounds and deduplicated proofs."""
from hashlib import sha256
import json

from .bounds import count_bounds
from .connected import parse
from .linear import Linear
from .network import Network


STREAMS = {"accounting_accounts": "accounts.jsonl", "accounting_linear_systems": "linear_systems.jsonl"}


def encode(row):
    return json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def conclusion(network, inference):
    local = inference["output"]["local_id"]
    measurement = network.measurements[local]
    entry_id = network.entry_of[local]
    entry = network.entries[entry_id]
    version = network.version

    def anchor(key):
        if key is not None:
            return {"json_pointer": network.refs[key]["json_pointer"], "version_hash": version}
        return None

    value = inference["value"]
    pointer = network.refs[local]["json_pointer"]
    scope = {
        "allocation_basis": entry.get("allocation_basis"), "entry_action_state": (entry.get("action") or {}).get("state"),
        "entry_date_links": entry.get("dates"), "entry_kind": entry["kind"],
        "entry_pointer": network.refs[entry_id]["json_pointer"], "function": measurement["function"],
        "inherited_periods": [anchor(p["local_id"]) for p in inference.get("inherited_time_basis", [])],
        "interpretation_world": "adopted_canonical_record_not_an_alternative_selection",
        "part": anchor(entry["part_id"]), "subject": anchor(measurement["subject_ref"]),
    }
    key = {"scope": scope, "target_pointer": pointer, "typed_value": value, "version_hash": version}
    identifier = sha256(encode(key)).hexdigest()
    if inference.get("quantity_interpretation") == "signed_formal_balance_vector":
        category = "formal_signed_vector"
    elif value["dimension"] == "count" and value["components"] == {"count": "0"}:
        category = "zero_count_consequence"
    elif measurement.get("derivation", {}).get("operation") == "sum_members":
        category = "calculated_recap"
    else:
        category = "conditional_quantity"
    return {"assertion_layer": "derived_conditional", "category": category,
            "conclusion_id": identifier, "key": key, "proofs": [], "target": anchor(local)}


def proof(inference, line, index, artifact):
    return {"artifact": artifact["name"].rsplit("/", 1)[-1],
            "artifact_sha256": artifact["sha256"], "conditions": inference["conditions"],
            "domain_certificate": inference.get("domain_certificate"),
            "json_pointer": f"/inferences/{index}", "jsonl_line": line,
            "linear_combination": inference.get("linear_combination"),
            "qualification_count": len(inference["qualifications"]), "rule": inference["rule"]}


class Accounts:
    """Stream account rows once. Retain the small derivative streams and proof references."""

    def __init__(self, build):
        self.build = build
        self.linear = []
        self.bounds = []
        self.inferences = {name: [] for name in STREAMS}
        self.complete = False
        self.digests = {}

    def stream(self):
        self.linear.clear()
        self.bounds.clear()
        for references in self.inferences.values():
            references.clear()
        digests = {name: sha256() for name in STREAMS}
        sizes = dict.fromkeys(STREAMS, 0)
        for line, row in enumerate(self.build.records, 1):
            network = Network(parse(row), row)
            account = network.build()
            linear = Linear(network).build()
            if linear:
                self.linear.append(linear)
                self.bounds.extend(count_bounds(network, linear))
            for name, result, number in (("accounting_accounts", account, line),
                                         ("accounting_linear_systems", linear, len(self.linear))):
                if result is None:
                    continue
                raw = encode(result) + b"\n"
                digests[name].update(raw)
                sizes[name] += len(raw)
                for i, inference in enumerate(result["inferences"]):
                    self.inferences[name].append((conclusion(network, inference), inference, number, i))
            yield account
        for name, filename in STREAMS.items():
            info = {"name": "accounting/" + filename, "sha256": digests[name].hexdigest(), "bytes": sizes[name]}
            self.digests[name] = info
            historical = self.build.artifacts.setdefault(name, info)
            if historical["name"] == info["name"] and historical != info:
                raise ValueError(f"{name}: logical accounting artifact digest differs")
            if historical["name"] not in {info["name"], info["name"] + ".gz"}:
                raise ValueError(f"{name}: unknown proof artifact")
        self.complete = True

    def conclusions(self):
        result = {}
        for name, inferences in self.inferences.items():
            for value, inference, line, i in inferences:
                ident = value["conclusion_id"]
                entry = result.setdefault(ident, dict(value, proofs=[]))
                entry["proofs"].append(proof(inference, line, i, self.build.artifacts[name]))
        return [result[key] for key in sorted(result)]


def accounting(build, name):
    if not hasattr(build, "accounts"):
        build.accounts = Accounts(build)
    accounts = build.accounts
    if name == "accounting_accounts":
        if not accounts.complete:
            return accounts.stream()
        return (Network(parse(row), row).build() for row in build.records)
    if not accounts.complete:
        for _ in accounts.stream():
            pass
    if name == "accounting_linear_systems":
        return iter(accounts.linear)
    if name == "count_bounds":
        return iter(accounts.bounds)
    if name == "accounting_conclusions":
        return iter(accounts.conclusions())
    raise KeyError(name)
