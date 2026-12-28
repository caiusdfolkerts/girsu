"""Cross-record vocabulary and literal descriptions, never identity links."""
from collections import Counter
import gzip
import json

from ..provenance import BASE
from ..storage import decode, digest, require
from .connected import CHILDREN, walk, relation_value, escape


CONCEPTS = {
    "action": ("state", "type"), "date_link": ("role",), "item": ("type_id",),
    "offset": ("unit",), "participant": ("role",), "place_link": ("role",),
    "purpose_link": ("role",), "quantity": ("dimension",), "status_value": ("code",),
    "title_value": ("code",),
}


def calendar(value):
    keys = ("day", "month_name", "month_number", "occurrence", "year_formula", "year_number")
    result = {k: {"present": k in value, "value": value.get(k)} for k in keys}
    if value.get("occurrence"):
        result["occurrence"]["value"] = value["occurrence"]["value"]
    return result


def feature(kind, key, value):
    if not isinstance(value, str) or not value:
        return
    if key in CONCEPTS.get(kind, ()):
        if value not in {"unclassified", "other", "unknown", "unresolved", "uncertain", "unspecified"}:
            return "controlled_concept", kind + "." + key, value
    elif kind == "quantity" and key == "standard_ref":
        return "controlled_reference", "interpreted_standard", value
    elif kind == "term" and key == "unit" and not value.startswith("atf:"):
        return "controlled_reference", "interpreted_unit", value
    elif key in ("native_label", "native_term"):
        return "exact_lexical_feature", "native_spelling", value
    elif key == "native_term_id" or (kind == "term" and key == "unit") or (
            kind in ("ordinal_attribute", "lexical_attribute") and key == "value"):
        if value.startswith("atf:"):
            return "exact_lexical_feature", "native_id", value


def assignment_feature(assignment, owners):
    target = assignment["target"]
    kind, owner = owners[target["record_id"]]
    field = target["field"]
    if field == "/value/code":
        kind = relation_value(owner)
    elif kind == "item" and field.startswith("/attributes/") and field.endswith("/value"):
        kind = CHILDREN["item_attributes"][field.split("/")[2]]
    elif kind == "measurement" and field.rsplit("/", 1)[0] in {
            "/adopted", "/adopted/numerator", "/adopted/denominator"}:
        kind = "quantity"
    elif kind in {"entry", "date"} and field == "/occurrence/value":
        kind = "ordinal_attribute"
    return feature(kind, field.rsplit("/", 1)[-1], assignment["value"])


def _features(record):
    objects = list(walk(record))
    owners = {obj["id"]: (kind, obj) for _, obj, kind, _, candidate in objects
              if not candidate and "id" in obj}
    enclosing = {}
    for pointer, obj, kind, parent, candidate in objects:
        owner = pointer if "id" in obj else enclosing[parent]
        enclosing[pointer] = owner
        if kind == "date" and obj["kind"] == "calendar" and any(
                obj.get(k) is not None for k in ("day", "month_name", "month_number", "year_formula", "year_number")):
            yield ("same_description", "calendar_components", calendar(obj)), pointer, pointer, "object_description"
        for key in sorted(obj):
            value = obj[key]
            path = pointer + "/" + escape(key)
            if kind == "components":
                item = feature("term", "unit", key)
                if item:
                    yield item, owner, path, "property_name"
            elif kind == "assignment" and key == "value":
                item = assignment_feature(obj, owners)
                if item:
                    yield item, owner, path, "value"
            else:
                item = feature(kind, key, value)
                if item:
                    yield item, owner, path, "value"


def features(record):
    return sorted(_features(record),
                  key=lambda item: (item[2].startswith("/qualifications/"),
                                    tuple(int(k) if k.isdecimal() else k for k in item[2].split("/"))))


def key(item):
    kind, namespace, value = item
    if isinstance(value, dict):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return kind, namespace, value


def published_hubs():
    """Only historical key-to-ID assignments are inputs, never incidence counts."""
    data = (BASE / "hub_ids.jsonl.gz").read_bytes()
    require(digest(data) == "1b05849d52270d868d89bbb9b98274aa6f8610876145a741645abb19d318c320",
            "historical hub assignments changed")
    for line in gzip.decompress(data).split(b"\n")[:-1]:
        yield decode(line)


class Hubs:
    """Scope shared keys to multiple records and preserve published opaque IDs."""

    def __init__(self, hubs=(), hub_max=0):
        self.by_key = {}
        self.ids = {}
        self.hub_max = hub_max
        seen = set()
        for hub in hubs:
            identity = key((hub["kind"], hub["namespace"], hub["value"]))
            index = hub["id"]
            if identity in self.ids or index in seen or type(index) is not int or index < 1:
                raise ValueError(f"Duplicate or invalid shared hub {index}")
            self.ids[identity] = index
            seen.add(index)
            self.hub_max = max(self.hub_max, index)
        self.record_counts = Counter()
        self.incidence_counts = Counter()

    def add(self, record):
        seen = set()
        for item, *_ in features(record):
            identity = key(item)
            self.by_key.setdefault(identity, item)
            seen.add(identity)
            self.incidence_counts[identity] += 1
        self.record_counts.update(seen)

    def finish(self):
        for identity in self.by_key:
            if self.record_counts[identity] > 1 and identity not in self.ids:
                self.hub_max += 1
                self.ids[identity] = self.hub_max

    def hubs(self):
        result = []
        for identity, (kind, namespace, value) in self.by_key.items():
            if self.record_counts[identity] > 1:
                result.append({"id": self.ids[identity], "kind": kind, "namespace": namespace,
                               "value": value, "records": self.record_counts[identity],
                               "incidences": self.incidence_counts[identity]})
        return sorted(result, key=lambda hub: hub["id"])

    def incidences(self, row, record):
        items = []
        targets = {obj["id"]: p for p, obj, _, _, candidate in walk(record)
                   if not candidate and "id" in obj} if any("alternatives" in q for q in record["qualifications"]) else {}
        for item, owner, pointer, mode in features(record):
            identity = key(item)
            if self.record_counts[identity] > 1:
                edge = [self.ids[identity], owner, pointer, mode]
                if pointer.startswith("/qualifications/"):
                    assignment = pointer.split("/value", 1)[0]
                    _, _, q, _, _, option, _, index = assignment.split("/")
                    target = record["qualifications"][int(q)]["alternatives"]["options"][int(option)]["assignments"][int(index)]["target"]
                    edge.append({"assignment": assignment, "target": targets[target["record_id"]] + target["field"]})
                items.append(edge)
        return {"source_id": row["source_id"], "record_hash": row["version_hash"],
                "record_no": row["record_no"], "incidences": items}
