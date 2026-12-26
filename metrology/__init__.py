"""Read-only quantitative views of Girsu's default records."""
from .account import Account, Check
from .arithmetic import Incompatible, Scale, Value, exact, replay
from .normalize import Reading
from .units import RULES, VERSION


def accounts(graph, mode="strict", *, sources=None, messenger_oil=False, include_archival=False):
    """Stream default accounts, or use indexed access for selected source IDs."""
    if isinstance(sources, str):
        sources = (sources,)
    rows = (graph.iter_records(current_only=not include_archival) if sources is None else
            (graph.research(s, current_only=not include_archival) for s in dict.fromkeys(sources)))
    for row in rows:
        yield Account(row, graph._source_original(row["record"]), mode, messenger_oil=messenger_oil)
