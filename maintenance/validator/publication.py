"""Additional checks for new submissions and selected versions."""

from . import endpoints, item_words, native, search, temporal
from .. import (absence, account_repeats, cattle, citations, determinatives, documentary,
                fragments, physical, populations, recaps, relationships, subtractions)
from ..attachments import redundant_items, redundant_mentions, redundant_purposes


def errors(record, original):
    yield from absence.errors(record)
    yield from account_repeats.errors(record)
    yield from physical.errors(record, original)
    yield from citations.errors(record)
    yield from redundant_mentions(record)
    yield from redundant_items(record)
    yield from redundant_purposes(record)
    yield from native.errors(record, original)
    yield from search.errors(record)
    yield from item_words.errors(record, original)
    yield from endpoints.errors(record)
    yield from fragments.errors(record, original)
    yield from populations.errors(record)
    yield from recaps.errors(record, original)
    yield from subtractions.errors(record, original)
    yield from temporal.errors(record, original)
    yield from cattle.errors(record, original)
    yield from documentary.errors(record, original)
    yield from determinatives.errors(record, original)
    yield from relationships.legend_errors(record)
