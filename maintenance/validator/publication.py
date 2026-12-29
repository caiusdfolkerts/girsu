"""Additional checks for new submissions and selected versions."""

from . import endpoints, item_words, native, search, temporal
from .. import (absence, account_repeats, cattle, citations, determinatives, documentary,
                fragments, operator_context, operator_links, option_accounts, physical,
                populations, recaps, relationships, subtractions, unit_citations)
from ..attachments import redundant_items, redundant_mentions, redundant_purposes, redundant_relations


def errors(record, original):
    yield from absence.errors(record)
    yield from account_repeats.errors(record)
    yield from option_accounts.errors(record)
    yield from physical.errors(record, original)
    yield from citations.errors(record)
    yield from redundant_mentions(record)
    yield from redundant_items(record)
    yield from redundant_purposes(record)
    for key, keep in redundant_relations(record):
        yield f"{key}: duplicate native assertion of {keep}"
    yield from native.errors(record, original)
    yield from search.errors(record)
    yield from item_words.errors(record, original)
    yield from endpoints.errors(record)
    yield from fragments.errors(record, original)
    yield from populations.errors(record)
    yield from recaps.errors(record, original)
    yield from subtractions.errors(record, original)
    if b"la2" in original:
        missing = {s["term"] for module in (operator_links, operator_context)
                   for s in module.candidates(record, original)}
        for term in sorted(missing):
            yield f"{term}: retain the written la2 in the subtrahend evidence"
    for term, _, line, pos, _ in unit_citations.candidates(record, original):
        yield f"{term}: cite the written unit at line {line}, token {pos}"
    yield from temporal.errors(record, original)
    yield from cattle.errors(record, original)
    yield from documentary.errors(record, original)
    yield from determinatives.errors(record, original)
    yield from relationships.legend_errors(record)
