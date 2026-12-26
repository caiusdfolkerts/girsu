"""Compare dedicated Ur III HTML glossaries with release-local JSON headwords."""

import argparse
import json
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree

from lexical.build import read_only
from lexical.snapshot import checksum

CLASSES = {
    'people': ('PN', 'RN', 'LN'),
    'places': ('AN', 'FN', 'GN', 'SN', 'QN'),
    'waters': ('WN',),
    'temple': ('TN',),
    'divine': ('DN',),
}


def compare(db, path):
    group = path.stem.removeprefix('qpn-x-')
    prefix = f'epsd2/admin/ur3/qpn-x-{group}/'
    tags = CLASSES[group]
    snapshot = {
        name: local_id
        for name, local_id, pos in db.execute(
            "SELECT headword,source_id,pos FROM lex_entry WHERE namespace='qpn'"
        )
        if pos in tags
    }
    web = {}
    version = None
    for _, node in ElementTree.iterparse(path):
        if node.tag.endswith('}h2') and (node.text or '').startswith('Version of'):
            version = node.text
        if node.get('class') == 'body':
            name = node.attrib['name']
            if not name.startswith(prefix):
                raise ValueError(f'Unexpected glossary entry {name}')
            web[name[len(prefix) :]] = node.attrib['{http://www.w3.org/XML/1998/namespace}id']
        node.clear()
    if not web:
        raise ValueError(f'Empty glossary {path}')
    shared = snapshot.keys() & web.keys()
    return dict(
        group=group,
        version=version,
        sha256=checksum(path),
        html=len(web),
        export=len(snapshot),
        shared=len(shared),
        same_id=sum(web[h] == snapshot[h] for h in shared),
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexical', type=Path, default=Path('girsu-lexical.sqlite3'))
    parser.add_argument('paths', nargs='+', type=Path)
    args = parser.parse_args()
    with closing(read_only(args.lexical)) as db:
        print(json.dumps([compare(db, path) for path in args.paths], indent=2))
