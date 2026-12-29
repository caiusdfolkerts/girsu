#!/usr/bin/env python3
"""Read-only, standard-library access to the Girsu source graph.

No database, network, builder, identity closure or old workspace is required.
Default accessors share one source-preferred reading. Explicit evidence accessors
retain byte-exact originals and historical graphs; no global identity is inferred.
"""
import argparse
import base64
import copy
from collections import OrderedDict
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sys

SOURCE_DATASETS = frozenset(('records', 'sources', 'originals', 'catalogue', 'availability', 'aliases', 'admission', 'default_records', 'history', 'reviews'))
GRAPH_DATASETS = frozenset(('connected', 'shared_hubs', 'shared_incidences', 'accounting_accounts',
    'accounting_linear_systems', 'accounting_conclusions', 'temporal', 'alternatives',
    'alternative_connections', 'count_bounds', 'documentary_bridges', 'cross_record_citations', 'unresolved_documentary_citations'))


def manifest_paths(root: Path) -> list[str]:
    """Return the release inventory, independent of Git and local cache files."""
    root = Path(root)
    paths = []

    def collect(path):
        if path.name in ('__pycache__', '.DS_Store') or path.suffix in ('.pyc', '.pyo', '.pyd'):
            return
        if path.is_symlink():
            raise ValueError(f'Symlink in release inventory: {path}')
        if path.is_dir():
            for child in path.iterdir():
                collect(child)
        elif path.is_file():
            paths.append(path.relative_to(root).as_posix())
        else:
            raise ValueError(f'Unsupported release entry: {path}')

    for path in root.iterdir():
        if (path.name in ('data', 'docs', 'prompts', 'tests', 'maintenance', '.gitattributes',
                          '.gitignore', 'requirements.txt')
                or path.suffix in ('.py', '.md')):
            collect(path)
    return sorted(paths)


def _is_sha256(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _json(raw):
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f'Duplicate JSON key: {key}')
            obj[key] = value
        return obj

    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique)


def resolve_pointer(value, pointer):
    """Resolve an RFC6901 JSON pointer; do not evaluate code or a filesystem path."""
    if pointer == '':
        return value
    if not isinstance(pointer, str) or not pointer.startswith('/'):
        raise ValueError('JSON pointer must be empty or begin with /')
    for piece in pointer[1:].split('/'):
        if re.search(r'~(?![01])', piece):
            raise ValueError('Invalid JSON pointer escape')
        piece = piece.replace('~1', '/').replace('~0', '~')
        if isinstance(value, list):
            if not re.fullmatch(r'0|[1-9][0-9]*', piece):
                raise ValueError('Invalid JSON array index')
            value = value[int(piece)]
        elif isinstance(value, dict):
            value = value[piece]
        else:
            raise KeyError(pointer)
    return value


def _value_or_held(record, pointer):
    """Distinguish a field that is null from one beneath a held subtree."""
    try:
        return resolve_pointer(record, pointer), None
    except (KeyError, IndexError):
        parts = pointer.split('/')[1:]
        for end in range(1, len(parts)):
            prefix = '/' + '/'.join(parts[:end])
            if resolve_pointer(record, prefix) is None:
                return None, prefix
        raise


