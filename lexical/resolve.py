"""Project annotations onto complete evidence selections; never onto mere substrings."""
from collections import defaultdict
from dataclasses import dataclass

from .align import Link, key, readable
from .fields import Field, Tokens


@dataclass(frozen=True, slots=True)
class Reading:
    analysis: int
    links: tuple[Link, ...]
    kind: str


@dataclass(frozen=True, slots=True)
class Match:
    analysis: int
    route: str
    scope: str
    first: int
    stop: int
    marked: bool


def positions(link):
    return tuple((link.line, i) for i in range(link.start, link.end))


class Resolver:
    """A document-local index from raw token positions to annotated word groups."""
    def __init__(self, tokens: Tokens, links: dict[Link, int], forms, marks, deleted):
        self.tokens = tokens
        self.links = {p: link for link in links for p in positions(link)}
        self.forms = forms
        self.marks = marks
        self.deleted = deleted
        self.readings = defaultdict(list)
        self.incomplete = set()
        self.tags = set()
        self.variants = set()

    def add(self, reading):
        self.readings[reading.links[0]].append(reading)

    def resolve(self, field: Field):
        selected = {}
        marks = set()
        for i, (line, token, a, b) in enumerate(field.pieces):
            pos = line, token
            if (a, b) == (0, len(self.tokens[pos])):
                selected[pos] = i
            else:
                marks.add(i)
            link = self.links.get(pos)
            if pos in self.marks or (link and link.marked):
                marks.add(i)

        size = len(field.pieces)
        hits = []
        covered = set()
        phrases = set()
        conflicts = {i for pos, i in selected.items()
                     if pos in self.links and self.links[pos].match == 'conflict'}
        incomplete = {i for pos, i in selected.items() if self.links.get(pos) in self.incomplete}

        def complete(part):
            # A field may cite disjoint pieces in an authored order. The
            # tokens of each individual alignment must still be consecutive.
            i = selected.get((part.line, part.start))
            return i is not None and all(
                selected.get((part.line, j)) == i + j - part.start
                for j in range(part.start + 1, part.end))

        for link in dict.fromkeys(self.links[p] for p in selected if p in self.links):
            for reading in self.readings.get(link, ()):
                if not all(map(complete, reading.links)):
                    continue
                indices = [selected[p] for part in reading.links for p in positions(part)]
                # All members must occur in the annotated order. A PSU may
                # be discontinuous, even when its endpoints enclose a phrase.
                if len(reading.links) > 1 and indices != sorted(indices):
                    continue
                first, stop = indices[0], indices[-1] + 1
                whole = len(indices) == size and reading.kind != 'member'
                marked = bool(marks.intersection(indices))
                if reading.analysis in self.tags:
                    # Preserve a contextual POS (usually n) even without a
                    # citation form. It cannot complete lexical coverage.
                    route = 'tag'
                elif link.match == 'conflict':
                    conflicts.update(indices)
                    route = 'variant' if reading.analysis in self.variants else 'conflict'
                else:
                    covered.update(indices)
                    if len(indices) > 1 and len(indices) == stop-first:
                        phrases.add((first, stop))
                    route = 'context'
                hits.append(Match(reading.analysis, route, 'whole' if whole else 'part',
                                  first, stop, marked))

        # Dictionary evidence is about a spelling, not a contextual sense.
        # Avoid using translated/constructed labels as literal Sumerian.
        if not size:
            return field.status, False, hits
        candidates = set()
        ambiguous = set()
        # Exact dictionary phrases may supplement a series of independent
        # word annotations. Never bridge gaps, restoration losses or lines.
        for i, (line, token, _, _) in enumerate(field.pieces):
            words = []
            for j in range(i, min(size, i+self.forms.longest)):
                row, col, a, b = field.pieces[j]
                if (row, col) != (line, token+j-i) or (row, col) in self.deleted:
                    break
                if j > i and (a or field.pieces[j-1][3] != len(self.tokens[row, col-1])):
                    break
                spelling = self.tokens[row, col][a:b]
                if not readable(spelling):
                    break
                words.append(key(spelling))
                if (j == i and i in covered) or (i, j+1) in phrases:
                    continue
                choices = self.forms.get(' '.join(words))
                if not choices:
                    continue
                indices = range(i, j+1)
                route = 'ambiguous' if len(choices) > 1 else 'dictionary'
                if conflicts.intersection(indices):
                    route = 'conflict'
                # Keep every phrase hit. Summarize coverage using a whole
                # expression or individual components, without inferring
                # a segmentation from potentially overlapping phrases.
                if i == j or len(words) == size:
                    (ambiguous if len(choices) > 1 else candidates).update(indices)
                for analysis in choices:
                    scope = 'whole' if len(words) == size else 'part'
                    hits.append(Match(analysis, route, scope, i, j+1, bool(marks.intersection(indices))))
        if conflicts:
            status = 'conflict'
        elif incomplete & covered:
            status = 'partial'
        elif len(covered) == size:
            status = 'context'
        elif any(h.scope == 'whole' and h.route == 'dictionary' for h in hits):
            status = 'dictionary'
        elif ambiguous:
            status = 'ambiguous'
        elif len(covered | candidates) == size:
            status = 'dictionary' if not covered else 'mixed'
        else:
            status = 'partial' if any(h.route != 'tag' for h in hits) else 'unresolved'
        return status, bool(marks), hits
