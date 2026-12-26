"""Source-local lexical targets from one Girsu record, without interpretation.

Supply either the inner default record or the canonical record and the tokens
of its SHA-bound witness. Bind results to the source, version and view outside
this module. Never treat alternatives, reasoning or search forms as witnesses.
"""
from collections.abc import Iterator
from dataclasses import dataclass
import re
from typing import NamedTuple
from urllib.parse import quote, unquote


Tokens = dict[tuple[int, int], str]
Piece = tuple[int, int, int, int]  # physical line, token, character start, end
_PREFIX = re.compile(r"^[ \t]*([0-9]+[A-Za-z'′?]*)\.[ \t]*")
_WORD = re.compile(r"[^ \t]+")


class Line(NamedTuple):
    number: int
    label: str | None
    tokens: tuple[str, ...]
    raw: str


def lines(text: str) -> Iterator[Line]:
    """CORE_REFERENCE_CONVENTIONS_V1 § evidence anchors, including directives."""
    for n, raw in enumerate(text.replace('\r\n', '\n').removesuffix('\n').split('\n'), 1):
        m = _PREFIX.match(raw)
        words = _WORD.findall(raw, m.end() if m else 0)
        yield Line(n, m[1] if m else None, tuple(words), raw)


def tokenize(text: str) -> Tokens:
    return {(line.number, i): word for line in lines(text) for i, word in enumerate(line.tokens)}


@dataclass(frozen=True, slots=True)
class Field:
    """One explicit field with its nearest ID-bearing owner and cited anchors.

    'exact' reproduces dedicated evidence. 'localized' is a unique literal
    sequence inside the cited context. Only these statuses supply pieces.
    'ambiguous' means multiple locations, 'nonliteral' no verified location,
    'missing' an explicit null, 'code_only' a classification or ordinal with
    no independently designated phrase. These are localization outcomes only.

    Kinds item, attribute.<key>, mention, action, participant, place_link,
    date_link, purpose_link, relation_label, relation_value, relation,
    purpose, month_name, year_formula, occurrence, unit, native_component,
    native_standard distinguish uses of the same words. Code gives the
    owner's classification, never an inferred lexical meaning. For a native
    component the value is the unit key at the pointer, not its coefficient.
    """

    pointer: str
    object_id: str
    kind: str
    code: str | None
    value: str | None
    text: str | None
    refs: tuple[str, ...]
    pieces: tuple[Piece, ...]
    status: str
    search_form: str | None = None
    state: str | None = None
    value_code: str | None = None


def _span(span: dict, tokens: Tokens) -> tuple[Piece, ...]:
    line, lo, hi = span['line'], span['token_start'], span['token_end']
    if not (line >= 1 and 0 <= lo < hi and (line, hi - 1) in tokens):
        raise ValueError(f'Invalid witness span {span}')
    if 'character_start' in span or 'character_end' in span:
        a, b = span.get('character_start'), span.get('character_end')
        length = len(tokens[line, lo])
        if (hi != lo + 1 or a is None or b is None or
                not 0 <= a < b <= length or b - a == length):
            raise ValueError(f'Invalid witness substring {span}')
        return ((line, lo, a, b),)
    return tuple((line, i, 0, len(tokens[line, i])) for i in range(lo, hi))


def _locate(text: str, spans: list[tuple[Piece, ...]], tokens: Tokens,
            mode: str) -> tuple[str, tuple[Piece, ...]]:
    def read(piece: Piece) -> str:
        line, i, a, b = piece
        return tokens[line, i][a:b]

    pieces = tuple(p for span in spans for p in span)
    if mode in ('literal', 'designation', 'attribute'):
        # Mentions preserve span boundaries, generated atf: IDs use spaces.
        sep = '\n' if mode == 'literal' else ' '
        witness = sep.join(' '.join(map(read, span)) for span in spans)
        if witness == text and pieces:
            return 'exact', pieces
        # Attributes may cite the encompassing item. A unique verbatim
        # subsequence is weaker evidence than a dedicated designation.
        if mode != 'attribute':
            return 'nonliteral', ()

    # Shared context can contain a bearer, amount, endpoints or other clauses.
    # Require whole selected tokens. Never bridge uncited words, use a sign
    # substring, or pick among repeated occurrences by array order.
    words = re.findall(r'[^ \t\n\r]+', text)
    if not words:
        return 'nonliteral', ()
    hits = set()
    if mode == 'context' and '\n' in text:
        # CORE §3.7 uses LF between cited spans. This explicitly permits
        # gaps, but only for complete spans in nonoverlapping source order.
        parts = text.split('\n')
        cited = [' '.join(map(read, span)) for span in spans]
        for i in range(len(spans) - len(parts) + 1):
            if cited[i:i + len(parts)] == parts:
                run = tuple(p for span in spans[i:i + len(parts)] for p in span)
                if all(a[:2] < b[:2] for a, b in zip(run, run[1:])):
                    hits.add(run)

    selected = set(pieces)
    for first in selected:
        if read(first) != words[0]:
            continue
        line, i, _, _ = first
        seq = [first]
        for word in words[1:]:
            if seq[-1][3] != len(tokens[line, i]):
                break
            i += 1
            if mode == 'context' and (line, i) not in tokens:
                # Require the next word. An isolated @reverse marks the
                # turn of the same tablet. Never skip a seal, note or gap.
                line, i = line + 1, 0
                if tokens.get((line, 0)) == '@reverse' and (line, 1) not in tokens:
                    line += 1
            piece = (line, i, 0, len(word))
            if piece not in selected or read(piece) != word:
                break
            seq.append(piece)
        else:
            hits.add(tuple(seq))
    if len(hits) > 1:
        return 'ambiguous', ()
    return ('localized', hits.pop()) if hits else ('nonliteral', ())


