"""Additional checks for new submissions and selected versions."""

from . import temporal, endpoints, native
from .. import cattle, documentary, populations, relationships


def errors(record, original):
    yield from native.errors(record, original)
    yield from endpoints.errors(record)
    yield from populations.errors(record)
    yield from temporal.errors(record, original)
    yield from cattle.errors(record, original)
    yield from documentary.errors(record, original)
    yield from relationships.legend_errors(record)
