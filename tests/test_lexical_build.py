"""Small, offline, end-to-end editions, including replacement and stale evidence."""
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import girsu
from lexical import build
from lexical.mtaac import edition
from lexical.query import Index
from lexical.report import inventory, report
from lexical.oracc import PROJECT
from lexical.snapshot import checksum
from test_lexical_oracc import entry, header, lemma, line


def text(sid, spelling='siki mug', kind='unclassified', held=False):
    raw = f'&{sid}\n@tablet\n1. {spelling}\n2. udu\n'.encode()
    original = sha256(raw).hexdigest()
    ev = [{'id': 'e1', 'spans': [{'line': 3,'token_start': 0,'token_end': len(spelling.split())}]},
          {'id': 'e2', 'spans': [{'line': 4,'token_start': 0,'token_end': 1}]}]
    record = dict(document=dict(evidence=ev, source_id=sid, dates=[], purposes=[],
                  source_version=dict(sha256=original, bytes=len(raw))),
                  mentions=[], relations=[], qualifications=[], reasoning=[],
                  entries=[{'id': 'x', 'action': dict(id='a',type='issue',evidence=['e1']),
                            'items': [dict(id='i',type_id=kind,designation=['e1'],
                                           native_term_id='atf:'+spelling.replace(' ','%20').replace('#','%23')),
                                      dict(id='i2',type_id='sheep_skin',designation=['e2'],
                                           native_term_id='atf:udu')]}])
    payload = json.dumps(record)
    base = dict(source_id=sid, current=True, original_hash=original,
                version_hash=sha256(payload.encode()).hexdigest())
    canonical_hash = girsu.digest(record)
    if held:
        record['entries'][0]['items'][0]['native_term_id'] = None
    return {'records': dict(base, record_json=payload),
            'originals': dict(source_id=sid, sha256=original, kind='canonical',
                              original_bytes_b64=base64.b64encode(raw).decode()),
            'default_records': dict(base, record=record, research_population='current',
                                    record_canonical_json_sha256=canonical_hash, branches=[],
                                    default_record_sha256=girsu.digest(record))}


def publish(root, *docs):
    files = []
    for name in ('originals','records','default_records'):
        folder = root/'data'/name
        folder.mkdir(parents=True, exist_ok=True)
        part = folder/'part.jsonl.gz'
        part.write_bytes(gzip.compress(b''.join(json.dumps(d[name]).encode()+b'\n' for d in docs),mtime=0))
        data = dict(path=str(part.relative_to(root)),sha256=checksum(part),bytes=part.stat().st_size)
        index = folder/'index.json'
        sources = {d[name]['source_id']: [[0,i]] for i,d in enumerate(docs)}
        index.write_text(json.dumps(dict(files=[data], sources=sources,
            policy_fingerprint=girsu.RESEARCH_POLICY_FINGERPRINT)))
        files.extend([data,dict(path=str(index.relative_to(root)),sha256=checksum(index),
                               bytes=index.stat().st_size)])
    (root/'MANIFEST.json').write_text(json.dumps({'files':files}))


def resources(root):
    entries = [entry('o1','siki','hair','wool','siki'),entry('o2','mug','wool','low quality wool','mug'),
               entry('o3','udu','sheep','sheep','udu'),entry('o4','iku','unit','area','GAN₂')]
    master = [entry('o5','siki mug','wool','inferior wool','siki mug'),
              entry('o6','gana','field','field','GAN₂')]
    for e in entries+master:
        e['oid'] = e['id']
    nodes = [line()]
    for i, e in enumerate(entries[:3]):
        if i==2:
            nodes.append(dict(line('P1.4','o 2'),n='2'))
        nodes.append(lemma('l'+str(i),f'P1.{3+i//2}.{i%2+1}',e['cf'],cf=e['cf'],gw=e['gw'],
                           sense=e['senses'][0]['mng'],pos='N',epos='N',morph='~'))
    with ZipFile(root/'epsd2-admin-ur3.zip','w') as z:
        z.writestr(PROJECT+'/corpusjson/P1.json',json.dumps(header(textid='P1',cdl=nodes)))
        z.writestr(PROJECT+'/catalogue.json',json.dumps(header(members={'P1':{'id_text':'P1'}})))
        for lang, rows in (('sux',entries),('qpn',[])):
            z.writestr(f'{PROJECT}/gloss-{lang}.json', json.dumps(header(lang=lang,entries=rows)))
    with ZipFile(root/'epsd2.zip','w') as z:
        z.writestr('epsd2/gloss-sux.json',json.dumps(dict(project='epsd2',lang='sux',entries=master)))
    with ZipFile(root/'ogsl.zip','w') as z:
        z.writestr('ogsl/ogsl-sl.json',json.dumps(dict(project='ogsl',signs={})))
    return {f.name:checksum(f) for f in root.glob('*.zip')}


