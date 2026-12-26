"""Look up sign correspondences for inspection, never for contextual promotion."""
from collections import defaultdict
import json
import re
from zipfile import ZipFile

from .align import key


CDLI_UR3 = "https://cdli.earth/articles/cdln/2011-4"


def sign_index(path):
    with ZipFile(path) as archive:
        data = json.loads(archive.read("ogsl/ogsl-sl.json"))
    values = defaultdict(set)
    for name, sign in data.pop("signs").items():
        # A logographic name (e.g. SZIM) is case-sensitive. It can be
        # compared with an OGSL value without treating them as one word.
        values[key(name)].add(name)
        for value in sign.get("values", ()):
            values[key(value)].add(name)
    data.pop('index', None)
    if data['project'] != 'ogsl':
        raise ValueError('Unexpected sign list')
    return {v: next(iter(names)) for v, names in values.items() if len(names) == 1}, data


def correspondence(signs, local, other):
    """Require the same delimiters and unique published sign for each changed value.

    Englund, CDLN 2011/4, specifically documents CDLI Ur III saga for SIG₅
    in place of sag₁₀. Apply that exception in this direction only, and
    require agreement of the two published OGSL sign lookups as well.
    """
    a, b = (re.split(r'([-{}])', key(w)) for w in (local, other))
    if len(a) != len(b):
        return ()
    result = []
    for x, y in zip(a, b):
        if x != y:
            name = 'sig5' if (x, y) == ('saga', 'sag10') else x
            if name not in signs or signs[name] != signs.get(y):
                return ()
            result.append((x, y, signs[name]))
    return tuple(result)
