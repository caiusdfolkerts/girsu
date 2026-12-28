"""Integrity regressions on small, disposable releases and the shipped inventory."""
import copy
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(os.environ.get('GIRSU_ROOT', Path(__file__).resolve().parents[1]))
READER = Path(os.environ.get('GIRSU_READER', ROOT / 'girsu.py'))
spec = importlib.util.spec_from_file_location('release_reader', READER)
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)
SOURCE = 'P100144'


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = reader.Graph(ROOT)

    def test_inventory(self):
        result = self.graph.verify()
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['files_verified'], len(reader.manifest_paths(ROOT)))

    def test_cursor_shape_and_bounds(self):
        graph = self.graph
        page = graph.search_page('', source_limit=1, limit=1)
        cursor = page['next_cursor']
        for invalid in ({}, [], dict(cursor, release='wrong'), dict(cursor, match_offset=-1),
                        dict(cursor, source_offset=True), dict(cursor, match_offset=10**100),
                        dict(cursor, source_offset=10**100), dict(cursor, extra=0)):
            with self.subTest(cursor=invalid), self.assertRaises(ValueError):
                graph.search_page('', cursor=invalid)
        with self.assertRaises(ValueError):
            graph.search_page('', current_only=False, cursor=cursor)
        with self.assertRaises(ValueError):
            graph.search_page('', limit=True)
        self.assertEqual(list(graph.search_all('barley', limit=0)), [])

    def test_cursor_reads_only_one_lookahead(self):
        graph = self.graph
        original = graph._search_scalars
        def bounded(record, text):
            for i, item in enumerate(original(record, text)):
                self.assertLess(i, 2)
                yield item
        with patch.object(graph, '_search_scalars', bounded):
            page = graph.search_page('', limit=1)
            self.assertEqual(len(page['matches']), 1)
            self.assertIsNotNone(page['next_cursor'])

    def test_proof_locator(self):
        graph = self.graph
        proof = next(graph.rows('accounting_conclusions'))['proofs'][0]
        value = graph.resolve_proof(proof)
        self.assertIsInstance(value, dict)
        value.clear()
        self.assertTrue(graph.resolve_proof(proof))
        for bad in (dict(proof, jsonl_line=0), dict(proof, jsonl_line=True),
                    dict(proof, artifact_sha256='0' * 64), dict(proof, artifact='../accounts.jsonl.gz')):
            with self.subTest(proof=bad), self.assertRaises(ValueError):
                graph.resolve_proof(bad)

    def test_owner_filters(self):
        graph = self.graph
        for dataset, owner in (('cross_record_citations', lambda row: row['from'][0]),
                               ('documentary_bridges', lambda row: row['from']['version_hash']),
                               ('accounting_conclusions', lambda row: row['target']['version_hash'])):
            first = next(graph.rows(dataset))
            version = owner(first)
            self.assertEqual(next(graph.rows(dataset, version_hash=version)), first)
            source = next(row['source_id'] for row in graph.rows('records', version_hash=version))
            self.assertEqual(next(graph.rows(dataset, source)), first)
            self.assertEqual(list(graph.rows(dataset, SOURCE, version_hash=version)), [])

    def test_evidence_only_inspection(self):
        graph = self.graph
        source = 'P100150'
        pointer = '/qualifications/0/alternatives/options/0'
        result = graph.inspect(source, pointer)
        self.assertFalse(result['default_pointer_exists'])
        self.assertTrue(result['evidence_pointer_exists'])
        self.assertEqual(result['value_status'], 'absent')
        self.assertEqual([q['id'] for q in result['qualifications']], ['q1'])
        self.assertEqual([b['qualification_id'] for b in result['branches']], ['q1'])