class Graph:
    def __init__(self, root=None):
        self.root = Path(root or Path(__file__).parent).resolve()
        self._indexes = {}
        self._index_paths = {}
        self._positions = {}
        self._stamps = {}
        self._validated_parts = set()
        self._parts = OrderedDict()
        self._file_manifest = None

    @property
    def manifest_digest(self):
        """SHA-256 of the exact root manifest pinned by this reader."""
        self._manifest()
        return self._release

    def _path(self, relative):
        if (not isinstance(relative, str) or not relative or ':' in relative
                or '\\' in relative or '\0' in relative
                or any(piece in ('', '.', '..') for piece in relative.split('/'))):
            raise ValueError(f'Invalid release path: {relative!r}')
        path = self.root
        for piece in relative.split('/'):
            path = path / piece
            if path.is_symlink():
                raise ValueError(f'Symlink in release path: {relative}')
        return path

    def _stamp(self, relative):
        path = self._path(relative)
        if not path.is_file():
            raise ValueError(f'Missing release file: {relative}')
        state = path.stat()
        return state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns

    def _manifest(self):
        relative = 'MANIFEST.json'
        stamp = self._stamp(relative)
        if self._file_manifest is not None:
            if stamp != self._stamps[relative]:
                if hashlib.sha256(self._path(relative).read_bytes()).hexdigest() != self._release:
                    raise ValueError('Manifest changed during use. Open a new Graph.')
                self._stamps[relative] = stamp
            return self._file_manifest
        raw = self._path(relative).read_bytes()
        manifest = _json(raw)
        if not isinstance(manifest, dict) or manifest.get('format') != 'girsu-repository-manifest.v2':
            raise ValueError('Unsupported repository manifest')
        if manifest.get('default_policy_fingerprint') != RESEARCH_POLICY_FINGERPRINT:
            raise ValueError('Manifest belongs to another release policy build')
        if not _is_sha256(manifest.get('source_database_sha256')) or not re.fullmatch(
                r'[0-9a-f]{40}', str(manifest.get('source_release_commit'))):
            raise ValueError('Invalid source provenance in manifest')
        entries = manifest.get('files')
        if not isinstance(entries, list) or not entries:
            raise ValueError('Empty or invalid release inventory')
        files = {}
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get('path'), str):
                raise ValueError('Invalid manifest entry')
            name = entry['path']
            if (name in files or name == relative or not _is_sha256(entry.get('sha256'))
                    or type(entry.get('bytes')) is not int or entry['bytes'] < 0):
                raise ValueError(f'Invalid or duplicate manifest entry: {name}')
            self._path(name)
            files[name] = entry
        sizes = [item['bytes'] for item in entries]
        if (manifest.get('total_bytes_excluding_manifest') != sum(sizes)
                or manifest.get('max_file_bytes') != max(sizes)):
            raise ValueError('Manifest size summary mismatch')
        self._provenance = {key: manifest[key] for key in ('source_database_sha256', 'source_release_commit')}
        self._release = hashlib.sha256(raw).hexdigest()
        self._stamps[relative] = stamp
        self._file_manifest = files
        return files

    def _file(self, relative, nested=None):
        info = self._manifest().get(relative)
        if info is None:
            raise ValueError('File absent from published manifest: ' + relative)
        if nested is not None and (nested.get('sha256') != info['sha256']
                                   or nested.get('bytes') != info['bytes']):
            raise ValueError('Nested manifest mismatch: ' + relative)
        return info

    def _read(self, relative, nested=None):
        """Hash the same bytes that will be parsed, without reopening the file."""
        info = self._file(relative, nested)
        stamp = self._stamp(relative)
        raw = self._path(relative).read_bytes()
        if len(raw) != info['bytes'] or hashlib.sha256(raw).hexdigest() != info['sha256']:
            raise ValueError('Manifest mismatch: ' + relative)
        self._stamps[relative] = stamp
        return raw

    def _check_cached(self, relative):
        if self._stamp(relative) != self._stamps[relative]:
            # A filesystem may update metadata after a successful read.
            # Reuse the cached decoding only for byte-identical content.
            self._read(relative)

    def verify(self):
        """Check release inventory and every file against the pinned manifest."""
        files = self._manifest()
        paths = set(manifest_paths(self.root))
        if paths != files.keys():
            raise ValueError(f'Manifest inventory mismatch: {sorted(paths.symmetric_difference(files))}')
        for name, item in files.items():
            path = self._path(name)
            with path.open('rb') as stream:
                size = os.fstat(stream.fileno()).st_size
                checksum = hashlib.file_digest(stream, 'sha256').hexdigest()
            if size != item['bytes'] or checksum != item['sha256']:
                raise ValueError('Manifest mismatch: ' + name)
        for name in ('data/SOURCE_CERTIFICATE.json', 'data/graph/certificate.json'):
            if name in files:
                certificate = _json(self._read(name))
                keys = self._provenance.keys() if name.startswith('data/SOURCE') else ('source_database_sha256',)
                if any(certificate.get(key) != self._provenance[key] for key in keys):
                    raise ValueError('Certificate provenance mismatch: ' + name)
        for dataset in sorted(SOURCE_DATASETS):
            if f'data/{dataset}/index.json' in files:
                self._index(dataset)
        for dataset in sorted(GRAPH_DATASETS):
            if f'data/graph/{dataset}/manifest.json' in files:
                self._index(dataset)
        return {'files_verified': len(files), 'status': 'passed'}

    @staticmethod
    def _binding(row):
        binding = row.get('binding', row.get('context', {}))
        target = row.get('target', row.get('key', {}))
        return (row.get('source_id', binding.get('source_id')),
                row.get('version_hash', row.get('record_hash', row.get('record_version',
                    binding.get('version_hash', binding.get('record_hash', target.get('version_hash')))))))

    def _index(self, dataset):
        if not isinstance(dataset, str) or dataset not in SOURCE_DATASETS | GRAPH_DATASETS:
            raise ValueError('Dataset is not allowlisted')
        self._manifest()
        if dataset in self._indexes:
            for name in self._index_paths[dataset]:
                self._check_cached(name)
            return self._indexes[dataset]
        if dataset in SOURCE_DATASETS:
            name = f'data/{dataset}/index.json'
            idx = _json(self._read(name))
            self._source_index(dataset, idx)
            paths = [name]
        else:
            prefix = f'data/graph/{dataset}/'
            name = prefix + 'manifest.json'
            manifest = _json(self._read(name))
            if (manifest.get('format') != 'girsu-jsonl-partitions-v1'
                    or manifest.get('dataset') != dataset):
                raise ValueError('Graph manifest dataset mismatch: ' + dataset)
            info = manifest['index']
            if info['path'] != 'index.json.gz':
                raise ValueError('Unexpected graph index path: ' + dataset)
            path = prefix + info['path']
            rows = _json(gzip.decompress(self._read(path, info)))
            parts = self._partitions(prefix, manifest['parts'], manifest['rows'], graph=True)
            if not isinstance(rows, list) or len(rows) != manifest['rows']:
                raise ValueError('Graph index row count mismatch: ' + dataset)
            offset = 0
            for part in manifest['parts']:
                for line in range(part['rows']):
                    entry = rows[offset]
                    if (entry.get('part') != part['path'] or type(entry.get('line')) is not int
                            or entry['line'] != line or type(entry.get('original_line')) is not int
                            or entry['original_line'] != offset):
                        raise ValueError('Graph index position mismatch: ' + dataset)
                    offset += 1
            idx = {'rows': rows, 'manifest': manifest, 'parts': parts}
            paths = [name, path]
        self._index_paths[dataset] = paths
        self._indexes[dataset] = idx
        return idx

    def _partitions(self, prefix, parts, count, graph=False):
        if not isinstance(parts, list) or type(count) is not int or count < 0:
            raise ValueError('Invalid partition list: ' + prefix)
        sizes = []
        by_name = {}
        for number, part in enumerate(parts):
            name = f'part-{number:05}.jsonl.gz'
            path = prefix + name
            if (part.get('path') != (name if graph else path)
                    or type(part.get('rows')) is not int or part['rows'] < 1):
                raise ValueError('Invalid partition binding: ' + path)
            self._file(path, part)
            sizes.append(part['rows'])
            by_name[name] = part
        if sum(sizes) != count:
            raise ValueError('Partition row count mismatch: ' + prefix)
        return by_name

    def _source_index(self, dataset, idx):
        if dataset == 'default_records':
            if idx.get('policy_fingerprint') != RESEARCH_POLICY_FINGERPRINT:
                raise ValueError('Default records belong to another release policy build')
            if idx.get('schema') != 'ur.default_record_index.v1':
                raise ValueError('Unsupported default index')
            if (any(type(idx.get(key)) is not int or idx[key] < 0 for key in ('current_rows', 'archival_rows'))
                    or idx['current_rows'] + idx['archival_rows'] != idx['rows']):
                raise ValueError('Invalid default population counts')
        elif idx.get('format') != 'girsu.partition-index.v1':
            raise ValueError('Unsupported source index: ' + dataset)
        files = idx['files']
        self._partitions(f'data/{dataset}/', files, idx['rows'])
        positions = [dict() for _ in files]
        for sid, locations in idx['sources'].items():
            if not sid or not isinstance(locations, list) or not locations:
                raise ValueError('Invalid source index binding: ' + dataset)
            if dataset in ('records', 'default_records') and len(locations) != 1:
                raise ValueError('Nonunique selected source: ' + sid)
            for part, line in locations:
                if (type(part) is not int or type(line) is not int or not 0 <= part < len(files)
                        or not 0 <= line < files[part]['rows'] or line in positions[part]):
                    raise ValueError('Invalid source index position: ' + sid)
                positions[part][line] = sid
        if sum(map(len, positions)) != idx['rows']:
            raise ValueError('Incomplete source index: ' + dataset)
        self._positions[dataset] = positions

    def _part(self, path, expected_hash):
        """Keep a small cache of verified partitions. Never expose these rows directly."""
        key = (path, expected_hash)
        if key in self._parts:
            self._check_cached(path)
            self._parts.move_to_end(key)
            return self._parts[key]
        if self._file(path)['sha256'] != expected_hash:
            raise ValueError('Partition hash mismatch: ' + path)
        raw = self._read(path)
        rows = [_json(line) for line in gzip.decompress(raw).splitlines()]
        if any(not isinstance(row, dict) for row in rows):
            raise ValueError('Invalid partition row: ' + path)
        self._parts[key] = rows
        while len(self._parts) > 3:
            self._parts.popitem(last=False)
        return rows

    def _source_part(self, dataset, idx, number):
        part = idx['files'][number]
        rows = self._part(part['path'], part['sha256'])
        positions = self._positions[dataset][number]
        if part['path'] not in self._validated_parts:
            if len(rows) != len(positions) or any(row.get('source_id') != positions[i]
                                                 for i, row in enumerate(rows)):
                raise ValueError('Source index binding mismatch: ' + part['path'])
            self._validated_parts.add(part['path'])
        return rows

    def _source_rows(self, dataset, idx, source_id):
        if source_id is None:
            for number in range(len(idx['files'])):
                yield from self._source_part(dataset, idx, number)
        else:
            for number, line in idx['sources'].get(source_id, []):
                row = self._source_part(dataset, idx, number)[line]
                if row.get('source_id') != source_id:
                    raise ValueError('Source index binding mismatch')
                yield row

    def _graph_row(self, dataset, idx, entry):
        part = idx['parts'][entry['part']]
        rows = self._part(f"data/graph/{dataset}/{part['path']}", part['sha256'])
        if len(rows) != part['rows']:
            raise ValueError('Graph partition row count mismatch: ' + dataset)
        row = rows[entry['line']]
        source, version = self._binding(row)
        if entry.get('source_id') != source or entry.get('version_hash') != version:
            raise ValueError('Graph index binding mismatch: ' + dataset)
        return row

    def rows(self, dataset, source_id=None, version_hash=None):
        """Stream detached dataset rows. Graph filters address the owner, not a cited target."""
        if source_id is not None and (not isinstance(source_id, str) or not source_id):
            raise ValueError('Expected source ID')
        idx = self._index(dataset)
        if dataset in SOURCE_DATASETS:
            for row in self._source_rows(dataset, idx, source_id):
                if version_hash is None or row.get('version_hash') == version_hash:
                    yield copy.deepcopy(row)
            return
        owner_version = None
        if source_id is not None and dataset in ('accounting_conclusions', 'unresolved_documentary_citations',
                                                  'cross_record_citations', 'documentary_bridges'):
            owner = next(self.rows('records', source_id), None)
            if owner is None:
                return
            owner_version = owner['version_hash']
        for entry in idx['rows']:
            if source_id is not None and owner_version is None and entry.get('source_id') != source_id:
                continue
            if 'version_hash' in entry and (version_hash is not None and entry['version_hash'] != version_hash
                                            or owner_version is not None and entry['version_hash'] != owner_version):
                continue
            row = self._graph_row(dataset, idx, entry)
            version = entry.get('version_hash')
            if dataset == 'cross_record_citations':
                version = row['from'][0]
            elif dataset == 'documentary_bridges':
                version = row['from']['version_hash']
            if ((version_hash is not None and version != version_hash)
                    or (owner_version is not None and version != owner_version)):
                continue
            yield copy.deepcopy(row)

    def resolve_proof(self, proof):
        """Resolve an accounting proof's upstream artifact/hash/one-based line/pointer."""
        mapping = {'accounts.jsonl.gz': 'accounting_accounts', 'accounts.jsonl': 'accounting_accounts',
                   'linear_systems.jsonl.gz': 'accounting_linear_systems',
                   'linear_systems.jsonl': 'accounting_linear_systems'}
        dataset = mapping.get(proof.get('artifact'))
        if dataset is None:
            raise ValueError('Proof artifact is not allowlisted')
        idx = self._index(dataset)
        if not any(s['name'] == 'accounting/' + proof['artifact']
                   and s['sha256'] == proof['artifact_sha256'] for s in idx['manifest']['sources']):
            raise ValueError('Upstream proof artifact hash mismatch')
        line = proof['jsonl_line']
        if type(line) is not int or line < 1:
            raise ValueError('Proof locator requires a positive one-based line')
        if line > len(idx['rows']):
            raise KeyError(line)
        value = self._graph_row(dataset, idx, idx['rows'][line - 1])
        return copy.deepcopy(resolve_pointer(value, proof.get('json_pointer', '')))

    def source(self, source_id):
        """Registry/ledger metadata, not a research reading or acceptance grant."""
        for dataset in ('sources', 'catalogue'):
            row = next(self.rows(dataset, source_id), None)
            if row is not None:
                return row
        raise KeyError(source_id)

    def _selected(self, source_id, current_only=True):
        if not isinstance(source_id, str) or not source_id or type(current_only) is not bool:
            raise ValueError('Expected source ID and boolean current_only')
        idx = self._index('records')
        row = next(self._source_rows('records', idx, source_id), None)
        if row is not None and type(row['current']) is not bool:
            raise ValueError('Invalid selected population flag')
        if row is None or (current_only and not row['current']):
            raise KeyError('No selected current record' if current_only else 'No selected record')
        return row

    def record_envelope(self, source_id, current_only=True):
        return copy.deepcopy(self._selected(source_id, current_only))

    def evidence_record_bytes(self, source_id, current_only=True):
        """Advanced evidence: byte-exact stored record, never preferences."""
        row = self._selected(source_id, current_only)
        raw = row['record_json'].encode('utf-8')
        if hashlib.sha256(raw).hexdigest() != row['version_hash']:
            raise ValueError('Evidence record hash mismatch')
        return raw

    def evidence_record(self, source_id, current_only=True):
        record = _json(self.evidence_record_bytes(source_id, current_only))
        document = record['document']
        if (document['source_id'] != source_id
                or document['source_version']['sha256'] != self._selected(source_id, current_only)['original_hash']):
            raise ValueError('Evidence record source binding mismatch')
        return record

    def original(self, source_id, kind='registered'):
        """Advanced evidence: original source bytes; not a research default."""
        for row in self.rows('originals', source_id):
            if row['kind'] == kind:
                raw = base64.b64decode(row['original_bytes_b64'], validate=True)
                if hashlib.sha256(raw).hexdigest() != row['sha256']:
                    raise ValueError('Original byte hash mismatch')
                return raw
        raise KeyError((source_id, kind))

    evidence_original = original

    def _source_original(self, record):
        """Resolve the exact witness cited by this record, not a newer registration."""
        document = record.get('document', {})
        binding = document.get('source_version', {})
        source_id = document['source_id']
        if not isinstance(source_id, str) or not source_id or binding.get('encoding') != 'utf-8':
            raise ValueError('Invalid source witness binding')
        for row in self.rows('originals', source_id):
            if row.get('sha256') == binding['sha256']:
                raw = base64.b64decode(row['original_bytes_b64'], validate=True)
                if hashlib.sha256(raw).hexdigest() != binding['sha256'] or len(raw) != binding['bytes']:
                    raise ValueError('Record source witness hash/length mismatch')
                return raw
        raise KeyError('Exact record-cited source witness unavailable')

    @staticmethod
    def _set_pointer(record, pointer, value):
        if not isinstance(pointer, str) or not pointer.startswith('/') or re.search(r'~(?![01])', pointer):
            raise ValueError('Invalid assignment JSON pointer')
        parent_pointer, raw_key = pointer.rsplit('/', 1)
        parent = resolve_pointer(record, parent_pointer)
        key = raw_key.replace('~1', '/').replace('~0', '~')
        if isinstance(parent, list):
            if not re.fullmatch(r'0|[1-9][0-9]*', key):
                raise ValueError('Invalid assignment array index')
            parent[int(key)] = copy.deepcopy(value)
        elif isinstance(parent, dict):
            if key not in parent:
                raise KeyError(pointer)
            parent[key] = copy.deepcopy(value)
        else:
            raise ValueError('Assignment parent is not a JSON container')

    @staticmethod
    def _overlaps(a, b):
        return a == b or a.startswith(b + '/') or b.startswith(a + '/')

    @staticmethod
    def _ambiguity_metadata(context, record):
        annotations = context.get('branches', [])
        for annotation in annotations:
            identified = annotation.get('status') != 'source_qualified_not_machine_resolved'
            annotation['is_identified_branch'] = identified
            annotation['annotation_kind'] = 'branch' if identified else 'qualification'
        context['identified_branch_count'] = sum(a['is_identified_branch'] for a in annotations)
        context['qualification_annotation_count'] = len(annotations) - context['identified_branch_count']
        context['has_branches'] = context['identified_branch_count'] > 0
        context['has_ambiguity'] = bool(annotations) or any(q.get('support') in ('ambiguous', 'unresolved') for q in record.get('qualifications', []))
        return context

    def _default_row(self, source_id, current_only=True):
        """Apply the same immutable and population bindings to point and stream reads."""
        envelope = self._selected(source_id, current_only)
        idx = self._index('default_records')
        if idx.get('policy_fingerprint') != RESEARCH_POLICY_FINGERPRINT:
            raise ValueError('Default records belong to another release policy build')
        row = next(self._source_rows('default_records', idx, source_id), None)
        if (row is None or any(row.get(k) != envelope[k] for k in ('version_hash', 'original_hash'))
                or not _is_sha256(row.get('original_hash'))):
            raise ValueError('Default record missing or immutable witness binding mismatch')
        if (type(row.get('current')) is not bool or row['current'] != envelope['current']
                or row.get('research_population') != ('current' if row['current'] else 'explicit_archival')):
            raise ValueError('Default population binding mismatch')
        raw = envelope['record_json'].encode('utf-8')
        if (hashlib.sha256(raw).hexdigest() != envelope['version_hash']
                or not raw.endswith(b'\n')
                or hashlib.sha256(raw[:-1]).hexdigest() != row.get('record_canonical_json_sha256')):
            raise ValueError('Canonical payload hash mismatch')
        record = row['record']
        document = record['document']
        if (row.get('schema') != 'ur.default_record.v1'
                or row.get('layer') != 'source_preferred_research_default'
                or document['source_id'] != source_id
                or document['source_version']['sha256'] != envelope['original_hash']):
            raise ValueError('Default record source binding mismatch')
        if digest(record) != row.get('default_record_sha256'):
            raise ValueError('Default record content hash mismatch')
        return row

    def _default(self, source_id, current_only=True):
        row = copy.deepcopy(self._default_row(source_id, current_only))
        record = row.pop('record')
        row.pop('schema')
        return record, self._ambiguity_metadata(row, record)

    def record(self, source_id, current_only=True):
        """One source-preferred research record; held choices are null."""
        return copy.deepcopy(self._default_row(source_id, current_only)['record'])

    def record_bytes(self, source_id, current_only=True):
        """Serialized research record; original hashes apply only to evidence bytes."""
        return json.dumps(self.record(source_id, current_only), ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')

    def _historical_captions(self, context, evidence):
        """Validate editorial history against the selected canonical fields."""
        if not context['current'] or 'data/sources/index.json' not in self._manifest():
            return []
        sid = context['source_id']
        source = next(self._source_rows('sources', self._index('sources'), sid), None)
        if source is None or source['current_version_hash'] != context['version_hash']:
            raise ValueError(f'Ledger version binding mismatch: {sid}')
        maintenance = source['ledger'].get('maintenance') or {}
        previous = maintenance.get('previous_version_hash')
        captions = []
        for pointer, old, new, rationale in maintenance.get('captions', []):
            if ((previous is not None and not _is_sha256(previous)) or previous == context['version_hash']
                    or not isinstance(pointer, str) or not pointer
                    or resolve_pointer(evidence, pointer) != new or old == new):
                raise ValueError(f'Historical caption binding mismatch: {sid} {pointer}')
            captions.append({'pointer': pointer, 'historical_value': old, 'current_value': new,
                             'previous_version_hash': previous, 'rationale': rationale})
        return captions

    def _research_context(self, source_id, current_only, *, captions=False):
        working, context = self._default(source_id, current_only)
        evidence = self.evidence_record(source_id, current_only)
        ids = {}
        for path, obj in walk(evidence):
            if isinstance(obj, dict) and isinstance(obj.get('id'), str) and '/alternatives/' not in path:
                if obj['id'] in ids:
                    raise ValueError('Duplicate local ID: ' + obj['id'])
                ids[obj['id']] = path
        context['qualifications'] = [
            dict(q, evidence_pointer=f'/qualifications/{i}',
                 resolved_targets=[ids[t['record_id']] + t['field'] for t in q['targets']])
            for i, q in enumerate(working.get('qualifications', []))]
        if captions:
            context['historical_captions'] = self._historical_captions(context, evidence)
        return working, context, evidence

    def _scope(self, context, pointer, *, evidence_only=False):
        def applies(annotations, field):
            return [item for item in annotations
                    if any(self._overlaps(pointer, path) for path in item[field])
                    or (evidence_only and self._overlaps(pointer, item['evidence_pointer']))]

        scoped = dict(context)
        scoped['branches'] = applies(context['branches'], 'targets')
        scoped['qualifications'] = applies(context['qualifications'], 'resolved_targets')
        scoped['historical_captions'] = [
            item for item in context.get('historical_captions', [])
            if self._overlaps(pointer, item['pointer'])]
        return self._ambiguity_metadata(scoped, scoped)

    def research_value(self, source_id, pointer='', current_only=True):
        working, context, evidence = self._research_context(source_id, current_only, captions=True)
        value, ancestor_pointer = _value_or_held(working, pointer)
        if ancestor_pointer is not None:
            # Only actual source fields can inherit a held-null ancestor.
            resolve_pointer(evidence, pointer)
        return dict(self._scope(context, pointer), value=value, json_pointer=pointer,
                    value_status='null_due_to_unresolved_ancestor' if ancestor_pointer is not None
                    else ('null' if value is None else 'present'),
                    ancestor_pointer=ancestor_pointer)

    def research(self, source_id, current_only=True):
        working, context, _ = self._research_context(source_id, current_only)
        return dict(context, record=working, json_pointer='', value_status='present', ancestor_pointer=None)

    def pointer(self, source_id, pointer, current_only=True):
        return resolve_pointer(self.record(source_id, current_only), pointer)

    def inspect(self, source_id, pointer='', current_only=True):
        """Compare evidence with the default, distinguishing absence from explicit null."""
        try:
            result = self.research_value(source_id, pointer, current_only)
            result['default_pointer_exists'] = result['ancestor_pointer'] is None
        except (KeyError, IndexError):
            _, context, evidence = self._research_context(source_id, current_only, captions=True)
            value = resolve_pointer(evidence, pointer)
            return dict(self._scope(context, pointer, evidence_only=True),
                        value=None, json_pointer=pointer, default_pointer_exists=False,
                        evidence_value=value, evidence_pointer_exists=True,
                        value_status='absent', ancestor_pointer=None)
        try:
            result['evidence_value'] = resolve_pointer(self.evidence_record(source_id, current_only), pointer)
            result['evidence_pointer_exists'] = True
        except (KeyError, IndexError):
            if not result['default_pointer_exists']:
                raise
            result['evidence_value'] = None
            result['evidence_pointer_exists'] = False
        return result

    @staticmethod
    def _search_scalars(record, text):
        needle = text.casefold()
        def visit(value, pointer):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key in ('branch_evidence', 'reasoning', 'qualifications'):
                        continue
                    yield from visit(child, pointer + '/' + key.replace('~', '~0').replace('/', '~1'))
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    yield from visit(child, pointer + '/' + str(index))
            elif needle in str(value).casefold():
                yield {'pointer': pointer, 'value': value}
        return visit(record, '')

    def _iter_default_rows(self, source_offset=0, source_limit=None):
        """Private verified rows in canonical order. Never expose cached dicts."""
        selected = self._index('records')
        defaults = self._index('default_records')
        if selected['sources'].keys() != defaults['sources'].keys():
            raise ValueError('Default and selected source populations differ')
        if not hasattr(self, '_default_source_order'):
            self._default_source_order = [
                group[line] for group in self._positions['records'] for line in range(len(group))]
        order = self._default_source_order
        if not 0 <= source_offset <= len(order):
            raise ValueError('Search cursor source offset out of range')
        end = len(order) if source_limit is None else min(len(order), source_offset + source_limit)
        for offset in range(source_offset, end):
            yield offset, self._default_row(order[offset], current_only=False)

    def iter_records(self, current_only=True):
        """Stream detached materialized default envelopes; no raw or second reading."""
        if type(current_only) is not bool:
            raise ValueError('Expected boolean current_only')
        for _, row in self._iter_default_rows():
            if not current_only or row['current']:
                detached = copy.deepcopy(row)
                yield self._ambiguity_metadata(detached, detached['record'])

    def search(self, source_id, text, current_only=True):
        """Literal scalar search of the single default, not alternative evidence."""
        return list(self._search_scalars(self.record(source_id, current_only), text))

    def search_all(self, text, current_only=True, offset=0, limit=None):
        """Stable source-order stream of detached default scalar matches."""
        if (type(offset) is not int or offset < 0
                or limit is not None and (type(limit) is not int or limit < 0)):
            raise ValueError('offset and limit must be nonnegative integers')
        if not isinstance(text, str) or type(current_only) is not bool:
            raise ValueError('Expected search text and boolean current_only')
        if limit == 0:
            return
        emitted = 0
        for _, row in self._iter_default_rows():
            if current_only and not row['current']:
                continue
            for match in self._search_scalars(row['record'], text):
                if offset:
                    offset -= 1
                    continue
                emitted += 1
                yield dict(match, source_id=row['source_id'], version_hash=row['version_hash'],
                           layer=row['layer'])
                if emitted == limit:
                    return

    def search_page(self, text, current_only=True, cursor=None, source_limit=25, limit=100):
        """Bound work by sources and matches; empty pages can have continuation."""
        if type(source_limit) is not int or source_limit < 1 or type(limit) is not int or limit < 1:
            raise ValueError('source_limit and limit must be positive integers')
        if not isinstance(text, str) or type(current_only) is not bool:
            raise ValueError('Expected search text and boolean current_only')
        binding = self.manifest_digest
        query = hashlib.sha256(json.dumps([text, current_only], ensure_ascii=False).encode()).hexdigest()
        offset = within = 0
        if cursor is not None:
            if not isinstance(cursor, dict) or set(cursor) != {'release', 'query', 'source_offset', 'match_offset'}:
                raise ValueError('Malformed search cursor')
            if cursor['release'] != binding or cursor['query'] != query:
                raise ValueError('Search cursor belongs to another release/query/population')
            offset, within = cursor['source_offset'], cursor['match_offset']
            if type(offset) is not int or type(within) is not int or offset < 0 or within < 0:
                raise ValueError('Invalid cursor offsets')
        results, scanned = [], 0
        for logical_offset, row in self._iter_default_rows(offset, source_limit):
            scanned += 1
            matches = (self._search_scalars(row['record'], text)
                       if not current_only or row['current'] else iter(()))
            for _ in range(within):
                if next(matches, None) is None:
                    raise ValueError('Search cursor match offset out of range')
            while len(results) < limit:
                match = next(matches, None)
                if match is None:
                    break
                results.append(dict(match, source_id=row['source_id'], version_hash=row['version_hash'],
                                    layer=row['layer']))
                within += 1
            if len(results) == limit and next(matches, None) is not None:
                break
            offset = logical_offset + 1
            within = 0
            if len(results) == limit:
                break
        exhausted = offset == len(self._default_source_order)
        if exhausted and within:
            raise ValueError('Search cursor match offset out of range')
        continuation = None if exhausted else {'release': binding, 'query': query,
                                               'source_offset': offset, 'match_offset': within}
        return {'matches': results, 'next_cursor': continuation, 'exhausted': exhausted,
                'sources_scanned_this_page': scanned, 'total_matches': None,
                'note': 'No total or completeness claim until next_cursor is null.'}

    def evidence_connected(self, source_id, current_only=True):
        envelope = self.record_envelope(source_id, current_only)
        row = next(self.rows('connected', source_id, envelope['version_hash']), None)
        if row is None:
            raise KeyError('No connected evidence for exact selected version')
        return row

    def connected(self, source_id, current_only=True):
        """Rebuild source-local connectivity from the same default as record/search.

        Candidate evidence and convention joins are not asserted working edges.
        Node indices are presentation-local; stable keys are source/version/pointer.
        """
        record, context = self._default(source_id, current_only)
        return self._connected(record, context, self.evidence_connected(source_id, current_only))

    def _connected(self, record, context, baseline):
        metadata = {n[0]: n for n in baseline['nodes'] if n[3] == 'encoded'}
        nodes, values, incidences, by_id = [], {}, [], {}
        def walk(value, pointer='', parent=None):
            if isinstance(value, dict):
                here = parent
                if pointer and 'branch_evidence' not in pointer:
                    key = pointer.rsplit('/', 1)[-1]
                    inferred = {'adopted': 'rate' if 'numerator' in value else 'quantity',
                                'numerator': 'quantity', 'denominator': 'quantity',
                                'components': 'components', 'unit_evidence': 'unit_evidence',
                                'native_standard': 'native_standard', 'expression': 'expression',
                                'derivation': 'recipe'}.get(key, 'component')
                    if key == 'value' and parent is not None and nodes[parent][2] == 'relation':
                        inferred = {'title': 'title_value', 'person_status': 'status_value'}.get(
                            values[parent].get('type'), 'unclassified_relation_value')
                    meta = metadata.get(pointer, [pointer, value.get('id'), inferred, 'encoded', 'typed_component'])
                    here = len(nodes)
                    nodes.append([pointer, value.get('id'), meta[2], 'research_default', meta[4]])
                    values[here] = value
                    if isinstance(value.get('id'), str):
                        by_id.setdefault(value['id'], []).append(here)
                    if parent is not None:
                        incidences.append([parent, here, 'contains', pointer, 'research_default'])
                for key, child in value.items():
                    if key == 'branch_evidence':
                        continue
                    walk(child, pointer + '/' + key.replace('~', '~0').replace('/', '~1'), here)
            elif isinstance(value, list):
                for i, child in enumerate(value):
                    walk(child, pointer + '/' + str(i), parent)
        walk(record)
        roles = {'evidence': 'evidence', 'designation': 'evidence', 'evidence_refs': 'evidence',
            'ref': 'encoded_endpoint', 'subject_ref': 'encoded_endpoint', 'subject_id': 'encoded_endpoint',
            'object_id': 'encoded_endpoint', 'entity_refs': 'encoded_endpoint',
            'part_id': 'document_structure', 'parent_id': 'document_structure',
            'reasoning_ref': 'reasoning', 'premise_refs': 'reasoning',
            'record_id': 'qualification_target', 'important_uncertainty': 'qualification',
            'scope_refs': 'scope', 'unit_evidence': 'evidence', 'evidence_ref': 'evidence',
            'supporting_evidence_refs': 'evidence'}
        for key in ('member_measurement_ids', 'members', 'population_ref', 'group_members',
                    'target_measurement_ref', 'measurement_ref', 'input_measurement_ids',
                    'time_basis_ref', 'start_ref', 'end_ref', 'base_ref', 'membership_id',
                    'context_relation_refs', 'left_item_id', 'right_item_id'):
            roles[key] = 'encoded_endpoint'
        unresolved = []
        for i, value in values.items():
            p = nodes[i][0]
            local_roles = dict(roles)
            if p.endswith('/unit_evidence'):
                local_roles.update({key: 'evidence' for key in value})
            for key, role in local_roles.items():
                child = value.get(key)
                refs = list(enumerate(child)) if isinstance(child, list) else [(None, child)]
                for index, ref in refs:
                    if not isinstance(ref, str):
                        continue
                    rp = p + '/' + key.replace('~', '~0').replace('/', '~1') + (('/' + str(index)) if index is not None else '')
                    candidates = by_id.get(ref, [])
                    if len(candidates) == 1:
                        target = candidates[0]
                        incidences.append([i, target, 'reference:' + role + ':' + key, rp,
                            'research_default', 'source_local', nodes[target][0]])
                    else:
                        unresolved.append({'reference_pointer': rp, 'local_id': ref,
                            'status': 'ambiguous_local_id' if candidates else 'unresolved_or_external'})
        qualification_targets = []
        original_local_ids = {n[1]: n[0] for n in baseline['nodes'] if n[1] is not None and n[3] == 'encoded'}
        for qi, q in enumerate(record.get('qualifications', [])):
            for target in q.get('targets', []):
                matches = by_id.get(target.get('record_id'), [])
                base_pointer = original_local_ids.get(target.get('record_id'))
                resolved = base_pointer + target.get('field', '') if base_pointer is not None else None
                resolution = 'unresolved_target'
                if resolved is not None:
                    try:
                        _, ancestor = _value_or_held(record, resolved)
                    except (KeyError, IndexError):
                        pass
                    else:
                        if ancestor is not None:
                            resolution = 'source_target_under_null_default'
                        elif len(matches) == 1 and nodes[matches[0]][0] == base_pointer:
                            resolution = 'source_local'
                qualification_targets.append({'qualification_id': q.get('id'),
                    'qualification_pointer': '/qualifications/' + str(qi),
                    'target_pointer': resolved, 'support': q.get('support'),
                    'resolution': resolution})
        return {'binding': dict(baseline['binding'], value_layer='source_preferred_research_default', ledger_lookup="Graph.source(source_id)['ledger']"),
            'nodes': nodes, 'incidences': incidences, 'convention_edges': [],
            'convention_edges_note': 'Evidence-only conventions available via evidence_connected; not working identity or edges.',
            'unresolved_references': unresolved, 'identity_unions': [],
            'qualification_targets': qualification_targets,
            'has_branches': context['has_branches'], 'branches': context['branches'],
            'has_ambiguity': context.get('has_ambiguity', bool(context['branches'])),
            'identified_branch_count': context.get('identified_branch_count'),
            'diagnostics': context['diagnostics']}

    def neighbours(self, source_id, pointer, current_only=True):
        graph = self.connected(source_id, current_only)
        matches = {i for i, node in enumerate(graph['nodes']) if node[0] == pointer or node[1] == pointer}
        if not matches:
            raise KeyError(pointer)
        incidences = [r for r in graph['incidences'] if r[0] in matches or r[1] in matches]
        endpoints = {v for row in incidences for v in row[:2]} | matches
        return {'value_layer': 'source_preferred_research_default', 'binding': graph['binding'],
            'nodes': {str(i): graph['nodes'][i] for i in sorted(endpoints)}, 'incidences': incidences,
            'has_branches': graph['has_branches'], 'branches': graph['branches'],
            'has_ambiguity': graph['has_ambiguity'], 'identified_branch_count': graph['identified_branch_count'],
            'unresolved_references': graph['unresolved_references']}

    def typed_nodes(self, kind=None, layer=None, source_id=None, current_only=True):
        if type(current_only) is not bool:
            raise ValueError('Expected boolean current_only')
        for envelope in self.rows('records', source_id):
            if current_only and not envelope['current']:
                continue
            source = envelope['source_id']
            record, context = self._default(source, current_only)
            graph = self._connected(record, context, self.evidence_connected(source, current_only))
            for node in graph['nodes']:
                if (kind is None or node[2] == kind) and (layer is None or node[3] == layer):
                    yield {'source_id': envelope['source_id'], 'version_hash': envelope['version_hash'],
                        'pointer': node[0], 'local_id': node[1], 'kind': node[2], 'layer': node[3],
                        'category': node[4], 'value': copy.deepcopy(resolve_pointer(record, node[0]))}

    def typed_relations(self, relation_type=None, source_id=None, current_only=True):
        """Default relation values with source-local endpoint bindings, never identity closure."""
        if type(current_only) is not bool:
            raise ValueError('Expected boolean current_only')
        for envelope in self.rows('records', source_id):
            if current_only and not envelope['current']:
                continue
            source = envelope['source_id']
            record, context, _ = self._research_context(source, current_only, captions=True)
            for i, relation in enumerate(record.get('relations', []) or []):
                if not isinstance(relation, dict) or (relation_type is not None and relation.get('type') != relation_type):
                    continue
                pointer = f'/relations/{i}'
                yield copy.deepcopy(dict(self._scope(context, pointer), value=relation, json_pointer=pointer,
                    value_status='present', ancestor_pointer=None, relation_type=relation.get('type'),
                    identity_scope='source_local_no_global_identity'))

    def evidence_proofs(self, source_id, current_only=True):
        """Historical cached proof artifacts. Not recomputed default consequences."""
        envelope = self.record_envelope(source_id, current_only)
        return {'value_layer': 'stored_evidence_not_recomputed_research_default',
                'datasets': {dataset: list(self.rows(dataset, source_id, envelope['version_hash'])) for dataset in (
                    'accounting_accounts', 'accounting_linear_systems', 'accounting_conclusions',
                    'temporal', 'alternatives', 'alternative_connections', 'count_bounds')}}



    def _portable_versions(self):
        if not hasattr(self, '_portable_version_index'):
            by_hash = {}
            for row in self.rows('records'):
                h = row['version_hash']
                if h in by_hash:
                    raise ValueError('Ambiguous selected version hash')
                by_hash[h] = {'source_id': row['source_id'], 'version_hash': h,
                              'current': row['current']}
            self._portable_version_index = by_hash
        return self._portable_version_index

    def _history(self, version_hash, source_id):
        if 'data/history/index.json' not in self._manifest():
            if self._path('data/history').exists():
                raise ValueError('History index absent from release manifest')
            return None
        row = None
        for match in self.rows('history', source_id, version_hash):
            if row is not None or match['current'] is not False:
                raise ValueError('Invalid historical version binding')
            row = match
        if row is None:
            return None
        raw = row['record_json'].encode('utf-8')
        if hashlib.sha256(raw).hexdigest() != version_hash:
            raise ValueError('Historical payload hash mismatch')
        doc = _json(raw)['document']
        if (doc['source_id'] != row['source_id']
                or doc['source_version']['sha256'] != row['original_hash']):
            raise ValueError('Historical record source binding mismatch')
        return row

    def resolve_record_pointer(self, version_hash, pointer='', source_id=None, *, include_history=False):
        """Resolve exact selected payloads, with recovered revisions available by opt-in."""
        if not _is_sha256(version_hash) or type(include_history) is not bool:
            raise ValueError('Expected SHA-256 version and boolean include_history')
        if source_id is not None and (not isinstance(source_id, str) or not source_id):
            raise ValueError('Expected source ID')
        binding = self._portable_versions().get(version_hash)
        if binding is not None:
            if source_id is not None and binding['source_id'] != source_id:
                raise ValueError('Source/version binding mismatch')
            record = self.evidence_record(binding['source_id'], current_only=False)
            resolution = 'exact_selected_version'
        else:
            row = self._history(version_hash, source_id) if include_history else None
            if row is None:
                return {'resolution': 'version_not_in_selected_export', 'target': None,
                        'requested': {'source_id': source_id, 'version_hash': version_hash,
                                      'pointer': pointer}}
            binding = {'dataset': 'history', 'source_id': row['source_id'],
                       'version_hash': version_hash, 'current': False}
            record = _json(row['record_json'].encode('utf-8'))
            resolution = 'exact_historical_version'
        return {'resolution': resolution, 'target': dict(binding, pointer=pointer),
                'value': resolve_pointer(record, pointer), 'scientific_authority_upgrade': False}

    def original_witness_links(self, source_id, source_version):
        """Bind source + SHA + byte length independently of canonical availability."""
        matches = []
        if (source_version.get('encoding') != 'utf-8' or not _is_sha256(source_version.get('sha256'))
                or type(source_version.get('bytes')) is not int or source_version['bytes'] < 0
                or not isinstance(source_id, str) or not source_id):
            raise ValueError('Invalid original witness binding')
        for row in self.rows('originals', source_id):
            if row['sha256'] != source_version['sha256']:
                continue
            raw = self.original(source_id, row['kind'])
            if len(raw) != source_version['bytes']:
                raise ValueError('Original witness length mismatch')
            matches.append({'dataset': 'originals', 'source_id': source_id,
                            'kind': row['kind'], 'sha256': row['sha256'],
                            'bytes': len(raw), 'encoding': source_version['encoding']})
        return {'resolution': 'exact_shipped_witness' if matches else 'exact_witness_not_exported',
                'targets': matches, 'requested_source_id': source_id,
                'requested_source_version': dict(source_version)}

    def citation_links(self, source_id=None):
        """Each stored citation once; null canonical target does not mean absent evidence."""
        versions = self._portable_versions()
        for row in self.rows('cross_record_citations', source_id):
            owner_hash, pointer = row['from']
            owner = versions.get(owner_hash)
            if owner is None:
                raise ValueError('Citation owner absent from selected export')
            if source_id is not None and owner['source_id'] != source_id:
                continue
            cited = row['citation']
            canonical_citation = self.resolve_record_pointer(owner_hash, pointer)['value']
            if (cited['pointer'] != pointer or cited['owner_id'] != canonical_citation['id']
                    or canonical_citation['source_id'] != cited['source_id'] or
                    canonical_citation['source_version'] != cited['source_version']):
                raise ValueError('Citation canonical evidence mismatch')
            target_hash = row['to_record_version']
            target = None
            if target_hash is not None:
                resolved = self.resolve_record_pointer(target_hash, '/document', cited['source_id'])
                if (row['resolution'] != 'exact_original_version' or resolved['target'] is None
                        or resolved['value']['source_version'] != cited['source_version']):
                    raise ValueError('Invalid non-null citation target')
                target = dict(versions[target_hash], pointer='/document')
                disposition = 'exact_selected_version'
            elif row['resolution'] == 'no_selected_canonical_record':
                disposition = 'documentary_target_without_selected_canonical_payload'
            elif row['resolution'] == 'canonical_head_version_mismatch':
                disposition = 'selected_canonical_target_original_version_mismatch'
            else:
                raise ValueError('Unknown unresolved citation disposition')
            if target_hash is None:
                selected = next(self.rows('records', cited['source_id']), None)
                if disposition == 'documentary_target_without_selected_canonical_payload':
                    if selected is not None:
                        raise ValueError('Unresolved citation contradicts selected target availability')
                else:
                    if selected is None:
                        raise ValueError('Version-mismatch citation lacks selected target')
                    selected_doc = self.evidence_record(cited['source_id'], current_only=False)['document']
                    if selected_doc['source_version'] == cited['source_version']:
                        raise ValueError('Version-mismatch citation actually matches target')
            yield {'owner': dict(owner, pointer=pointer),
                   'relationship': row['relationship'],
                   'canonical_resolution': disposition, 'resolved_canonical_target': target,
                   'original_witness': self.original_witness_links(cited['source_id'], cited['source_version']),
                   'upstream_resolution': row['resolution'],
                   'canonical_evidence_unchanged': True, 'scientific_authority_upgrade': False}

    def ledger_handle(self, source_id):
        """Portable ledger location, with the original SQL description retained separately."""
        source = self.source(source_id)
        if 'ledger' not in source:
            return {'resolution': 'catalogue_only_no_scientific_ledger', 'target': None,
                    'source_id': source_id, 'scientific_authority_upgrade': False}
        historical = []
        for row in self.rows('connected', source_id=source_id):
            value = row.get('binding', {}).get('ledger_lookup')
            if value is not None and value not in historical:
                historical.append(value)
        ledger = source['ledger']
        version = source['current_version_hash']
        decision = ledger.get('current_decision') or {}
        delivery = ledger.get('current_delivery') or {}
        audit = ledger.get('audit') or {}
        recovery = ledger.get('recovery_hold') or {}
        resolution = ledger.get('recovery_hold_resolution') or {}
        maintenance = ledger.get('maintenance') or {}
        review = {
            'version_hash': version, 'canonical_state': source['canonical_state'],
            'reviewers': maintenance.get('reviewers', []) if version else [],
            'legacy_decision': ({k: decision[k] for k in ('id', 'reviewer', 'verdict', 'version_hash')}
                                if version and decision.get('version_hash') == version else None),
            'delivery_state': delivery.get('state') if version and delivery.get('version_hash') == version else None,
            'audit_status': audit.get('status') if version and audit.get('anchor_hash') == version else None,
            'partition_hold_count': sum(r.get('version_hash') == version for r in ledger.get('partition_hold_all_rows', []))
                                    if version else 0,
            'recovery_hold': bool(version and recovery.get('version_hash') == version
                                  and resolution.get('held_version_hash') != version),
            'reviews_dataset': 'reviews' if 'data/reviews/index.json' in self._manifest() else None,
        }
        return {'resolution': 'shipped_source_ledger',
                'target': {'dataset': 'sources', 'source_id': source_id, 'pointer': '/ledger'},
                'ledger_original_sha256': source.get('ledger_original_sha256'),
                'review': review,
                'historical_locators': historical,
                'historical_locator_is_runtime_dependency': False,
                'scientific_authority_upgrade': False}

    def predecessor_link(self, source_id):
        """Resolve a declared revision against selected and recovered exact bytes."""
        envelope = self._selected(source_id, current_only=False)
        doc = self.evidence_record(source_id, current_only=False)['document']
        predecessor = doc['supersedes']
        out = {'owner': {'source_id': source_id, 'version_hash': envelope['version_hash'],
                         'pointer': '/document/supersedes'},
               'requested_predecessor': predecessor, 'target': None,
               'relation': 'canonical_revision_predecessor',
               'not_a_missing_original_or_reconstruction_history_count': True,
               'scientific_authority_upgrade': False}
        if predecessor is None:
            out['resolution'] = 'no_predecessor_declared'
            return out
        if predecessor['source_id'] != source_id:
            raise ValueError('Historical predecessor source mismatch')
        version = predecessor['sha256']
        if not _is_sha256(version) or version == envelope['version_hash']:
            raise ValueError('Invalid predecessor version')
        row = self._history(version, source_id)
        if row is None:
            out['resolution'] = 'historical_payload_not_exported'
            return out
        raw = row['record_json'].encode('utf-8')
        if (len(raw) != predecessor['bytes']
                or _json(raw)['document']['revision'] != predecessor['revision']):
            raise ValueError('Historical predecessor binding mismatch')
        out.update(resolution='exact_historical_version',
                   target={'dataset': 'history', 'source_id': source_id, 'version_hash': version,
                           'current': False, 'pointer': ''})
        return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).parent)
    parser.add_argument('command', choices=('source', 'record', 'original', 'pointer', 'neighbours',
        'citation-links', 'ledger-handle', 'predecessor-link', 'resolve-record-pointer', 'search', 'search-all', 'search-page', 'research', 'inspect', 'evidence-record', 'evidence-proofs', 'verify'))
    parser.add_argument('source_id', nargs='?')
    parser.add_argument('value', nargs='?')
    parser.add_argument('--archival', action='store_true')
    parser.add_argument('--include-history', action='store_true',
                        help='Allow recovered historical payloads for resolve-record-pointer')
    parser.add_argument('--kind', default='registered')
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--limit', type=int, default=100)
    parser.add_argument('--source-limit', type=int, default=25)
    parser.add_argument('--cursor', help='Exact next_cursor JSON from search-page')
    args = parser.parse_args()
    if args.value is not None and args.command not in ('pointer', 'neighbours', 'search', 'research',
                                                       'inspect', 'resolve-record-pointer'):
        parser.error(f'{args.command} takes no second argument')
    if args.include_history and args.command != 'resolve-record-pointer':
        parser.error('--include-history requires resolve-record-pointer')
    g = Graph(args.root)
    if args.command == 'verify':
        if args.source_id is not None:
            parser.error('verify takes no source ID')
        result = g.verify()
    elif args.command == 'citation-links':
        result = list(g.citation_links(args.source_id))
    elif args.source_id is None:
        parser.error('source_id (or search text) required')
    elif args.command == 'search-page':
        result = g.search_page(args.source_id, not args.archival, json.loads(args.cursor) if args.cursor else None, args.source_limit, args.limit)
    elif args.command == 'search-all':
        result = list(g.search_all(args.source_id, not args.archival, args.offset, args.limit))
    elif args.command == 'resolve-record-pointer':
        result = g.resolve_record_pointer(args.source_id, args.value or '', include_history=args.include_history)
    elif args.command in ('ledger-handle', 'predecessor-link'):
        result = getattr(g, args.command.replace('-', '_'))(args.source_id)
    elif args.command == 'source':
        result = g.source(args.source_id)
    elif args.command == 'original':
        sys.stdout.buffer.write(g.original(args.source_id, args.kind))
        return
    elif args.command == 'evidence-record':
        sys.stdout.buffer.write(g.evidence_record_bytes(args.source_id, not args.archival))
        return
    elif args.command in ('pointer', 'neighbours', 'search'):
        if args.value is None:
            parser.error('pointer or search text required')
        result = getattr(g, args.command)(args.source_id, args.value, not args.archival)
    elif args.command in ('research', 'inspect'):
        result = getattr(g, args.command)(args.source_id, not args.archival) if args.command == 'research' and args.value is None else (
            g.research_value(args.source_id, args.value, not args.archival) if args.command == 'research' else
            g.inspect(args.source_id, args.value or '', not args.archival))
    else:
        result = getattr(g, args.command.replace('-', '_'))(args.source_id, not args.archival)
    print(json.dumps(result, ensure_ascii=False, indent=2))

def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()

def walk(value, pointer=''):
    yield pointer, value
    if isinstance(value, dict):
        for key, child in value.items():
            yield from walk(child, pointer + '/' + str(key).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from walk(child, pointer + '/' + str(index))

RESEARCH_POLICY_FINGERPRINT = 'a20b3fc7a61fb297004d7bc8c2281e5bc25f0bf75c581e1da1ceb543e2efd02f'

if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, EOFError) as error:
        raise SystemExit(f'girsu: {error}') from None
