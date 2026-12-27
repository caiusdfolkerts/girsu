"""Small offline lifecycle and real Girsu counterexamples."""

import csv
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from test_lexical_build import publish, resources, text

import girsu
from lexical import build as vocab
from names import build
from names.query import TEMPLE_REFERENCES, Index, selection
from names.resolve import Span, decision, incomplete, phrase_span, search_key
from names.validation.authority import classify, load
from names.validation.cdl import ordinal


class Resolution(unittest.TestCase):
    def setUp(self):
        self.pn = dict(
            route='context',
            cf='Gudea',
            gw='0',
            pos='PN',
            epos='PN',
            kind='word',
            match='exact',
            entry_id='qpn:x1',
        )

    def test_only_direct(self):
        self.assertEqual(decision('person', [self.pn], True), ('exact', 'supported', 'Gudea'))
        self.assertEqual(decision('person', [self.pn], False), ('exact', 'candidate', None))
        for kwargs in (
            dict(cf='Ur.X'),
            dict(entry_id=None),
            dict(match='segmented'),
            dict(route='dictionary', kind='form'),
        ):
            self.assertEqual(
                decision('person', [dict(self.pn, **kwargs)], True)[1:], ('candidate', None)
            )
        self.assertEqual(decision('person', [], True)[1:], ('unresolved', None))
        for kwargs in (
            dict(epos='SN'),
            dict(route='variant'),
            dict(route='conflict'),
            dict(cf='An', gw='sky-god'),
        ):
            self.assertEqual(decision('person', [dict(self.pn, **kwargs)], True)[1:], ('conflict', None))
        self.assertEqual(decision('place', [self.pn], True)[1:], ('conflict', None))

    def test_phrases_require_complete_ordered_groups_in_both_editions(self):
        head = dict(
            alignment=10, line=3, start=1, end=2, external=1, first=4, stop=5, match='exact', position=4
        )
        second = dict(head, alignment=11, start=2, end=3, first=5, stop=7, match='segmented', position=5)
        tail = dict(second, position=6)
        self.assertEqual(phrase_span([head, second, tail]), Span(3, 1, 3))
        self.assertIsNone(phrase_span([head, second]))
        self.assertIsNone(phrase_span([head, tail, second]))
        for changes in (
            dict(external=2),
            dict(line=4),
            dict(start=3),
            dict(first=6),
            dict(match='lost'),
        ):
            self.assertIsNone(phrase_span([head, dict(second, **changes), tail]))

    def test_ambiguity(self):
        royal = dict(self.pn, gw='1', pos='RN', epos='RN', entry_id='qpn:x2')
        self.assertEqual(decision('person', [royal], True)[1], 'supported')
        self.assertEqual(decision('person', [royal, self.pn], True), ('multiple', 'conflict', None))
        choices = [dict(a, route='ambiguous', kind='form') for a in (royal, self.pn)]
        self.assertEqual(decision('person', choices, True), ('ambiguous', 'candidate', None))

    def test_authority_comparison_keeps_all_candidates(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'edited.atf'
            path.write_text(
                '\tTransliteration\t\tNormalized\n0\tUr-DUN\t\tUrduna[]PN\tuncertain\n'
                '1\tur-dun\tUr.DUN[]PN\n2\tu4\tunkn\n'
                '3\tSYi-lu-uc-{d}Da-gan\tunkn\n4\tA-lu-tya-bum2\tunkn\n',
                encoding='utf-8',
            )
            forms, n = load(path, True)
        self.assertEqual(n, 5)
        self.assertIn(search_key('Ṣi-lu-uš-{d}Da-gan'), forms)
        self.assertIn(search_key('A-lu-ṭa-bum₂'), forms)
        self.assertEqual(classify(forms['ur-dun'], 'Ur.DUN', 'PN'), 'several')
        self.assertEqual(classify(forms['u4'], 'U', 'PN'), 'no_label')
        self.assertEqual(classify({('Gudea', 'RN')}, 'Gudea', 'PN'), 'different_class')
        self.assertEqual(classify({('Ur.DUN', 'PN')}, 'Urduna', 'PN'), 'different_cf')

    def test_edition_order_counts_complete_sequences(self):
        lines = [['e2', 'ur-dun', 'ur-dun'], ['e₂', 'ur-dun'], ['e2-ur-dun']]
        self.assertEqual(ordinal(lines, 1, 0, 2), (2, 2))
        self.assertEqual(ordinal(lines, 0, 2, 3), (2, 3))
        self.assertEqual(ordinal(lines, 2, 0, 1), (1, 1))

    def test_retrieval(self):
        self.assertEqual(search_key('Ŋir₂-su{ki}'), search_key('jir2-su{ki}'))
        self.assertNotEqual(search_key('ur-du'), search_key('ur-du₃'))
        self.assertTrue(all(map(incomplete, ('X', 'X-an', 'Ur.X', 'Ur.X.A', 'An-?', 'Numun.KA×X'))))
        self.assertFalse(incomplete('Ur.DUN'))
        for opts in (dict(status='other'), dict(name=''), dict(layer='historical'), dict(via='guess')):
            with self.assertRaises(ValueError):
                selection(**opts)


def example():
    # A Girsu person mention conflicting with a contextual common noun.
    source = text('P1')
    default = source['default_records']
    record = default['record']
    record['document']['parts'] = [{'id': 'p', 'kind': 'tablet'}]
    record['mentions'] = [
        dict(id='m', kind='person', literal='udu', search_form='udu', evidence=['e2'], part_id='p')
    ]
    record['entries'][0].update(
        part_id='p', participants=[dict(id='link', ref='m', role='recipient', evidence=['e2'])]
    )
    payload = json.dumps(record)
    version = sha256(payload.encode()).hexdigest()
    source['records'].update(record_json=payload, version_hash=version)
    default.update(
        version_hash=version,
        record_canonical_json_sha256=girsu.digest(record),
        default_record_sha256=girsu.digest(record),
    )
    return source


class Lifecycle(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = self.root = Path(folder.name)
        self.names, self.lex = root / 'names.db', root / 'lex.db'
        shutil.copy(vocab.ROOT / 'girsu.py', root)
        self.enterContext(patch.dict(vocab.ARCHIVES, resources(root), clear=True))
        publish(root, example())
        vocab.build(self.lex, root, root=root)
        build.build(self.names, self.lex, root=root)

    def test_paths_and_replacement(self):
        before = vocab.snapshot.checksum(self.lex)
        with Index(self.names, self.lex, root=self.root, verify=True) as db:
            self.assertEqual(db.count(), 0)
            (row,) = db.search(status='conflict', kind='participant', role='recipient', entry='x')
            self.assertEqual(row['accounting'][0]['reference'], '/entries/0/participants/0/ref')
            self.assertEqual(row['raw'], 'udu')
            self.assertIsNone(row['normalized'])
            self.assertEqual(db.count(name="' OR 1=1 --", status='all'), 0)
            self.assertEqual(db.count(role='source', status='all'), 0)
        self.assertEqual(before, vocab.snapshot.checksum(self.lex))
        publish(self.root, text('P1'), text('P2'))
        with self.assertRaises(ValueError):
            Index(self.names, self.lex, root=self.root)
        vocab.build(self.lex, self.root, root=self.root, update=True)
        with self.assertRaises(ValueError):
            Index(self.names, self.lex, root=self.root)
        build.build(self.names, self.lex, root=self.root)
        with Index(self.names, self.lex, root=self.root, verify=True) as db:
            self.assertEqual(db.count(status='all'), 0)

    def test_rebuild_preserves_logical_rows(self):
        with closing(sqlite3.connect(self.names)) as db:
            before = build.metadata(db)
        build.build(self.names, self.lex, root=self.root)
        with closing(sqlite3.connect(self.names)) as db:
            self.assertEqual(build.metadata(db), before)

    def test_protect_inputs_and_detect_changes(self):
        for path in (self.lex, self.root / 'data' / 'other.db', self.root / 'names.sqlite3.gz'):
            with self.assertRaises(ValueError):
                build.build(path, self.lex, root=self.root)
        db = sqlite3.connect(self.names)
        db.execute("UPDATE occurrence SET raw='tampered'")
        db.commit()
        db.close()
        with self.assertRaises(ValueError):
            Index(self.names, self.lex, root=self.root, verify=True)

    def test_metadata_and_indexes_are_bound_at_open(self):
        for query in ("UPDATE metadata SET value='{}' WHERE name='tables'", 'DROP INDEX by_name'):
            with self.subTest(query=query):
                build.build(self.names, self.lex, root=self.root)
                with closing(sqlite3.connect(self.names)) as db:
                    db.execute(query)
                    db.commit()
                with self.assertRaisesRegex(ValueError, 'Stale name index'):
                    Index(self.names, self.lex, root=self.root)

    def test_verify_and_rebuild_reject_changed_vocabulary_rows(self):
        before = vocab.snapshot.checksum(self.names)
        with closing(sqlite3.connect(self.lex)) as db:
            self.assertGreater(db.execute("UPDATE word SET form='changed'").rowcount, 0)
            db.commit()
        with self.assertRaisesRegex(ValueError, 'Lexical rows changed'):
            Index(self.names, self.lex, root=self.root, verify=True)
        with self.assertRaisesRegex(ValueError, 'Lexical rows changed'):
            build.build(self.names, self.lex, root=self.root)
        self.assertEqual(vocab.snapshot.checksum(self.names), before)


@unittest.skipUnless(
    os.getenv('GIRSU_NAMES_DB') and os.getenv('GIRSU_LEXICAL_DB'),
    'set GIRSU_NAMES_DB and GIRSU_LEXICAL_DB for the release',
)
class Corpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = cls.enterClassContext(
            Index(os.environ['GIRSU_NAMES_DB'], os.environ['GIRSU_LEXICAL_DB'])
        )

    def one(self, source, owner):
        (row,) = self.index.search(source=source, owner=owner, status='all')
        return row

    def test_masked_passage_reviews(self):
        path = build.HERE / 'validation' / 'review.tsv'
        with path.open(encoding='utf-8') as stream:
            cases = list(csv.DictReader(stream, delimiter='\t'))
        self.assertEqual(len({case['case'] for case in cases}), 150)
        statuses = {'match': 'supported', 'open': 'candidate', 'conflict': 'conflict'}
        for case in cases:
            with self.subTest(case=case['case'], source=case['source']):
                rows = self.index.search(
                    source=case['source'],
                    line=int(case['line']),
                    category=case['category'],
                    status='all',
                )
                (row,) = [
                    r
                    for r in rows
                    # Two reviewed textual words now have a cited prefix and owner.
                    # Still require the original coordinates and exact reference below.
                    if (
                        r['owner'] == (case['owner'] or None)
                        or (not case['owner'] and r['method'] in ('base', 'attested_base'))
                    )
                    and (r['start'], r['end']) == (int(case['start']), int(case['end']))
                ]
                words = [a for a in row['readings'] if a['kind'] == 'word']
                whole = [a for a in row['readings'] if not a['part'] and a['kind'] in ('word', 'psu')]
                self.assertEqual([a['ref'] for a in words], case['refs'].split())
                for field in ('cf', 'pos'):
                    self.assertEqual(' '.join(a[field] for a in whole or words), case[field])
                if case['case'] == '00139183':
                    # The review correctly read the external PN. In Girsu
                    # SZIM is also the first token of the designated textile.
                    self.assertEqual(case['assessment'], 'match')
                    self.assertEqual((row['method'], row['status']), ('field_part', 'candidate'))
                    self.assertIsNone(row['normalized'])
                    self.assertEqual(
                        [(x['owner'], x['code']) for x in row['other_fields']], [('item2', 'textile')]
                    )
                    continue
                if case['case'] == '012653f8':
                    # The review flagged the lack of a QPN for e2-kikken2.
                    # Its separate lexical correspondence must not create one.
                    self.assertEqual(case['assessment'], 'conflict')
                    self.assertEqual((row['method'], row['level']), ('description', 'lexical'))
                    self.assertEqual((row['normalized'], whole[0]['pos']), ('ekinkin', 'N'))
                    self.assertNotIn('gazetteer', whole[0])
                    self.assertFalse(self.index.count(id=row['id'], level='name'))
                    continue
                self.assertEqual(row['status'], statuses[case['assessment']])
                self.assertEqual(
                    row['normalized'], case['cf'] if case['assessment'] == 'match' else None
                )

    def test_different_face_order_and_variant_readings(self):
        # Two identical writings on opposite faces have opposite edition order.
        first, second = (self.one('P114401', m) for m in ('m1', 'm16'))
        self.assertEqual(first['raw'], second['raw'])
        self.assertEqual(
            [(r['line'], r['readings'][0]['ref']) for r in (first, second)],
            [(7, 'P114401.15.2'), (19, 'P114401.5.4')],
        )
        self.assertEqual(self.one('P110001', 'm5')['normalized'], 'Apila')
        variant = self.one('P110001', 'm6')
        self.assertEqual(variant['status'], 'conflict')
        self.assertEqual(variant['raw'], 'puzur4-ha-li2')
        self.assertEqual(variant['readings'][0]['cf'], 'PuzurHaya')
        self.assertIsNone(variant['normalized'])

    def test_reflow_preserves_a_deity_but_leaves_the_house_open(self):
        house, deity = (self.one('P205489', m) for m in ('m6', 'm8'))
        self.assertEqual(house['status'], 'candidate')
        self.assertIsNone(house['normalized'])
        self.assertEqual(
            [a['ref'] for a in house['readings']],
            ['P205489.7.2', 'P205489.7.3', 'P205489.8.1'],
        )
        self.assertEqual(deity['normalized'], 'Baʾu')
        self.assertEqual(deity['readings'][0]['ref'], house['readings'][-1]['ref'])

    def test_one_name_two_roles(self):
        source, recipient = (self.one('P205120', m) for m in ('m1', 'm2'))
        self.assertEqual(source['normalized'], recipient['normalized'])
        self.assertEqual(source['normalized'], 'LuNinŋirsukak')
        self.assertEqual(source['readings'][0]['norm'], 'LuNinŋirsukak,ta')
        self.assertEqual(source['readings'][0]['field_route'], 'context')
        self.assertEqual(
            [x['accounting'][0]['role'] for x in (source, recipient)], ['source', 'recipient']
        )
        self.assertEqual(self.index.count(name=source['raw'], source='P205120'), 2)
        detail = self.index.inspect(recipient['id'])
        self.assertEqual(detail['context']['relations']['rel1']['object_id'], 'm3')
        entries = detail['context']['entries']
        self.assertEqual(len(entries), 5)
        for row, role in [(source, 'source'), (recipient, 'recipient')]:
            self.assertCountEqual(
                [(p['entry'], p['kind'], p['role']) for p in row['accounting']],
                [(eid, 'participant', role) for eid in entries],
            )
        self.assertEqual(
            detail['links']['bdtns'], 'https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=054306'
        )
        self.assertEqual(detail['readings'][0]['ref'], 'P205120.11.1')
        self.assertIn('lu₂-{d}nin-gir₂-su-ta', {f['form'] for f in detail['readings'][0]['variants']})

    def test_ambiguity_and_effective_classes(self):
        self.assertEqual(self.one('P105740', 'm1')['status'], 'candidate')
        self.assertEqual(self.one('P105740', 'm8')['normalized'], 'UrBaba')
        self.assertEqual(
            self.index.count(
                source='P105740', owner='m1', status='all', authority='epsd2:o0021076', name='UrBaba'
            ),
            0,
        )
        self.assertEqual(self.one('P107040', 'm5')['method'], 'effective_pos')
        self.assertEqual(self.one('P127999', 'm2')['status'], 'candidate')
        # A subscript on an attested sign value is distinct from a missing sign.
        self.assertEqual(self.one('P316507', 'm13')['normalized'], 'Ad.da.na.birₓ')
        self.assertEqual(self.one('P108518', 'm7')['method'], 'guide_word')
        self.assertEqual(self.one('P108876', 'm3')['normalized'], 'LuʾEridugak')
        row = self.one('P110799', 'm2')
        self.assertEqual(row['normalized'], 'Luninšubur')
        self.assertEqual(self.index.count(source='P110799', owner='m2', name=row['raw'], pos='PN'), 1)
        self.assertEqual(self.index.count(source='P110799', owner='m2', name=row['raw']), 1)
        self.assertEqual(self.one('P100866', 'm16')['status'], 'conflict')
        self.assertEqual(self.one('P101742', 'm16')['normalized'], 'Atu')
        self.assertEqual(self.one('P100148', 'm5')['readings'][0]['pos'], 'PN')
        self.assertEqual(self.one('P111373', 'm12')['readings'][0]['pos'], 'RN')

    def test_complete_accounting_terms_keep_the_external_word_open(self):
        for source, line, raw, pos, kind in [
            ('P135702', 7, 'SZIM', 'PN', 'item'),
            ('P108432', 5, 'ba-szim', 'SN', 'attribute.status'),
            ('P102090', 17, 'szum2-pu2-pu2', 'PN', 'relation_value'),
            ('P100891', 28, 'gu4-ra-bi2-mu2-mu2', 'PN', 'month_name'),
        ]:
            with self.subTest(source=source):
                query = dict(source=source, line=line, raw=raw, pos=pos, origin='text')
                self.assertEqual(self.index.count(**query), 0)
                (row,) = self.index.search(**query, method='other_field', status='candidate')
                self.assertIsNone(row['normalized'])
                self.assertTrue(row['readings'][0]['entry_id'])
                self.assertIn(kind, [field['kind'] for field in row['other_fields']])
                fields = self.index.inspect(row['id'])['fields']
                self.assertTrue(all(dict(f, scope='field') in fields for f in row['other_fields']))
        # A personnel item may explicitly designate a name too.
        self.assertEqual(self.one('P100874', 'm1')['normalized'], 'Lugalezem')
        # A manual class disagreement still takes precedence.
        (month,) = self.index.search(source='P100908', line=16, method='other_field', status='conflict')
        self.assertEqual(month['other_fields'][0]['kind'], 'month_name')
        self.assertEqual(month['readings'][0]['mtaac_manual']['xpos'], 'MN.L1')

    def test_unlemmatized_geographical_tag(self):
        for sid, raw in [('P110615', 'si-ma-num2{ki}'), ('P110944', 'eridu{ki}')]:
            with self.subTest(sid=sid):
                (row,) = self.index.search(
                    source=sid, raw=raw, pos='GN', status='unresolved', method='tag'
                )
                self.assertIsNone(row['normalized'])
                (annotation,) = row['readings']
                self.assertFalse(annotation['cf'])
                self.assertIsNone(annotation['entry_id'])
                self.assertNotIn('gazetteer', annotation)
                self.assertEqual(self.index.count(source=sid, line=row['line'], raw=raw), 0)

    def test_project_scoped_sources(self):
        for source, project, name, authority in [
            ('P200447', 'oakk', 'Uraba', 'x000066590'),
            ('P114922', 'lagash2', 'Ahuni', 'x000000700'),
        ]:
            with self.subTest(source=source):
                row = self.one(source, 'm1')
                self.assertEqual(row['normalized'], name)
                self.assertEqual(row['project'], 'epsd2/admin/' + project)
                (reading,) = row['readings']
                self.assertEqual(reading['entry_id'], row['project'] + '/qpn:' + authority)
                self.assertTrue(
                    reading['url'].endswith(row['project'] + '/' + source + '#' + reading['ref'])
                )

    def test_manual_comparison_exposes_class_disagreement(self):
        (row,) = self.index.search(source='P100958', line=14, pos='TN', status='conflict')
        self.assertIsNone(row['normalized'])
        (reading,) = row['readings']
        self.assertEqual((reading['cf'], reading['pos']), ('Karzida', 'TN'))
        self.assertEqual(reading['mtaac_manual']['xpos'], 'SN.GEN.GEN')
        self.assertFalse(reading['mtaac_manual']['agrees'])
        self.assertFalse(self.index.count(source='P100958', line=14, name='Karzida'))
        # A proposed word analysis cannot override a complete ORACC phrase.
        (field,) = self.index.search(source='P100300', line=17, method='phrase')
        self.assertTrue(
            any(r['part'] and r.get('mtaac_manual', {}).get('agrees') == 0 for r in field['readings'])
        )
        self.assertEqual(
            self.index.count(source='P374252', line=19, category='institution', status='conflict'), 1
        )

    def test_manual_comparison_against_conll(self):
        path = os.getenv('GIRSU_ORACC_ZIP')
        if not path or not (archive := Path(path).with_name('mtaac-gold.zip')).is_file():
            self.skipTest('place mtaac-gold.zip beside GIRSU_ORACC_ZIP for the source check')
        self.assertEqual(vocab.snapshot.checksum(archive), vocab.ARCHIVES[archive.name])
        checked = agreed = 0
        with ZipFile(archive) as source:
            files = {}
            for row in self.index.db.execute("""
                SELECT a.source,a.pos,w.ref,l.line,l.start,l.end,m.path,b.node,m.row_text,
                       m.line,m.start,m.end,m.xpos,c.agrees
                FROM tag_comparison c JOIN analysis a ON a.id=c.analysis
                JOIN word w ON w.id=a.word JOIN alignment l ON l.id=w.alignment
                JOIN analysis b ON b.id=c.manual JOIN mtaac m ON m.analysis=b.id"""):
                sid, pos, ref, line, lo, hi, name, node, text, n, start, end, tag, agrees = row
                self.assertEqual((line, lo, hi), (n, start, end))
                self.assertTrue(ref.startswith(sid + '.'))
                self.assertTrue(name.endswith('/morph/to_dict/' + sid + '.conll'))
                if name not in files:
                    files[name] = set(source.read(name).decode().splitlines())
                self.assertIn(text, files[name])
                cells = text.split('\t')
                self.assertEqual((cells[0], cells[3]), (node, tag))
                self.assertEqual(agrees, pos == tag.split('.')[0])
                checked += 1
                agreed += agrees
        self.assertEqual((checked, agreed), (304, 261))

    def test_house_and_person(self):
        self.assertEqual(self.one('P100147', 'm19')['normalized'], 'Ur.DUN')
        self.assertEqual(self.one('P111403', 'm8')['normalized'], 'Urduna')
        for sid, method in [('P204404', 'components'), ('P205975', 'extra_house')]:
            (row,) = self.index.search(source=sid, name='House of Ur-DUN', category='institution')
            self.assertEqual(row['method'], method)
            self.assertEqual([a['cf'] for a in row['readings']], ['e', 'Ur.DUN'])
            self.assertEqual(self.index.count(source=sid, component='Ur.DUN', category='institution'), 1)
            for form in ('e2 ur-dun', 'e₂ ur-dun-ta'):
                self.assertEqual(self.index.count(source=sid, name=form), 1)
            self.assertEqual(self.index.count(source=sid, name='ur-dun e2'), 0)
        self.assertFalse(row['accounting'])
        query = dict(source='P205975', name='House of Ur-DUN', entry='entry2')
        self.assertEqual(self.index.count(**query), 0)
        self.assertEqual(self.index.count(**query, via='contains'), 1)
        self.assertEqual(self.index.count(**query, via='inside'), 0)
        self.assertEqual(self.index.count(**query, via='contains', role='nonexistent'), 0)
        self.assertEqual({(b['scope'], b['owner']) for b in row['related_paths']}, {('contains', 'm4')})
        self.assertEqual(self.index.count(name='House of Ur-DUN', source='P205975', component='e2'), 1)
        self.assertEqual(
            self.index.count(name='House of Ur-DUN', source='P205975', component_pos='DN'), 0
        )
        details = self.index.inspect(row['id'])
        self.assertEqual(details['edition_reference']['url'], 'https://doi.org/10.1086/703851')
        self.assertEqual(details['edition_reference']['scope'], 'comparison')
        self.assertEqual({a['owner'] for a in details['anchors']}, {'m4', 'm5'})
        self.assertEqual({link['owner'] for link in details['context']['links']}, {'m4'})

    def test_single_external_word_spanning_multiple_local_tokens(self):
        for source, line, pos, raw in [
            ('P101961', 25, 'PN', 'lu2 nimgir'),
            ('P104798', 14, 'TN', 'e2 hur-sag'),
        ]:
            with self.subTest(source=source):
                (row,) = self.index.search(
                    source=source, line=line, pos=pos, raw=raw, origin='text', status='candidate'
                )
                self.assertIsNone(row['normalized'])
                self.assertEqual(row['readings'][0]['match'], 'segmented')
        # P105783.9.2 is only a fragment of a complete local token.
        rows = self.index.search(source='P105783', line=11, status='all', origin='text')
        self.assertFalse(any(a['ref'] == 'P105783.9.2' for o in rows for a in o['readings']))

    def test_temple_reference_is_only_a_comparison(self):
        (row,) = self.index.search(source='P110142', name='Eninnu', pos='TN')
        (reading,) = self.index.inspect(row['id'])['readings']
        self.assertEqual(reading['cf'], 'Eninnu')
        self.assertEqual(reading['compare_name']['headword'], 'Eninnuanzubabbar')
        self.assertNotIn('gazetteer', reading)

    def test_temple_catalogue_references_keep_homonyms_open(self):
        names = {
            entry
            for (entry,) in self.index.db.execute(
                "SELECT headword FROM lex_entry WHERE namespace IN ('qpn','epsd2') AND pos='TN'"
            )
        }
        self.assertLessEqual(TEMPLE_REFERENCES.keys(), names)
        (row,) = self.index.search(source='P100958', line=14, pos='TN', status='conflict')
        detail = self.index.inspect(row['id'])
        (reading,) = detail['readings']
        self.assertIsNone(detail['normalized'])
        self.assertIn('108–109', reading['compare_name']['reference'])
        self.assertNotIn('btto', reading['compare_name'])
        self.assertNotIn('gazetteer', reading)
        (bagara,) = self.index.search(source='P100880', pos='TN', name='Bagara', limit=1)
        (reading,) = self.index.inspect(bagara['id'])['readings']
        self.assertIn('no. 96', reading['compare_name']['reference'])
        self.assertNotIn('gazetteer', reading)

    def test_scope_and_views(self):
        path = dict(source='P100150', owner='m8', entry='entry6', role='beneficiary', status='all')
        self.assertEqual(self.index.count(**path), 0)
        self.assertEqual(self.index.count(**path, layer='canonical', via='mention'), 1)
        self.assertEqual(self.index.count(source='P362088', owner='m5', status='all'), 0)
        self.assertEqual(
            self.index.count(source='P362088', owner='m5', status='all', layer='canonical'), 1
        )
        self.assertEqual(self.one('P100286', 'm63')['status'], 'candidate')
        self.assertTrue(self.index.count(source='P100286', pos='FN', component='Urigalim'))