class TinyRelease(unittest.TestCase):
    """Keep actual bindings but rebuild indexes and roots around deliberately damaged data."""
    @classmethod
    def setUpClass(cls):
        graph = reader.Graph(ROOT)
        cls.selected = graph.record_envelope(SOURCE)
        cls.default = next(graph.rows('default_records', SOURCE))
        cls.connected = graph.evidence_connected(SOURCE)
        cls.manifest = json.loads((ROOT / 'MANIFEST.json').read_text(encoding='utf-8'))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.write('README.md', b'Example')
        self.source('records', self.selected)
        self.source('default_records', self.default)
        self.connected_index()
        self.publish()

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return {'path': name, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}

    def json(self, name, obj):
        return self.write(name, json.dumps(obj).encode('utf-8'))

    def source(self, dataset, row, **overrides):
        prefix = f'data/{dataset}/'
        payload = gzip.compress(json.dumps(row).encode('utf-8') + b'\n')
        part = dict(self.write(prefix + 'part-00000.jsonl.gz', payload), rows=1)
        index = dict(format='girsu.partition-index.v1', files=[part], rows=1, sources={SOURCE: [[0, 0]]})
        if dataset == 'default_records':
            index.update(schema='ur.default_record_index.v1', policy_fingerprint=reader.RESEARCH_POLICY_FINGERPRINT,
                         current_rows=1, archival_rows=0)
        index.update(overrides)
        self.json(prefix + 'index.json', index)

    def connected_index(self, **overrides):
        prefix = 'data/graph/connected/'
        payload = gzip.compress(json.dumps(self.connected).encode('utf-8') + b'\n')
        filename = 'part-00000.jsonl.gz'
        part = dict(self.write(prefix + filename, payload), path=filename, rows=1)
        entry = dict(original_line=0, line=0, part=filename, source_id=SOURCE,
                     version_hash=self.selected['version_hash'])
        entry.update(overrides)
        index = self.write(prefix + 'index.json.gz', gzip.compress(json.dumps([entry]).encode('utf-8')))
        index['path'] = 'index.json.gz'
        self.json(prefix + 'manifest.json', dict(format='girsu-jsonl-partitions-v1', dataset='connected',
                                                rows=1, parts=[part], index=index))

    def publish(self, **overrides):
        files = []
        for name in reader.manifest_paths(self.root):
            data = (self.root / name).read_bytes()
            files.append(dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
        manifest = dict(self.manifest, files=files, total_bytes_excluding_manifest=sum(f['bytes'] for f in files),
                        max_file_bytes=max(f['bytes'] for f in files))
        manifest.update(overrides)
        self.json('MANIFEST.json', manifest)
        self.graph = reader.Graph(self.root)

    def test_missing_and_corrupt_files(self):
        path = self.root / 'data/default_records/part-00000.jsonl.gz'
        self.graph.record(SOURCE)
        path.unlink()
        with self.assertRaises(ValueError):
            self.graph.record(SOURCE)
        with self.assertRaises(ValueError):
            self.graph.verify()
        self.write('data/default_records/part-00000.jsonl.gz', b'bad')
        with self.assertRaises(ValueError):
            reader.Graph(self.root).record(SOURCE)

    def test_metadata_change_only_rechecks_cached_content(self):
        expected = self.graph.record(SOURCE)
        path = self.root / 'data/default_records/index.json'
        for file in (path, self.root / 'MANIFEST.json'):
            previous = file.stat()
            os.utime(file, ns=(previous.st_atime_ns, previous.st_mtime_ns + 1_000_000_000))
        self.assertEqual(self.graph.record(SOURCE), expected)
        path.write_bytes(path.read_bytes().replace(b'"rows": 1', b'"rows": 2'))
        with self.assertRaisesRegex(ValueError, 'Manifest mismatch'):
            self.graph.record(SOURCE)

    def test_checkout_rules_are_in_the_manifest(self):
        self.write('.gitattributes', b'* -text\n')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.graph.verify()

    def test_inventory_and_manifest_change(self):
        self.graph.verify()
        self.write('docs/new.md', b'not indexed')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.graph.verify()
        self.write('MANIFEST.json', b'{}')
        with self.assertRaises(ValueError):
            self.graph.record(SOURCE)
        with self.assertRaises(ValueError):
            reader.Graph(self.root).verify()
        (self.root / 'MANIFEST.json').unlink()
        with self.assertRaises(ValueError):
            reader.Graph(self.root).record(SOURCE)

    def test_unsafe_inventory(self):
        manifest = json.loads((self.root / 'MANIFEST.json').read_text(encoding='utf-8'))
        files = manifest['files']
        for name in ('../outside', '/absolute', 'data//file', './README.md', 'data/../README.md',
                     'MANIFEST.json', 'data\\file', 'D:other', 'data/C:file', files[0]['path']):
            # Keep the size summary valid so it cannot hide a missed path check.
            self.publish(files=files + [dict(files[0], path=name, bytes=0)])
            with self.subTest(path=name), self.assertRaises(ValueError):
                self.graph.record(SOURCE)
        self.publish(default_policy_fingerprint='wrong')
        with self.assertRaises(ValueError):
            self.graph.record(SOURCE)
        self.write('MANIFEST.json', b'{"files":[],"files":[]}')
        with self.assertRaisesRegex(ValueError, 'Duplicate JSON'):
            self.graph.verify()

    def test_symlink(self):
        path = self.root / 'README.md'
        path.unlink()
        path.symlink_to(self.root / 'MANIFEST.json')
        with self.assertRaises(ValueError):
            self.graph.verify()

    def test_root_and_nested_hashes_must_agree(self):
        for name in ('data/records/part-00000.jsonl.gz', 'data/graph/connected/index.json.gz',
                     'data/graph/connected/part-00000.jsonl.gz'):
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b'bad')
            self.publish()
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'Nested manifest mismatch'):
                self.graph.evidence_connected(SOURCE)
            path.write_bytes(original)

    def test_misbound_default_rejected_on_every_path(self):
        for fields in (dict(version_hash='0' * 64), dict(original_hash='0' * 64),
                       dict(current=False), dict(research_population='explicit_archival'),
                       dict(default_record_sha256='0' * 64), dict(record_canonical_json_sha256='0' * 64)):
            self.source('default_records', dict(self.default, **fields))
            self.publish()
            for read in (lambda: self.graph.record(SOURCE), lambda: next(self.graph.iter_records()),
                         lambda: self.graph.search_page('barley'), lambda: next(self.graph.search_all('barley'))):
                with self.subTest(fields=fields), self.assertRaises(ValueError):
                    read()

    def test_source_index_and_policy(self):
        for overrides in (dict(sources={SOURCE: [[0, -1]]}), dict(sources={'other': [[0, 0]]}),
                          dict(sources={SOURCE: [[0, 0], [0, 0]]}), dict(sources={}),
                          dict(policy_fingerprint='wrong')):
            self.source('default_records', self.default, **overrides)
            self.publish()
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.graph.record(SOURCE)

    def test_graph_index_binding(self):
        for overrides in (dict(line=-1), dict(original_line=1), dict(source_id='other'),
                          dict(version_hash='0' * 64), dict(part='../part-00000.jsonl.gz')):
            self.connected_index(**overrides)
            self.publish()
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                next(self.graph.rows('connected'))

    def test_history_is_opt_in(self):
        record = json.loads(self.selected['record_json'])
        doc = record['document']
        doc['revision'] -= 1
        doc['supersedes'] = None
        raw = json.dumps(record, sort_keys=True, separators=(',', ':')) + '\n'
        version = hashlib.sha256(raw.encode()).hexdigest()
        prior = dict(self.selected, record_json=raw, version_hash=version, current=False)
        self.source('history', prior)
        self.publish()
        self.assertIsNone(self.graph.resolve_record_pointer(version)['target'])
        resolved = self.graph.resolve_record_pointer(version, '/document', SOURCE, include_history=True)
        self.assertEqual(resolved['resolution'], 'exact_historical_version')
        self.assertEqual(resolved['value'], doc)
        self.assertEqual(resolved['target']['dataset'], 'history')
        self.assertFalse(resolved['target']['current'])
        self.source('history', dict(prior, record_json='{}'))
        self.publish()
        with self.assertRaises(ValueError):
            self.graph.resolve_record_pointer(version, include_history=True)

    def test_scoped_caption_and_version_review(self):
        version = self.selected['version_hash']
        path = '/relations/1/native_label'
        label = reader.resolve_pointer(self.default['record'], path)
        maintenance = {'previous_version_hash': 'a' * 64, 'reviewers': ['fresh'],
                       'captions': [[path, 'old editorial label', label, 'native wording']]}
        ledger = {'maintenance': maintenance, 'current_decision': {'version_hash': 'a' * 64},
                  'audit': {'anchor_hash': version, 'status': 'paused_unverified'},
                  'partition_hold_all_rows': [{'version_hash': version}, {'version_hash': 'a' * 64}]}
        source = {'source_id': SOURCE, 'current_version_hash': version,
                  'canonical_state': 'accepted', 'ledger': ledger}
        self.source('sources', source)
        self.publish()
        for pointer in ('', '/relations', '/relations/1', path):
            field = self.graph.research_value(SOURCE, pointer)
            self.assertEqual(field['historical_captions'][0]['historical_value'], 'old editorial label')
        self.assertEqual(self.graph.research_value(SOURCE, '/relations/0')['historical_captions'], [])
        self.assertEqual(self.graph.pointer(SOURCE, path), label)
        self.assertFalse(self.graph.search(SOURCE, 'old editorial label'))
        review = self.graph.ledger_handle(SOURCE)['review']
        self.assertEqual(review['reviewers'], ['fresh'])
        self.assertEqual(review['audit_status'], 'paused_unverified')
        self.assertEqual(review['partition_hold_count'], 1)
        self.assertIsNone(review['legacy_decision'])
        maintenance['captions'][0][2] = 'incorrect'
        self.source('sources', source)
        self.publish()
        with self.assertRaisesRegex(ValueError, 'caption binding'):
            self.graph.research_value(SOURCE, path)