class Lifecycle(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root/'index.db'
        shutil.copy(build.ROOT/'girsu.py', self.root)
        self.enterContext(patch.dict(build.ARCHIVES, resources(self.root), clear=True))
        publish(self.root,text('P1'),text('P2','GAN2'),text('P3','siki mug',held=True))
        self.rebuild()

    def rebuild(self, update=False):
        return build.build(self.path, self.root, root=self.root, update=update)

    def test_scopes_and_conjunction(self):
        with Index(self.path, root=self.root) as db:
            self.assertEqual(db.count(kind='item',meaning='wool'),1)
            self.assertEqual(db.count(kind='item',lemma='siki',also=[dict(lemma='mug')]),1)
            self.assertEqual(db.count(lemma='siki',meaning='low quality'),0)
            self.assertEqual(db.count(lemma='siki',scope='whole'),0)
            self.assertEqual(db.count(lemma='siki mug'),0)
            self.assertEqual(db.count(identifier='o5',level='dictionary',scope='whole'),1)
            self.assertEqual(db.count(kind='action',lemma='siki'),0)
            self.assertEqual(db.count(kind='action',lemma='siki',passage=True),1)
            self.assertEqual(db.count(technical='GAN₂'),1)
            self.assertEqual(db.count(lemma='gana',level='dictionary'),0)
            self.assertEqual(db.count(lemma='gana',level='candidates'),1)
            self.assertEqual(db.count(level='candidates',kind='item',source='P2',expression='GAN2'),1)
            self.assertEqual(db.count(lemma='udu',code='sheep'),0)
            self.assertEqual(db.count(lemma='udu',code='sheep_skin'),1)
            self.assertEqual(db.count(expression='siki mug',layer='canonical'),2)
            self.assertEqual(db.count(expression='siki mug'),1)
            self.assertEqual(db.count(expression='siki mug',by='span'),1)
            self.assertEqual(db.count(by='source'),3)
            self.assertEqual(db.count(by='object'),9)
            self.assertEqual(db.count(by='accounting'),3)
            self.assertEqual(db.count(kind='item',by='accounting'),len(list(db.accounting(kind='item'))))
            with self.assertRaises(ValueError):
                db.count(identifier='o1.0')
            with self.assertRaises(ValueError):
                db.count(lemma='gana',level='all',also=[dict(lemma='iku')])
            self.assertEqual(db.count(expression="' OR 1=1 --"),0)

    def test_inventory_and_independent_dictionary_lookup(self):
        with Index(self.path, root=self.root) as db:
            data = report(db.db)
            self.assertEqual(data['documents']['current'], 3)
            self.assertEqual(data['current_target']['designations'], 5)
            self.assertEqual(data['canonical_target']['designations'], 6)
            self.assertEqual(data['current_target']['whole_context'], 1)
            self.assertEqual(data['current_target']['all_context'], 2)
            self.assertEqual({r['oid'] for r in db.forms('GAN2')}, {'o4', 'o6'})
            self.assertEqual(list(db.forms('siki# mug')), [])
            self.assertEqual(list(db.forms('<<siki>>', marked=True)), [])
            self.assertEqual(next(db.forms('siki# mug', marked=True))['oid'], 'o5')
            self.assertEqual(list(db.forms('gan2')), [])
            self.assertEqual(next(db.entry('o5'))['entry']['cf'], 'siki mug')
            self.assertEqual(next(db.entry('epsd2:o5.0'))['entry_id'], 'epsd2:o5')
            self.assertEqual(next(db.entry('sux:o1.1'))['glossary']['project'], PROJECT)
            self.assertEqual(db.count(form='siki', lemma='mug'), 0)
            self.assertEqual(db.count(form='siki', lemma='siki'), 1)
            self.assertEqual(db.count(kind='action', passage=True), 1)
            vocab = {row['expression']: row for row in inventory(db.db)}
            self.assertEqual(vocab['udu']['spans'], 3)
            self.assertEqual(vocab['udu']['fields'], 3)
            self.assertEqual(vocab['GAN2']['ambiguous'], 1)
            self.assertNotIn(None, vocab)
            self.assertEqual(sum(r['any_context'] for r in vocab.values()), 2)
            self.assertEqual(sum(r['whole_context'] for r in vocab.values()), 1)
            all_terms = list(inventory(db.db,kind=None))
            self.assertEqual([r for r in all_terms if r['kind']=='item'],list(vocab.values()))
            self.assertEqual(sum(r['fields'] for r in all_terms),
                             db.count() - db.count(expression=None))

    def test_routes_and_accounting_grouping(self):
        with Index(self.path, root=self.root) as db:
            target, = db.search(lemma='siki mug', level='dictionary', source='P1')
            self.assertEqual(target['resolution'], 'context')
            self.assertEqual(target['matched_by'], [['dictionary']])
            self.assertEqual(db.count(identifier='o5', route='dictionary'), 1)
            self.assertEqual(db.count(identifier='o5', route='context'), 0)
            match, = db.search(kind='item', lemma='siki', level='dictionary',
                               also=[dict(lemma='mug')])
            self.assertEqual(match['matched_by'], [['context'], ['context']])
            self.assertEqual(db.count(kind='item', source='P2', route='ambiguous'), 1)
            with self.assertRaises(ValueError):
                db.count(level='context', route='dictionary')
            with self.assertRaises(ValueError):
                db.count(route='conflict', also=[dict(lemma='udu')])
            self.assertEqual(db.count(code=None), 0)
            entry, = db.accounting(kind='item', limit=1)
            self.assertEqual(entry['pointer'], '/entries/0')
            self.assertEqual(len(entry['matches']), 2)
            self.assertEqual(entry['accounting']['items'][1]['type_id'], 'sheep_skin')
            self.assertEqual(len(list(db.accounting(kind='item'))), 3)
            with patch.object(girsu.Graph, 'neighbours', side_effect=KeyError):
                detail = db.inspect('P1', target['pointer'])
            self.assertEqual(detail['research']['value'], 'atf:siki%20mug')
            self.assertEqual(detail['passage'], {3:'1. siki mug'})
            self.assertEqual([r['route'] for r in detail['readings']],
                             ['context', 'dictionary', 'context'])
            self.assertEqual(detail['accounting'], entry['accounting'])

    def test_scope_and_correction_replace_old_links(self):
        before = checksum(self.path)
        self.rebuild(update=True)
        self.assertEqual(before, checksum(self.path))
        publish(self.root,text('P1','siki# mug','textile'),text('P4','siki'))
        with self.assertRaisesRegex(ValueError,'Stale'):
            Index(self.path,root=self.root)
        self.rebuild(update=True)
        with Index(self.path,root=self.root) as db:
            self.assertEqual(db.count(source='P2'),0)
            self.assertGreater(db.count(source='P4'),0)
            self.assertEqual(db.count(expression='siki mug'),0)
            self.assertEqual(db.count(key='siki mug',code='textile'),1)
            self.assertEqual(db.count(lemma='siki'),0)
            self.assertEqual(db.count(lemma='siki',marked=True),1)
            self.assertEqual(db.count(lemma='siki',source='P4',level='dictionary'),1)
        original = checksum(self.path)
        self.rebuild()
        self.assertEqual(original,checksum(self.path))

    def test_failures_leave_previous_index_intact(self):
        before = checksum(self.path)
        with patch('lexical.build.store_document',side_effect=RuntimeError('interrupted')):
            with self.assertRaises(RuntimeError):
                self.rebuild()
        self.assertEqual(checksum(self.path),before)
        (self.root/'epsd2.zip').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'archive'):
            self.rebuild()
        self.assertEqual(checksum(self.path),before)
        with self.assertRaises(ValueError):
            build.build(self.root/'data'/'other.db',self.root,root=self.root)

    def test_corruption_and_recovery(self):
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM hit")
        db.close()
        with self.assertRaisesRegex(ValueError,'changed'):
            build.verify(self.path,self.root)
        self.rebuild(update=True)
        build.verify(self.path,self.root)
        (self.root/'data'/'records'/'part.jsonl.gz').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'partition'):
            Index(self.path,root=self.root)

    def test_bad_source_offsets_never_replace_a_usable_index(self):
        before = checksum(self.path)
        for dataset in ('records', 'originals', 'default_records'):
            with self.subTest(dataset=dataset):
                publish(self.root, text('P1'), text('P2','GAN2'), text('P3','siki mug',held=True))
                file = self.root/'data'/dataset/'index.json'
                idx = json.loads(file.read_bytes())
                idx['sources']['P3'] = [[0, 99]]
                file.write_text(json.dumps(idx))
                manifest = self.root/'MANIFEST.json'
                meta = json.loads(manifest.read_bytes())
                info = next(f for f in meta['files'] if self.root/f['path'] == file)
                info.update(sha256=checksum(file), bytes=file.stat().st_size)
                manifest.write_text(json.dumps(meta))
                with self.assertRaisesRegex(ValueError, 'offsets'):
                    self.rebuild(update=True)
                self.assertEqual(checksum(self.path), before)

    def test_manifest_length_is_part_of_the_binding(self):
        manifest = self.root/'MANIFEST.json'
        meta = json.loads(manifest.read_bytes())
        meta['files'][-1]['bytes'] += 1
        manifest.write_text(json.dumps(meta))
        with self.assertRaisesRegex(ValueError, 'Stale index'):
            Index(self.path, root=self.root)
        with self.assertRaisesRegex(ValueError, 'Stale index'):
            self.rebuild(update=True)

    def test_provenance_and_table_digests_are_checked_on_open(self):
        before = checksum(self.path)
        for key in ('ogsl', 'catalogues', 'tables', 'header'):
            with self.subTest(key=key):
                with sqlite3.connect(self.path) as db:
                    db.execute('DELETE FROM metadata WHERE name=?', (key,))
                db.close()
                with self.assertRaisesRegex(ValueError, 'metadata'):
                    Index(self.path, root=self.root)
                self.rebuild(update=True)
                self.assertEqual(checksum(self.path), before)

    def test_logical_checksums_do_not_depend_on_the_scan_plan(self):
        with Index(self.path, root=self.root) as index:
            db = index.db
            db.execute('PRAGMA reverse_unordered_selects=ON')
            self.assertEqual(build.fingerprints(db), index.metadata['tables'])

    def test_never_replace_an_unrelated_file(self):
        path = self.root/'unrelated.db'
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE unrelated(a)')
        db.close()
        before = checksum(path)
        for update in (False, True):
            with self.assertRaisesRegex(ValueError, 'Not a Girsu'):
                build.build(path,self.root,root=self.root,update=update)
            self.assertEqual(checksum(path),before)

    @unittest.skipUnless(hasattr(sqlite3.Connection, 'deserialize'), 'SQLite without deserialize')
    def test_compressed_release_needs_no_unpacked_copy(self):
        compressed = self.root/'index.db.gz'
        compressed.write_bytes(gzip.compress(self.path.read_bytes(),mtime=0))
        expected = build.verify(self.path,self.root)
        self.path.unlink()
        self.assertEqual(build.verify(compressed,self.root),expected)
        with Index(compressed,root=self.root) as db:
            self.assertEqual(db.count(kind='item',lemma='siki'),1)
            with self.assertRaises(sqlite3.OperationalError):
                db.db.execute('DELETE FROM hit')
        with self.assertRaisesRegex(ValueError,'read-only'):
            build.build(compressed,self.root,root=self.root,update=True)
        self.assertFalse(self.path.exists())

    def test_view_and_index_changes_are_detected(self):
        with sqlite3.connect(self.path) as db:
            db.execute("DROP VIEW current_target")
            db.execute("CREATE VIEW current_target AS SELECT * FROM target")
            db.execute("DROP INDEX target_key")
        db.close()
        with self.assertRaisesRegex(ValueError, 'schema'):
            Index(self.path, root=self.root)
        self.rebuild(update=True)
        with Index(self.path, root=self.root) as db:
            self.assertEqual(db.count(expression='siki mug'), 1)

    def test_no_dictionary_readings_from_directives(self):
        doc = text('P2', 'siki')
        w = b'&P2\n@tablet\n# calculation: siki\n2. udu\n'
        source_hash = sha256(w).hexdigest()
        doc['originals'].update(sha256=source_hash, original_bytes_b64=base64.b64encode(w).decode())
        r = doc['default_records']['record']
        r['document']['source_version'] = dict(bytes=len(w), sha256=source_hash)
        r['document']['evidence'][0]['spans'][0].update(token_start=2, token_end=3)
        payload = json.dumps(r)
        for dataset in ('records', 'default_records'):
            doc[dataset].update(original_hash=source_hash, version_hash=sha256(payload.encode()).hexdigest())
        doc['records'].update(record_json=payload)
        doc['default_records'].update(record_canonical_json_sha256=girsu.digest(r),
                                      default_record_sha256=girsu.digest(r))
        publish(self.root, doc)
        self.rebuild()
        with Index(self.path, root=self.root) as db:
            self.assertEqual(db.count(expression='siki'), 1)
            self.assertEqual(db.count(lemma='siki', level='all', marked=True), 0)

    def test_supplemental_morphology_is_independent_and_opt_in(self):
        supplemental = self.root/'mtaac-gold.zip'
        annotated = ('#new_text=P1\t\n# source\no.1.1\tsiki\tsiki[wool]\tN\t_\t_\n'
                     'o.1.2\tmug\tmug[wool]\tN\t_\t_\t_\t_\t_\n'
                     'o.2.1\tudu\tudu[sheep]\tN\t_\t_\t_\n')
        with ZipFile(supplemental, 'w') as archive:
            archive.writestr('morph/to_dict/P1.conll', annotated)
            projected = annotated.replace('P1','P3').replace('mug[wool]\tN', '?\t?')
            archive.writestr('morph/external/P3.conll', projected)
            archive.writestr('morph/to_annotate/P2.conll', 'unannotated')
        with patch.dict(build.ARCHIVES, {supplemental.name: checksum(supplemental)}):
            self.rebuild()
            with Index(self.path, root=self.root) as db:
                self.assertEqual(db.count(analysis='mtaac',level='all'), 0)
                self.assertEqual(db.count(route='mtaac_manual',xpos='N'), 2)
                self.assertEqual(db.count(route='mtaac_projected',xpos='N'), 1)
                self.assertEqual(db.count(route='mtaac_projected',layer='canonical'), 2)
                self.assertEqual(db.count(route='mtaac_projected',layer='canonical',segm='?'), 0)
                self.assertEqual(db.db.execute("SELECT count(*) FROM mtaac WHERE segm='?'").fetchone(), (1,))
                row, = db.search(segm='siki[wool]', route='mtaac_manual')
                self.assertEqual(row['matched_by'], [['mtaac_manual']])
                with patch.object(girsu.Graph, 'neighbours', side_effect=KeyError):
                    data = db.inspect(row['source'],row['pointer'])
                readings = [r for r in data['readings'] if r['kind']=='mtaac']
                self.assertEqual(len(readings), 2)
                self.assertEqual(readings[0]['mtaac']['row_text'], annotated.splitlines()[2])
                self.assertIsNone(readings[0]['entry_id'])
                with self.assertRaises(ValueError):
                    db.count(segm='siki[wool]')
        with self.assertRaises(ValueError):
            edition('P2', annotated)
        with self.assertRaises(ValueError):
            edition('P1', annotated+annotated)
