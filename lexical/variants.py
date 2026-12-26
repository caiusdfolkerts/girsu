"""Look up sign correspondences for inspection, never for contextual promotion."""
from collections import defaultdict
import json
import re
from zipfile import ZipFile

from .align import key


def sign_index(path):
    with ZipFile(path) as archive:
        data = json.loads(archive.read("ogsl/ogsl-sl.json"))
    values = defaultdict(set)
    for name, sign in data.pop("signs").items():
        for value in sign.get("values", ()):
            values[key(value)].add(name)
    data.pop('index', None)
    if data['project'] != 'ogsl':
        raise ValueError('Unexpected sign list')
    return {v: next(iter(names)) for v, names in values.items() if len(names) == 1}, data


def correspondence(signs, local, other):
    """Require the same delimiters and unique published sign for each changed value."""
    a, b = (re.split(r'([-{}])', key(w)) for w in (local, other))
    if len(a) != len(b):
        return ()
    result = []
    for x, y in zip(a, b):
        if x != y:
            if x not in signs or signs[x] != signs.get(y):
                return ()
            result.append((x, y, signs[x]))
    return tuple(result)
