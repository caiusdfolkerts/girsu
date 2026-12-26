"""Generate defaults and every shipped graph directly from canonical evidence."""

from pathlib import Path

from girsu import RESEARCH_POLICY_FINGERPRINT
from . import defaults, graph, registry, storage
from .graph.shared import published_hubs
from .storage import require, rows


def default_rows(records, witnesses):
    for row in records:
        yield defaults.materialize(row, witnesses[row["source_id"], row["original_hash"]])


def rebuild(root):
    """Run on a separate staging tree. Do not copy any old derived dataset."""
    root = Path(root)
    records = list(rows(root, "records"))
    witnesses, _ = registry.originals(root)
    index = storage.write_dataset(root, "default_records", default_rows(records, witnesses),
                                  policy=RESEARCH_POLICY_FINGERPRINT)
    yield "default_records", index.total
    build = graph.rebuild(records, rows(root, "sources"), hubs=published_hubs())
    for name in build:
        index = storage.write_dataset(root, name, build[name])
        if name in build.artifacts:
            require(index.stream() == build.artifacts[name], f"{name}: accounting stream")
        yield name, index.total
