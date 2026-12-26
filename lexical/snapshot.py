"""Read verified current records in partition order, keeping the three bindings distinct."""
import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from girsu import Graph, digest, RESEARCH_POLICY_FINGERPRINT


def checksum(path: Path) -> str:
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inputs(root: Path, *, verify=False) -> dict:
    """Bind the index to actual source inputs, independent of packaging or README edits."""
    manifest = json.loads((root / 'MANIFEST.json').read_bytes())
    files = {f['path']: f for f in manifest['files']}
    hashes = {}
    for dataset in ('records', 'default_records', 'originals'):
        index = f'data/{dataset}/index.json'
        if ((root / index).stat().st_size != files[index]['bytes']
                or checksum(root / index) != files[index]['sha256']):
            raise ValueError(f'Stale index: {index}')
        hashes[index] = files[index]['sha256']
        for part in json.loads((root / index).read_bytes())['files']:
            path = part['path']
            if not path.startswith('data/' + dataset + '/') or '..' in Path(path).parts:
                raise ValueError(f'Unexpected partition: {path}')
            if (part['sha256'] != files[path]['sha256'] or part['bytes'] != files[path]['bytes']
                    or (verify and ((root/path).stat().st_size != part['bytes']
                                    or checksum(root / path) != part['sha256']))):
                raise ValueError(f'Stale partition: {path}')
            hashes[path] = part['sha256']
    return {'policy': RESEARCH_POLICY_FINGERPRINT, 'files': hashes}


@dataclass(slots=True)
class Document:
    source: str
    version: str
    original: str
    default_hash: str
    witness: str
    canonical: dict
    default: dict


def _physical_rows(root, dataset):
    """Reconstruct the random-access map while reading each partition once."""
    graph = Graph(root)
    index = graph._index(dataset)
    positions = {}
    for i, part in enumerate(index['files']):
        rows = graph._part(part['path'], part['sha256'])
        if part.get('rows', len(rows)) != len(rows):
            raise ValueError(f'Bad row count in {part["path"]}')
        for j, row in enumerate(rows):
            positions.setdefault(row['source_id'], []).append([i, j])
            yield row
    if positions != index['sources']:
        raise ValueError(f'Bad source offsets in {dataset}')


def _defaults(root):
    """Use the reader's verified default stream in canonical source order."""
    graph = Graph(root)
    sources = graph._index('default_records')['sources']
    if (sources.keys() != graph._index('records')['sources'].keys()
            or any(p < 0 or r < 0 for positions in sources.values() for p, r in positions)):
        raise ValueError('Bad source offsets in default_records')
    try:
        for _, row in graph._iter_default_rows():
            yield row
    except IndexError as exc:
        raise ValueError('Bad source offsets in default_records') from exc


def documents(root: Path):
    # Separate readers keep each stream's partition cache warm. Default and
    # canonical partitions have different boundaries, and witnesses have
    # several versions per ID. Never join these streams by row number.
    witnesses = {}
    for row in _physical_rows(root, 'originals'):
        raw = base64.b64decode(row['original_bytes_b64'], validate=True)
        if hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError(f"Bad witness: {row['source_id']}")
        witnesses[row['source_id'], row['sha256']] = raw
    seen = set()
    for expected, row in zip(_physical_rows(root, 'records'), _defaults(root), strict=True):
        sid = expected['source_id']
        if sid in seen or any(row[k] != expected[k] for k in (
                'source_id', 'version_hash', 'current', 'original_hash')):
            raise ValueError(f'Invalid record binding: {sid}')
        seen.add(sid)
        if not row['current']:
            continue
        encoded = expected['record_json'].encode()
        canonical = json.loads(encoded)
        raw = witnesses[sid, row['original_hash']]
        if (hashlib.sha256(encoded).hexdigest() != row['version_hash'] or
                digest(canonical) != row['record_canonical_json_sha256']):
            raise ValueError(f'Bad canonical version: {sid}')
        for record in (canonical, row['record']):
            doc = record['document']
            if (doc['source_id'] != sid or doc['source_version']['sha256'] != row['original_hash']
                    or doc['source_version']['bytes'] != len(raw)):
                raise ValueError(f'Bad source binding: {sid}')
        yield Document(sid, row['version_hash'], row['original_hash'], row['default_record_sha256'],
                       raw.decode('utf-8'), canonical, row['record'])
