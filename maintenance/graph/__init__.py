"""Rebuild canonical Girsu evidence graphs independently of research defaults."""
from collections.abc import Mapping
from functools import cached_property
from itertools import zip_longest
from pathlib import Path

from .alternatives import alternatives
from .connected import connected, parse
from .documentary import documentary
from .shared import Hubs, published_hubs
from .temporal import temporal


def index_binding(dataset, row):
    """Return only the binding columns used by the given graph index."""
    if dataset in {"shared_hubs", "cross_record_citations", "documentary_bridges"}:
        return {}
    if dataset == "accounting_conclusions":
        return {"version_hash": row["target"]["version_hash"]}
    if dataset == "unresolved_documentary_citations":
        return {"version_hash": row["record_version"]}
    if dataset == "alternative_connections":
        binding = row
    elif dataset == "temporal":
        binding = row["context"]
    elif dataset == "shared_incidences":
        binding = row
    else:
        binding = row["binding"]
    return {"source_id": binding["source_id"],
            "version_hash": binding["record_hash"] if "record_hash" in binding else binding["version_hash"]}


class Build(Mapping):
    """A repeatable dataset view. Raw record strings are retained for traversal order."""

    datasets = ("connected", "shared_hubs", "shared_incidences", "temporal", "alternatives",
                "alternative_connections", "cross_record_citations", "documentary_bridges",
                "unresolved_documentary_citations", "accounting_accounts", "accounting_linear_systems",
                "count_bounds", "accounting_conclusions")

    def __init__(self, records, sources, hubs, hub_max, artifacts):
        self.records = sorted(records, key=lambda row: row["record_no"])
        self.sources = {}
        for source in sources:
            sid = source["source_id"]
            if sid in self.sources:
                raise ValueError(f"Duplicate source {sid}")
            self.sources[sid] = {k: source[k] for k in ("source_id", "current_version_hash",
                                                        "canonical_state", "coverage_status")}
        if len({r["source_id"] for r in self.records}) != len(self.records):
            raise ValueError("Duplicate selected source")
        if len({r["record_no"] for r in self.records}) != len(self.records):
            raise ValueError("Duplicate record number")
        self.shared = Hubs(hubs, hub_max)
        self.artifacts = dict(artifacts or {})
        for row in self.records:
            if row["source_id"] not in self.sources:
                raise ValueError(f"{row['source_id']}: missing source binding")

    @cached_property
    def hub_max(self):
        for row in self.records:
            self.shared.add(parse(row))
        self.shared.finish()
        return self.shared.hub_max

    @cached_property
    def citations(self):
        return documentary(self.records)

    @cached_property
    def options(self):
        results, connections = [], []
        for row in self.records:
            record = parse(row)
            branches, groups = alternatives(record, row, self.sources[row["source_id"]])
            results.extend(branches)
            connections.extend(groups)
        return {"alternatives": results, "alternative_connections": connections}

    def __iter__(self):
        return iter(self.datasets)

    def __len__(self):
        return len(self.datasets)

    def __getitem__(self, name):
        if name == "connected":
            rows = sorted(self.records, key=lambda row: row["source_id"])
            return (connected(row, self.sources[row["source_id"]]) for row in rows)
        if name in {"shared_hubs", "shared_incidences"}:
            self.hub_max
            if name == "shared_hubs":
                return iter(self.shared.hubs())
            return (self.shared.incidences(row, parse(row)) for row in self.records)
        if name == "temporal":
            return (result for row in self.records
                    if (result := temporal(parse(row), row, self.sources[row["source_id"]])) is not None)
        if name in {"alternatives", "alternative_connections"}:
            return iter(self.options[name])
        if name in {"cross_record_citations", "documentary_bridges", "unresolved_documentary_citations"}:
            return iter(self.citations[name])
        if name in {"accounting_accounts", "accounting_linear_systems", "count_bounds", "accounting_conclusions"}:
            from .accounting import accounting
            return accounting(self, name)
        raise KeyError(name)


def rebuild(records, sources, *, hubs=(), hub_max=0, artifacts=None):
    """Return a lazy graph build from unpacked evidence and registry rows."""
    return Build(records, sources, hubs, hub_max, artifacts)


def validate(root):
    """Compare every stored row with a fresh reconstruction against the release inputs."""
    from girsu import Graph
    graph = Graph(Path(root))
    from .accounting import STREAMS
    from ..storage import encode
    artifacts = {}
    for name, filename in STREAMS.items():
        accepted = {"accounting/" + filename, "accounting/" + filename + ".gz"}
        matches = [item for item in graph._index(name)["manifest"]["sources"] if item["name"] in accepted]
        if len(matches) != 1:
            raise ValueError(f"{name}: ambiguous proof artifact")
        artifacts[name] = matches[0]
    build = rebuild(graph.rows("records"), graph.rows("sources"),
                    hubs=published_hubs(), artifacts=artifacts)
    counts = {}
    missing = object()
    for name in build:
        count = 0
        for i, (actual, expected) in enumerate(zip_longest(graph.rows(name), build[name], fillvalue=missing)):
            if actual is missing or expected is missing or encode(actual) != encode(expected):
                raise ValueError(f"{name} row {i}: stored graph differs from canonical reconstruction")
            count += 1
        counts[name] = count
    return counts
