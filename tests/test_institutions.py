"""Short ePSD2 examples through the actual lexical aligner and name writer."""

import os
import sqlite3
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from test_lexical_oracc import archive, entry, lemma, line

from lexical import store
from lexical.align import editorial, key, technical
from lexical.fields import lines
from lexical.oracc import OraccArchive
from lexical.snapshot import Document
from names import build, institutions
from names.query import Index
from names.resolve import Writer, supplement

HOUSE = ('e₂', 'e', 'house', 'N')
UR_DUN = ('ur-dun', 'Ur.DUN', '00', 'PN')


class Institutions(unittest.TestCase):
    def edition(self, words, mentions=None, *, relations=(), extra=(), phrase=None, writing=None):
        """One short text. A second line anchors one-word test editions."""
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript((store.HERE / 'schema.sql').read_text())
        sux, qpn, nodes = list(extra), [], [line()]
        for i, (form, cf, gw, pos) in enumerate(words):
            entries = qpn if pos in ('PN', 'DN', 'TN', 'FN', 'SN') else sux
            entries.append(entry(f'e{i}', cf, gw, gw, form, pos))
            nodes.append(
                lemma(
                    f'w{i}', f'P1.3.{i + 1}', form, cf=cf, gw=gw, sense=gw, pos=pos, epos=pos, morph='~'
                )
            )
        if phrase:
            qpn.append(phrase)
            nodes.append(
                dict(
                    linkbase=[
                        dict(
                            id='p',
                            xlink_role='psu',
                            xlink_title=phrase['senses'][0]['n'],
                            links=[dict(xlink_href=f'#w{i}') for i in range(len(words))],
                        )
                    ]
                )
            )
        nodes.extend([dict(line('P1.4', 'o 2'), n='2'), lemma('end', 'P1.4.1', 'mu')])
        forms = writing.split() if writing else [technical(w[0]) for w in words]
        witness = '&P1\n@tablet\n1. ' + ' '.join(forms) + '\n2. mu\n'
        evidence = []
        record = dict(
            document=dict(evidence=evidence, dates=[], purposes=[]),
            mentions=[],
            entries=[],
            relations=list(relations),
        )
        if mentions is None:
            mentions = [('institution', 0, len(words))]
        for i, (kind, first, stop) in enumerate(mentions):
            eid = f'ev{i}'
            evidence.append(dict(id=eid, spans=[dict(line=3, token_start=first, token_end=stop)]))
            raw = ' '.join(forms[first:stop])
            record['mentions'].append(
                dict(id=f'm{i}', evidence=[eid], literal=raw, kind=kind, search_form=raw)
            )
        doc = Document('P1', 'version', 'original', 'default', witness, record, record)
        with archive(nodes, sux, qpn) as source:
            lexicon = source.lexicon(technical)
            lexicon.write(db)
            store.store_document(db, doc, source, lexicon, store.dictionary(db), {})
        return db

    def test_contradictory_person_tag_in_a_house(self):
        for mentions in (None, []):
            lex = self.edition([HOUSE, ('an', 'An', 'sky-god', 'PN')], mentions)
            (row,) = institutions.iter_expressions(lex)
            self.assertEqual((row.status, row.normalized), ('conflict', None))

    def test_inserted_external_word_blocks_whole_phrase(self):
        phrase = entry('granary', 'idub Tir.du₈.gid₂.da', '1', '1', 'i₃-dub tir-gaba-gid₂-da', 'AN')
        lex = self.edition(
            [('i₃-dub', 'idub', 'granary', 'N'), ('tir-gaba-gid₂-da', 'Tir.gaba.gid₂.da', '00', 'FN')],
            phrase=phrase,
        )
        # One unaligned word intervenes in the external edition.
        lex.execute('UPDATE word SET position=2 WHERE position=1')
        lex.execute('UPDATE alignment SET first=2,stop=3 WHERE start=1')
        result = sqlite3.connect(':memory:')
        self.addCleanup(result.close)
        result.executescript((build.HERE / 'schema.sql').read_text())
        institutions.write(lex, Writer(result, lex))
        (row,) = result.execute('SELECT status,method,normalized FROM occurrence')
        self.assertEqual(row, ('candidate', 'discontinuous', None))

    def test_house_and_larger_context(self):
        # Notizia, JCS 71, P204404 o 3. Preserve the case marker in the source.
        db = self.edition([HOUSE, ('ur-dun-ta', *UR_DUN[1:])])
        (e,) = institutions.iter_expressions(db)
        self.assertEqual(
            (e.raw, e.normalized, e.method, e.status),
            ('e2 ur-dun-ta', 'e Ur.DUN', 'components', 'supported'),
        )
        self.assertEqual([len(p) for p in e.components], [0, 1, 1])
        # P113407 o 3. The nested search hit does not replace the longer mention.
        db = self.edition([('e₂-udu', 'eʾuduk', 'sheephouse', 'N'), HOUSE, ('ur-dun-še₃', *UR_DUN[1:])])
        whole, inner = institutions.iter_expressions(db)
        self.assertEqual(whole.normalized, 'eʾuduk e Ur.DUN')
        self.assertEqual((inner.start, inner.end, inner.status), (1, 3, 'candidate'))
        # P105743 o 4 has the same name after ki, not an é expression.
        db = self.edition([('ki', 'ki', 'place', 'N'), UR_DUN], [('person', 1, 2)])
        self.assertEqual(list(institutions.iter_expressions(db)), [])

    def test_split_mentions_require_explicit_endpoints_in_both_readings(self):
        # P205975 o 4. A relation with the same passage but a different
        # endpoint, or held null in the default, must not establish the pair.
        rel = dict(
            id='r', type='nominal_association', subject_id='m1', object_id='m0', evidence=['ev0', 'ev1']
        )
        db = self.edition([HOUSE, UR_DUN], [('institution', 0, 1), ('person', 1, 2)], relations=[rel])
        with patch.object(institutions, 'Graph') as graph:
            graph.return_value.evidence_record.return_value = dict(relations=[rel])
            for subject in (None, 'other', 'm1'):
                graph.return_value.record.return_value = dict(relations=[dict(rel, subject_id=subject)])
                head, pair = institutions.iter_expressions(db)
                self.assertEqual(head.normalized, 'e')
                self.assertEqual(pair.method, 'extra_house')
                self.assertEqual(pair.status, 'supported' if subject == 'm1' else 'candidate')
                self.assertEqual(pair.normalized, 'e Ur.DUN' if subject == 'm1' else None)
            result = sqlite3.connect(':memory:')
            self.addCleanup(result.close)
            result.executescript(Path(institutions.__file__).with_name('schema.sql').read_text())
            institutions.write(db, Writer(result, db))
            self.assertEqual(
                result.execute("""
                SELECT count(*) FROM anchor b JOIN occurrence o ON o.id=b.occurrence
                WHERE o.method='extra_house' AND b.scope='contains'""").fetchone()[0],
                2,
            )

    def test_temple_divine_name_and_class_conflict(self):
        # P110142.7.5 is a TN. An é + DN expression has its own citation sequence.
        db = self.edition([('e₂-ninnu', 'Eninnu', '1', 'TN')])
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.method, e.normalized), ('temple', 'Eninnu'))
        db = self.edition([HOUSE, ('{d}nin-gir₂-su', 'Ninŋirsuk', '1', 'DN')])
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.method, e.normalized), ('components', 'e Ninŋirsuk'))
        db = self.edition([('e₂-sukkal', 'E₂.sukkal', '00', 'PN')])
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.status, e.normalized), ('conflict', None))
        db = self.edition([('kikken₂', 'kinkin', 'miller', 'N')])
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.status, e.normalized), ('candidate', None))

    def test_whole_granary_phrase_and_dictionary_overlap(self):
        # P100955. The AN phrase and the FN constituent use different readings.
        phrase = entry('granary', 'idub Tir.du₈.gid₂.da', '1', '1', 'i₃-dub tir-gaba-gid₂-da', 'AN')
        db = self.edition(
            [('i₃-dub', 'idub', 'granary', 'N'), ('tir-gaba-gid₂-da', 'Tir.gaba.gid₂.da', '00', 'FN')],
            phrase=phrase,
        )
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.method, e.normalized), ('phrase', 'idub Tir.du₈.gid₂.da'))
        self.assertEqual([len(p) for p in e.components], [1, 1, 1])
        # P110243. A form-only phrase must not become a contextual reading.
        lot = entry('lot', 'e duʾa', 'lot', 'lot', 'e₂ du₃-du₃-a')
        db = self.edition([HOUSE, ('du₃-du₃-a', 'du', 'build', 'V/t')], extra=[lot])
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.normalized, e.components[0]), ('e du', ()))

    def test_unmarked_exact_manual_disagreement_only(self):
        for collection, tag, marked, match, expected in (
            ('to_dict', 'SN.GEN', 0, 'exact', 'conflict'),
            ('to_dict', 'PN.GEN', 0, 'exact', 'supported'),
            ('to_dict', 'SN.GEN', 1, 'exact', 'supported'),
            ('to_dict', 'SN.GEN', 0, 'segmented', 'supported'),
            ('external', 'SN.GEN', 0, 'exact', 'supported'),
        ):
            with self.subTest(collection=collection, tag=tag, marked=marked, match=match):
                lex = self.edition([HOUSE, UR_DUN])
                db = sqlite3.connect(':memory:')
                self.addCleanup(db.close)
                db.executescript((build.HERE / 'schema.sql').read_text())
                institutions.write(lex, Writer(db, lex))
                aid = lex.execute("INSERT INTO analysis(source,kind) VALUES('P1','mtaac')").lastrowid
                lex.execute(
                    """
                    INSERT INTO mtaac(analysis,path,segm,xpos,match,line,start,end,marked)
                    VALUES(?,?,'test',?,?,3,1,2,?)""",
                    (aid, f'morph/{collection}/P1.conll', tag, match, marked),
                )
                build.compare_tags(db, lex)
                status, label, key_value = db.execute(
                    'SELECT status,normalized,name_key FROM occurrence'
                ).fetchone()
                self.assertEqual(status, expected)
                if expected == 'conflict':
                    self.assertIsNone(label)
                    self.assertIsNone(key_value)

    def test_uncertainty_and_boundaries(self):
        db = self.edition([HOUSE, UR_DUN])
        for sql, status in [
            ('UPDATE target SET marked=1', 'candidate'),
            ("UPDATE target SET marked=0, resolution='ambiguous'", 'candidate'),
            ("UPDATE target SET resolution='conflict'", 'conflict'),
            ("UPDATE target SET resolution='context',search_form=NULL", 'candidate'),
            ('UPDATE piece SET start=1 WHERE position=1', 'unresolved'),
        ]:
            with self.subTest(sql=sql):
                db.execute(sql)
                e = next(institutions.iter_expressions(db))
                self.assertEqual((e.status, e.normalized), (status, None))
        db = self.edition([HOUSE, UR_DUN], [])
        db.execute('UPDATE alignment SET first=first+1 WHERE start=1')
        self.assertEqual(list(institutions.iter_expressions(db)), [])

    def test_segmented_temple_word_is_only_a_candidate(self):
        # P104798.12.2, a name in a year formula.
        lex = self.edition([('e₂-hur-sag', 'E₂.hur.sag', '00', 'TN')], [], writing='e2 hur-sag')
        lex.execute("UPDATE analysis SET ftype='yn' WHERE pos='TN'")
        (temple,) = institutions.iter_expressions(lex)
        self.assertEqual(
            (temple.raw, temple.status, temple.normalized), ('e2 hur-sag', 'candidate', None)
        )

    def test_complete_split_and_join_with_an_institution_boundary(self):
        # P114704.5.9. Only the complete local span can take the TN reading.
        words = [('e₂-i₃-gara₂', 'E-igara', '1', 'TN')]
        for end in (1, 2):
            db = self.edition(words, [('institution', 0, end)], writing='e2 i3-gara2')
            local = next(institutions.iter_expressions(db))
            self.assertEqual(local.normalized, 'E-igara' if end == 2 else None)
            if end == 2:
                self.assertEqual((local.status, local.method), ('supported', 'temple'))

        # P378136.8.1–2. The complete AN phrase takes precedence.
        words = [('i₃-dub', 'idub', 'granary', 'N'), ('gešimmar-du₃-a-ta', 'Gešimmar.du₃.a', '00', 'FN')]
        phrase = entry('granary', 'idub Gešimmar.du₃.a', '1', '1', 'i₃-dub gešimmar-du₃-a-ta', 'AN')
        db = self.edition(
            words, [('institution', 0, 3)], writing='i3-dub geszimmar du3-a-ta', phrase=phrase
        )
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.method, e.normalized), ('phrase', 'idub Gešimmar.du₃.a'))
        self.assertEqual([len(p) for p in e.components], [1, 1, 1])

    def test_every_external_word_is_required_in_a_joined_component(self):
        # P101911.15.6–7. Both words belong to the same local piece.
        words = [HOUSE, ('gu-za-la₂', 'guzala', 'official', 'N')]
        for change in (
            None,
            "DELETE FROM hit WHERE analysis IN (SELECT id FROM analysis WHERE cf='guzala')",
            'UPDATE word SET position=2 WHERE position=1',
            'UPDATE word SET line_no=line_no+1 WHERE position=1',
            'UPDATE alignment SET stop=1 WHERE stop=2',
            'UPDATE hit SET marked=1',
            "UPDATE analysis SET entry_id=NULL WHERE cf='guzala'",
            "UPDATE target SET resolution='ambiguous'",
        ):
            with self.subTest(change=change):
                db = self.edition(words, [('institution', 0, 1)], writing='e2-gu-za-la2')
                if change:
                    db.execute(change)
                (e,) = institutions.iter_expressions(db)
                if change:
                    self.assertEqual((e.status, e.normalized), ('candidate', None))
                else:
                    self.assertEqual((e.method, e.normalized), ('segmented_components', 'e guzala'))
                    self.assertEqual([len(p) for p in e.components], [0, 2])

    def test_facility_must_lead_and_have_an_unambiguous_guide(self):
        for word in (
            ('ki-a-nag', 'kiʾanaŋ', 'locus', 'N'),
            ('ki-an-na', 'kiʾana', 'locus', 'N'),
            ('eb-gal', 'ebgal', 'oval', 'N'),
        ):
            (e,) = institutions.iter_expressions(self.edition([word]))
            self.assertEqual((e.status, e.normalized), ('supported', word[1]))
        for words in (
            [('ki', 'ki', 'locus', 'N')],
            [('kikken₂', 'kinkin', 'miller', 'N'), ('ba-gara₂', 'Bagara', '1', 'TN')],
            [HOUSE, ('na-gab₂-tum', 'nagabtum', 'stockyard?', 'N')],
        ):
            e = next(institutions.iter_expressions(self.edition(words)))
            self.assertEqual((e.status, e.normalized), ('candidate', None))

    def test_palace_gate_and_ka_are_distinct(self):
        # P124757.7.3–4 vs P110952.20.3–4 (Sallaberger, ZA 84, p. 307).
        palace = ('e₂-gal', 'egal', 'palace', 'N')
        for form, cf, gw, expected in (
            ('abul', 'abula', 'gate', 'abula egal'),
            ('ka₂', 'kan', 'gate', 'kan egal'),
            ('ka', 'kag', 'mouth', None),
        ):
            db = self.edition([(form, cf, gw, 'N'), palace])
            (e,) = institutions.iter_expressions(db)
            self.assertEqual(e.normalized, expected)

    def test_dictionary_temple_forms_stay_open_with_all_readings(self):
        # Both citations occur under e₂-ba-gara₂ in the wider glossary.
        options = [
            entry(k, cf, '1', '1', 'e₂-ba-gara₂', 'TN')
            for k, cf in [('t', 'Ebagara'), ('u', 'Ebaŋarak')]
        ]
        db = self.edition([], [('institution', 0, 2)], writing='e2 ba-gara2', extra=options)
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.method, e.status, e.normalized), ('temple_form', 'candidate', None))
        self.assertEqual([len(p) for p in e.components], [2])
        db.execute('UPDATE target SET marked=1')
        (e,) = institutions.iter_expressions(db)
        self.assertFalse(e.components[0])

        # A direct TN reading is not displaced by form-only alternatives.
        db = self.edition(
            [('e₂-ba-gara₂', 'Ebagara', '1', 'TN')],
            [('institution', 0, 2)],
            writing='e2 ba-gara2',
            extra=options[1:],
        )
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.method, e.normalized, len(e.components[0])), ('temple', 'Ebagara', 1))

    def test_composite_parallel_is_specific_to_the_edition_and_line(self):
        raw = 'e2 szesz-szesz-gar-ra-ka-ni'
        temple = entry('t', 'Ešeššešeŋarak', '1', '1', 'e₂-šeš-šeš-ŋar-ra-ka-ni', 'TN')
        db = self.edition([], [('institution', 0, 2)], writing=raw, extra=[temple])
        for title, number, matched in (
            ('RIME 3/2.01.02.10, ex. 26', 7, True),
            ('RIME 3/2.01.02.010', 7, True),
            ('RIME 3/2.01.02.10, ex. 26', 8, False),
            ('RIME 3/2.01.02.11', 7, False),
        ):
            with self.subTest(title=title, number=number):
                db.execute(
                    'UPDATE document SET witness=?',
                    (f'&P1 = {title}\n@tablet\n{number}. {raw}\n2. mu\n',),
                )
                (e,) = institutions.iter_expressions(db)
                self.assertIsNone(e.normalized)
                self.assertEqual(len(e.components[0]), int(matched))
                if matched:
                    self.assertEqual((e.method, e.status), ('temple_parallel', 'candidate'))

    def test_whole_phrase_and_unseparated_divine_name(self):
        # P102047.6.4–5. The local spelling covers both words of the PSU.
        words = [('e₂-duru₅', 'eduru', 'village', 'N'), ('{d}nin-mar{ki}-ta', 'Nin.MAR.KI', '1', 'DN')]
        raw = 'e2-duru5-{d}nin-mar{ki}-ta'
        phrase = entry('village', 'eduru Nin.MAR.KI', '1', '1', 'e₂-duru₅ {d}nin-mar{ki}-ta', 'SN')
        lex = self.edition(words, [], writing=raw, phrase=phrase)
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript((build.HERE / 'schema.sql').read_text())
        supplement(lex, Writer(db, lex), {})
        (row,) = db.execute('SELECT raw,normalized,category,status FROM occurrence')
        self.assertEqual(row, (raw, 'eduru Nin.MAR.KI', 'place', 'supported'))
        self.assertEqual(db.execute('SELECT count(*) FROM reading').fetchone()[0], 3)

    def test_house_conflict_needs_an_independent_boundary(self):
        # P202065 r 8. The aligned ORACC word reads ur-DUN.
        db = self.edition([HOUSE, UR_DUN], [('place', 0, 2)])
        db.execute("UPDATE alignment SET match='conflict' WHERE start=1")
        db.execute("UPDATE word SET form='ur-DUN' WHERE position=1")
        (e,) = institutions.iter_expressions(db)
        self.assertEqual((e.raw, e.status, e.normalized), ('e2 ur-dun', 'conflict', None))
        db.execute("UPDATE target SET kind='relation_value'")
        self.assertEqual(list(institutions.iter_expressions(db)), [])

    @unittest.skipUnless(os.getenv('GIRSU_ORACC_ZIP'), 'set GIRSU_ORACC_ZIP for real export')
    def test_ur3_glosses(self):
        with OraccArchive(os.environ['GIRSU_ORACC_ZIP']) as source:
            for sid, refs, expected in [
                ('P204404', ('5.1', '5.2'), [('e', 'N'), ('Ur.DUN', 'PN')]),
                ('P205975', ('6.2', '6.3'), [('e', 'N'), ('Ur.DUN', 'PN')]),
                ('P110142', ('7.5',), [('Eninnu', 'TN')]),
                ('P114704', ('5.9',), [('E-igara', 'TN')]),
                ('P101911', ('15.6', '15.7'), [('e', 'N'), ('guzala', 'N')]),
                (
                    'P101930',
                    ('7.1', '7.2', '7.3'),
                    [('idub', 'N'), ('eduru', 'N'), ('Nin.MAR.KI', 'DN')],
                ),
            ]:
                words = {w.ref: w for w in source.text(sid).words}
                self.assertEqual(
                    [(a.cf, a.pos) for ref in refs for a in words[f'{sid}.{ref}'].analyses], expected
                )