def extract(record: dict, tokens: Tokens) -> Iterator[Field]:
    """Emit fields by schema path, including unlocalized and held-null values."""
    doc = record['document']
    anchors = {ev['id']: tuple(_span(s, tokens) for s in ev['spans'])
               for ev in doc['evidence']}

    def field(path, owner, kind, code, value, evidence, mode='context'):
        refs = tuple(evidence or ())
        spans = [s for ref in refs for s in anchors[ref]]
        pieces = ()
        text = None
        if value is None:
            status = 'missing'
        elif mode == 'code':
            status = 'code_only'
        else:
            text = value
            if mode in ('designation', 'attribute', 'native_context'):
                text = unquote(value.removeprefix('atf:'), errors='strict')
                if 'atf:' + quote(text, safe='') != value:
                    raise ValueError(f'Invalid native term at {path}: {value!r}')
            status, pieces = _locate(text, spans, tokens, mode)
        # These Girsu facets qualify the field but supply no lexical evidence.
        return Field(path, owner['id'], kind, code, value, text, refs, pieces, status,
                     owner.get('search_form') if kind == 'mention' else None,
                     owner.get('state') if kind == 'action' else None,
                     (owner.get('value') or {}).get('code') if kind.startswith('relation_') else None)

    def ordinal(owner, path, kind, code, obj):
        if obj is None:
            return field(path, owner, kind, code, None, ())
        value = obj['value']
        mode = 'attribute' if (value or '').startswith('atf:') else 'code'
        return field(path + '/value', owner, kind, code, value, obj['evidence'], mode)

    def predicate(owner, path, kind, key):
        code = owner[key]
        if 'native_label' in owner:
            return field(path + '/native_label', owner, kind, code,
                         owner['native_label'], owner['evidence'])
        return field(path + '/' + key, owner, kind, code, code, owner['evidence'], 'code')

    for i, obj in enumerate(record['mentions']):
        yield field(f'/mentions/{i}/literal', obj, 'mention', obj['kind'],
                    obj['literal'], obj['evidence'], 'literal')

    for i, obj in enumerate(doc['purposes']):
        yield field(f'/document/purposes/{i}/native_term', obj, 'purpose',
                    obj['category'], obj['native_term'], obj['evidence'])

    for i, obj in enumerate(doc['dates']):
        path = f'/document/dates/{i}'
        for key in ('month_name', 'year_formula'):
            if key in obj:
                yield field(path + '/' + key, obj, key, obj['kind'], obj[key], obj['evidence'])
        if 'occurrence' in obj:
            yield ordinal(obj, path + '/occurrence', 'occurrence', obj['kind'], obj['occurrence'])

    for i, rel in enumerate(record['relations']):
        path = f'/relations/{i}'
        if 'native_label' in rel:
            yield predicate(rel, path, 'relation_label', 'type')
        if 'value' in rel:
            value = rel['value']
            suffix = '/value/native_term' if value else '/value'
            yield field(path + suffix, rel, 'relation_value', rel['type'],
                        value and value['native_term'], rel['evidence'])
        elif 'native_label' not in rel:
            yield predicate(rel, path, 'relation', 'type')

    for i, entry in enumerate(record['entries']):
        path = f'/entries/{i}'
        if entry.get('action'):
            yield predicate(entry['action'], path + '/action', 'action', 'type')
        if 'occurrence' in entry:
            yield ordinal(entry, path + '/occurrence', 'occurrence', entry['kind'], entry['occurrence'])
        for key, kind in (('participants', 'participant'), ('places', 'place_link'),
                          ('dates', 'date_link'), ('purposes', 'purpose_link')):
            for j, link in enumerate(entry.get(key) or []):
                yield predicate(link, f'{path}/{key}/{j}', kind, 'role')

        for j, item in enumerate(entry.get('items') or []):
            base = f'{path}/items/{j}'
            yield field(base + '/native_term_id', item, 'item', item['type_id'],
                        item['native_term_id'], item['designation'], 'designation')
            for key, attr in sorted((item.get('attributes') or {}).items()):
                yield ordinal(item, f'{base}/attributes/{key}', 'attribute.' + key,
                              item['type_id'], attr)

        for j, m in enumerate(entry.get('measurements') or []):
            base = f'{path}/measurements/{j}'
            for k, term in enumerate((m.get('expression') or {}).get('terms') or []):
                unit = term['unit']
                mode = 'code'
                if (unit or '').startswith('atf:'):
                    mode = 'designation' if term.get('unit_evidence') else 'native_context'
                yield field(f'{base}/expression/terms/{k}/unit', term, 'unit',
                            m['function'], unit, term.get('unit_evidence') or term['evidence'], mode)
            adopted = m.get('adopted') or {}
            for suffix, q in (('', adopted), ('/numerator', adopted.get('numerator')),
                              ('/denominator', adopted.get('denominator'))):
                if not q:
                    continue
                qpath = base + '/adopted' + suffix
                standard = q.get('native_standard')
                if standard:
                    yield field(qpath + '/native_standard/native_term_id', m,
                                'native_standard', q['dimension'], standard['native_term_id'],
                                standard['evidence'], 'designation')
                for unit in sorted(q.get('components') or {}):
                    if unit.startswith('atf:'):
                        refs = (q.get('unit_evidence') or {}).get(unit)
                        yield field(qpath + '/components/' + unit, m, 'native_component',
                                    q['dimension'], unit, refs, 'designation')
