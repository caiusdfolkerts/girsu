"""Compact UTF-8 data, source-specific evidence, and shared conventions."""
from __future__ import annotations

from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parent
PID = re.compile(r'P[0-9]{6,}\Z')
CONFIDENCE = ('confirmed', 'asserted', 'candidate', 'unresolved')

# These edited tables are read directly while building the offline index.
# Other acquisition tables are reflected in the evidence files.
LOOKUP_TABLES = ("acquire/reference_works.tsv", "acquire/edition_nsgu_works.tsv",
                 "acquire/work_pages.tsv", "acquire/work_scans.tsv", "acquire/reported_works.tsv")


def encode(item):
    return json.dumps(item, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(',', ':')).encode('utf-8') + b'\n'


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path, 'rb') as stream:
        for line in stream:
            yield json.loads(line)


def write(path, items):
    """Replace only after the generator succeeds. No timestamp or host path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + '.part')
    count = 0
    with partial.open('wb') as raw:
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0, compresslevel=6) as out:
            for item in items:
                out.write(encode(item))
                count += 1
    partial.replace(path)
    return count


def compact(obj):
    """Omit missing fields, keeping numeric zero and source-supplied negatives."""
    return {k: v for k, v in obj.items() if v is not None and v != '' and v != [] and v != {}}


def p_number(n):
    if not str(n).isascii() or not str(n).isdecimal() or int(n) == 0:
        raise ValueError(f'Bad artifact ID {n!r}')
    return f'P{int(n):06d}'


def literal(s):
    return ' '.join(unicodedata.normalize('NFKC', s).casefold().split())


def normalize(s):
    """Recall key for identifiers, never used to assert equivalence.

    Accept AO27506, AO 027506 and AO-27506. Keep order, letter suffixes,
    decimals, plus signs and question marks distinguishable in the evidence.
    """
    s = literal(s)
    tokens = re.findall(r'[0-9]+|[^\W\d_]+|[+?]', s, re.UNICODE)
    return ' '.join((t.lstrip('0') or '0') if t.isascii() and t.isdigit() else t for t in tokens)


def status_of(row, item=None):
    """A child assertion cannot improve an uncertain parent association."""
    parent = row.get('status', 'asserted')
    child = (item or {}).get('status', parent)
    return max(parent, child, key=CONFIDENCE.index)


def line_translations(text):
    """Count marked ATF rows by language, separating explicit placeholders.

    An editor can leave a #tr line in place even for an untranslated passage.
    Punctuation, gaps and bare runs of x alone do not supply a translation.
    Never export the underlying text.
    """
    markers = Counter()
    gaps = Counter()
    for language, value in re.findall(r"^#tr\.([\w-]+):[ \t]*(\S[^\r\n]*)", text, re.M):
        markers[language] += 1
        if re.fullmatch(r"[xX….,;:?!\[\]()\- \t]+", value):
            gaps[language] += 1
    return compact(dict(translations=dict(markers), translation_placeholders=dict(gaps)))


def translated_markers(profile):
    """Retain the raw counts on the ATF profile. Links report usable passages."""
    placeholders = profile.get("translation_placeholders", {})
    return {lang: n - placeholders.get(lang, 0) for lang, n in profile.get("translations", {}).items()
            if n > placeholders.get(lang, 0)}


def gaps_only(value):
    """Unreadable signs and breaks only. Uppercase X can be a sign."""
    return bool(re.fullmatch(r"[x. \[\]…-]+", value))


def atf_profile(text):
    """Ordered ATF entries only. Retain line numbers, damage signs, case and order."""
    numbered = []
    headers = []
    alignments = {}
    translation_lines = 0
    for line in text.splitlines():
        content = ' '.join(line.split())
        if not content:
            continue
        if content.startswith('&'):
            headers.append(content[1:].split('=', 1)[0].strip())
        elif content.startswith('>>'):
            match = re.match(r'^>>(Q[0-9]{6})\b', content)
            if match:
                key = match[1]
                alignments[key] = alignments.get(key, 0) + 1
        elif content.startswith(('#tr.', '#translation:')):
            translation_lines += 1
        elif content[0] not in ('#', '@', '$', '<', '>') and re.match(r'\S+\.\s+\S', content):
            numbered.append(content)
    return compact(dict(
        headers=headers, numbered_lines=len(numbered),
        placeholders_only=True if numbered and all(gaps_only(s.split(' ', 1)[1]) for s in numbered) else None,
        numbered_sha256=(hashlib.sha256('\n'.join(numbered).encode()).hexdigest() if numbered else None),
        translation_markers=translation_lines or None, aligned_composites=alignments,
    ))
