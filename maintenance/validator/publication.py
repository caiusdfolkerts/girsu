"""Additional checks for new submissions and selected versions."""

from . import endpoints, native
from .. import cattle, documentary, relationships


def errors(record, original):
    yield from native.errors(record, original)
    yield from endpoints.errors(record)
    yield from cattle.errors(record, original)
    yield from documentary.errors(record, original)
    yield from relationships.legend_errors(record)