@unittest.skipUnless(
    os.getenv('GIRSU_NAMES_DB') and os.getenv('GIRSU_LEXICAL_DB'),
    'set GIRSU_NAMES_DB and GIRSU_LEXICAL_DB for the release check',
)
class InstitutionCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = cls.enterClassContext(
            Index(os.environ['GIRSU_NAMES_DB'], os.environ['GIRSU_LEXICAL_DB'])
        )

    def test_written_form_retrieves_each_supported_sequence(self):
        # Sequences lack a single dictionary entry. Every constituent
        # spelling must retrieve the corresponding entry in its position.
        rows = self.index.db.execute("""
            SELECT id,raw,source FROM occurrence WHERE status='supported'
            AND layer!='canonical' AND method IN ('components','extra_house','segmented_components')""")
        for oid, raw, source in rows:
            self.assertEqual(self.index.count(name=raw, id=oid, source=source), 1, (source, raw))

    def test_temple_candidates_retain_the_whole_and_the_constituents(self):
        for sid, owner, name, method, whole in (
            ('P226242', 'm4', 'Ešeššešeŋarak', 'temple_parallel', {'Ešeššešeŋarak'}),
            ('P432175', 'm3', 'Ešeššešeŋarak', 'temple_parallel', {'Ešeššešeŋarak'}),
            ('P406157', 'm5', 'Eninnu-anzubabbar', 'temple_form', {'Eninnu-anzubabbar'}),
            ('P203011', 'm6', 'Ebagara', 'temple_form', {'Ebagara', 'Ebaŋarak'}),
        ):
            with self.subTest(sid=sid):
                query = dict(source=sid, owner=owner, name=name)
                self.assertEqual(self.index.count(**query), 0)
                (e,) = self.index.search(**query, status='candidate')
                self.assertEqual((e['normalized'], e['method']), (None, method))
                forms = [r for r in e['readings'] if r['part'] == 0]
                self.assertEqual({r['cf'] for r in forms}, whole)
                self.assertTrue(all(r['field_route'] == method and not r['ref'] for r in forms))
                self.assertTrue(
                    any(r['part'] and r['field_route'] == 'ambiguous' for r in e['readings'])
                )

    def test_house_occurrences_against_witnesses(self):
        # Independently enumerate written forms in the release. Spelling
        # alone supplies a test denominator, never a resolution rule.
        db = self.index.db
        forms = {
            f
            for (f,) in db.execute("""
            SELECT f.key FROM lex_form f JOIN lex_entry e USING(entry_id)
            WHERE e.namespace='qpn' AND e.headword='Ur.DUN[00]PN'""")
        }
        found = defaultdict(list)
        for sid, number, start, oid, status in db.execute("""
            SELECT source,line,start,id,status FROM occurrence WHERE category='institution'
            AND layer!='canonical' AND end=start+2"""):
            found[sid, number, start].append((oid, status))
        counts = Counter()
        supported = set()
        for sid, witness in db.execute('SELECT source,witness FROM document'):
            for ln in lines(witness):
                if not ln.label:
                    continue
                for i, (head, name) in enumerate(zip(ln.tokens, ln.tokens[1:], strict=False)):
                    if key(head) == 'e2' and key(name) in forms:
                        _, deleted = editorial(ln.tokens)
                        if not deleted.intersection((i, i + 1)):
                            ((oid, status),) = found[sid, ln.number, i]
                            counts[status] += 1
                            if status == 'supported':
                                supported.add(oid)
        # With the reviewed Nisaba 33 mapping, no. 936 changes from an
        # unattached proposal to a disagreement (ur-dun vs ur-DUN).
        revised = bool(db.execute("SELECT 1 FROM metadata WHERE name='name_sources'").fetchone())
        self.assertEqual(counts, {'supported': 66, 'candidate': 31 - revised, 'conflict': 3 + revised})
        self.assertEqual(
            {r['id'] for r in self.index.search(category='institution', name='House of Ur-DUN')},
            supported,
        )

    def test_notizia_appendix(self):
        # JCS 71, pp. 26–34. Locate the twenty editions by museum number
        # before comparing any readings. No. 8 mentions a PN without e2.
        bm = (
            '14737 14939 15234 16269 16270 16274 16280 19126 21544 '
            '23944 24410 25792 25796 25861 26947 27983 85546 95785'
        )
        museums = ['BM 0' + n for n in bm.split()] + ['SM 1909.05.151', 'SM 1909.05.178']
        sources = dict(
            self.index.db.execute("""
            SELECT json_extract(catalogue,'$.museum_no'),source FROM document
            WHERE json_extract(catalogue,'$.primary_publication') LIKE 'JCS 71, p. %'""")
        )
        for number, museum in enumerate(museums, 1):
            with self.subTest(number=number, museum=museum):
                sid = sources[museum]
                houses = list(
                    self.index.search(
                        source=sid, category='institution', component='Ur.DUN', status='all'
                    )
                )
                if number == 8:
                    self.assertFalse(houses)
                    (example,) = self.index.search(source=sid, category='person', normalized='Ur.DUN')
                    self.assertEqual(example['readings'][0]['ref'], 'P318609.28.2')
                else:
                    self.assertEqual(len(houses), 2 if number == 1 else 1)
                    example = houses[0]
                    suffix = '-sze3' if number == 1 else '-ta' if number in (3, 7, 11) else ''
                    held = number in (11, 12, 15, 20)
                    for row in houses:
                        self.assertEqual(row['raw'], 'e2 ur-dun' + suffix)
                        self.assertEqual([a['cf'] for a in row['readings']], ['e', 'Ur.DUN'])
                        self.assertEqual(row['status'], 'candidate' if held else 'supported')
                        self.assertEqual(row['normalized'], None if held else 'e Ur.DUN')
                        if held:
                            self.assertEqual(
                                self.index.count(
                                    source=sid, category='place', raw=row['raw'], status='all'
                                ),
                                1,
                            )
                citation = self.index.inspect(example['id'])['edition_reference']
                self.assertEqual(citation['scope'], 'document')
                self.assertTrue(citation['reference'].endswith(f', no. {number}'))
                self.assertEqual(citation['url'], 'https://doi.org/10.1086/703851')

    def test_house_search_distinguishes_a_shared_glossary_spelling(self):
        # The Ur III glossary lists ur-dun under both Ur.DUN and Urduna.
        query = dict(source='P205852', owner='m5')
        (house,) = self.index.search(**query, name='e2 ur-dun')
        self.assertEqual((house['raw'], house['normalized']), ('e2 ur-szul', 'e Urduna'))
        self.assertEqual(house['readings'][1]['ref'], 'P205852.24.5')
        self.assertEqual(self.index.count(**query, name='House of Ur-DUN'), 0)
        self.assertEqual(self.index.count(**query, spelling='e2 ur-dun'), 0)
        self.assertEqual(self.index.count(**query, name='e2 ur-dun', normalized='e Urduna'), 1)
        self.assertEqual(self.index.count(**query, name='e2 ur-dun', normalized='e Ur.DUN'), 0)
        self.assertEqual(self.index.count(**query, normalized='e urduna'), 0)

    def test_deleted_duplicate_does_not_create_an_adjacent_house(self):
        (place,) = self.index.search(source='P205955', owner='m1', status='all', component='Ur.DUN')
        self.assertEqual((place['category'], place['normalized'], place['line']), ('place', None, None))
        self.assertEqual(
            [(r['cf'], r['ref']) for r in place['readings'] if r['field_route'] == 'context'],
            [('e', 'P205955.4.2'), ('Ur.DUN', 'P205955.4.3')],
        )
        self.assertIn('e2 <<e2>> ur-dun', self.index.inspect(place['id'])['context']['lines'][6])
        self.assertEqual(
            self.index.count(source='P205955', category='institution', line=6, status='all'), 0
        )

    def test_equal_display_different_authorities(self):
        refs = set()
        for source, pos in [('P380103', 'PN'), ('P206425', 'TN')]:
            (row,) = self.index.search(source=source, category='institution', name='e Namhani')
            (name,) = [r for r in row['readings'] if r['part'] == 2]
            self.assertEqual(name['pos'], pos)
            refs.add(name['entry_id'])
        self.assertEqual(len(refs), 2)
