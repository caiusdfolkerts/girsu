"""Proofs of location must survive repeated words, damage and held defaults."""
from copy import deepcopy
from pathlib import Path
import unittest

from girsu import Graph, resolve_pointer
from lexical.fields import extract, lines, tokenize


def anchor(name, *spans):
    return {'id': name, 'spans': [
        dict(line=n, token_start=i, token_end=j,
             **(dict(character_start=c[0], character_end=c[1]) if c else {}))
        for n, i, j, *c in spans
    ]}


def record(*anchors):
    return dict(document=dict(evidence=list(anchors), dates=[], purposes=[]),
                mentions=[], entries=[], relations=[])


class Witness(unittest.TestCase):
    def test_physical_coordinates(self):
        text = "@obverse\r\n\r\n 7a′?.\tsiki#-bi\t a\u00a0b\n$ broken\n7'.udu\n"
        rows = list(lines(text))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[1].tokens, ())
        self.assertEqual(rows[2].label, '7a′?')
        self.assertEqual(rows[3].label, None)
        self.assertEqual(rows[4].label, "7'")
        self.assertEqual(tokenize(text), {(1, 0): '@obverse', (3, 0): 'siki#-bi',
                                          (3, 1): 'a\u00a0b', (4, 0): '$',
                                          (4, 1): 'broken', (5, 0): 'udu'})

    def test_invalid_span_rejected_even_when_unused(self):
        for span in [(0, 0, 1), (1, -1, 1), (1, 0, 0), (1, 0, 3),
                     (1, 0, 2, 0, 1), (1, 0, 1, 0, 2), (1, 0, 1, 1, 3)]:
            with self.subTest(span=span), self.assertRaises(ValueError):
                list(extract(record(anchor('ev', span)), tokenize('1. ša ni')))

    def test_dedicated_slices_preserve_unicode_marks_and_gaps(self):
        r = record(anchor('ev', (1, 0, 1, 0, 3), (2, 1, 2)))
        r['entries'] = [dict(items=[dict(id='i', type_id='unclassified',
            native_term_id='atf:%C5%A1a%23%20BI', designation=['ev'])])]
        r['mentions'] = [dict(id='m', kind='person', literal='ša#\nBI',
                              search_form='deliberately different', evidence=['ev'])]
        tokens = tokenize('1. ša#-ta\n2. x BI')
        before = deepcopy(r)
        fields = list(extract(r, tokens))
        self.assertEqual(before, r)
        self.assertEqual({f.text for f in fields}, {'ša# BI', 'ša#\nBI'})
        self.assertEqual(fields[0].search_form, 'deliberately different')
        self.assertIsNone(fields[1].search_form)
        for f in fields:
            self.assertEqual(f.status, 'exact')
            self.assertEqual(f.pieces, ((1, 0, 0, 3), (2, 1, 0, 2)))
        r['entries'][0]['items'][0]['native_term_id'] = 'atf:%c5%a1a%23%20BI'
        with self.assertRaisesRegex(ValueError, 'Invalid native term'):
            list(extract(r, tokens))


class Targets(unittest.TestCase):
    def test_explicit_breaks_select_complete_cited_spans_in_source_order(self):
        r = record(anchor('wool', (1, 0, 1)), anchor('type', (3, 0, 1)),
                   anchor('second', (4, 0, 1)), anchor('end', (4, 1, 2)),
                   anchor('later', (5, 0, 1)))

        def locate(label, *refs):
            r['relations'] = [dict(id='r', type='unclassified', evidence=refs, native_label=label)]
            return next(extract(r, tokenize('1. siki\n2. udu\n3. mug\n4. siki mu\n5. mug')))

        found = locate('siki\nmug', 'wool', 'type', 'end')
        self.assertEqual(found.status, 'localized')
        self.assertEqual(found.pieces, ((1, 0, 0, 4), (3, 0, 0, 3)))
        self.assertEqual(locate('mug\nsiki', 'type', 'wool').status, 'nonliteral')
        self.assertEqual(locate('siki mug', 'wool', 'type').status, 'nonliteral')
        self.assertEqual(locate('siki\nmug', 'wool', 'end', 'type').status, 'nonliteral')
        self.assertEqual(locate('siki\nmug', 'wool', 'type', 'second', 'later').status, 'ambiguous')
        self.assertEqual(locate('siki\nmu', 'second', 'end').status, 'localized')
        self.assertEqual(locate('mu mug', 'end', 'later').status, 'localized')
        self.assertEqual(locate('siki mug', 'second', 'later').status, 'nonliteral')

    def test_a_line_break_cannot_reuse_a_token_or_skip_uncited_material(self):
        r = record(anchor('all', (1, 0, 3)), anchor('part', (1, 1, 3)), anchor('end', (3, 0, 1)))
        r['relations'] = [
            dict(id='r1', type='unclassified', evidence=['part','all'],
                 native_label='duh ga6-ga2\ngurusz duh ga6-ga2'),
            dict(id='r2', type='unclassified', evidence=['all','end'], native_label='ga6-ga2\nudu'),
        ]
        targets = list(extract(r, tokenize('1. gurusz duh ga6-ga2\n2. x\n3. udu')))
        self.assertEqual([f.status for f in targets], ['nonliteral', 'nonliteral'])

    def test_a_continuous_cited_run_can_cross_a_line_break(self):
        r = record(anchor('a', (1, 0, 2)), anchor('b', (2, 0, 2)))
        r['relations'] = [dict(id='r', type='unclassified', evidence=['a', 'b'],
                               native_label='aga3-us2\nensi2-me')]
        found, = extract(r, tokenize('1. ninda aga3-us2\n2. ensi2-me unu'))
        self.assertEqual(found.status, 'localized')
        self.assertEqual(found.pieces, ((1, 1, 0, 8), (2, 0, 0, 8)))

    def test_only_a_face_turn_can_intervene_between_continuous_words(self):
        r = record(anchor('a', (1, 0, 1)), anchor('b', (3, 0, 1)))
        r['relations'] = [dict(id='r', type='unclassified', evidence=['a', 'b'],
                               native_label='la2-ia3-am3 libir-am3')]
        for divider in ('@reverse', '@reverse damaged', '@seal 1', '@envelope',
                        '@tablet', '$ broken', '', '2. x'):
            with self.subTest(divider=divider):
                found, = extract(r, tokenize(f'12. la2-ia3-am3\n{divider}\n1. libir-am3'))
                self.assertEqual(found.status, 'localized' if divider == '@reverse' else 'nonliteral')

    def test_context_is_bounded_and_repetitions_do_not_choose_a_word(self):
        r = record(anchor('all', (1, 0, 4)), anchor('one', (1, 2, 3)),
                   anchor('gap', (1, 0, 1), (1, 3, 4)))
        r['relations'] = [
            dict(id='r1', type='unclassified', evidence=['all'], native_label='editorial_label',
                 value={'native_term': 'siki'}),
            dict(id='r2', type='title', evidence=['one'], value={'native_term': 'siki', 'code':'other'}),
            dict(id='r3', type='unclassified', evidence=['all'], native_label='gi'),
            dict(id='r4', type='unclassified', evidence=['gap'], native_label='siki mug'),
            dict(id='r5', type='local_coreference', evidence=['all']),
        ]
        fs = list(extract(r, tokenize('1. siki siki-gi siki mug\n2. editorial_label gi')))
        self.assertEqual([f.status for f in fs], ['nonliteral', 'ambiguous', 'localized',
                                                  'nonliteral', 'nonliteral', 'code_only'])
        self.assertEqual(fs[2].pieces, ((1, 2, 0, 4),))
        self.assertEqual(fs[2].code, 'title')
        self.assertEqual(fs[2].value_code, 'other')
        self.assertTrue(all(not f.pieces for f in fs if f.object_id != 'r2'))

    def test_anchors_and_classification_are_independent(self):
        r = record(anchor('e', (1, 0, 2)))
        r['entries'] = [dict(id='a',
            items=[dict(id='i', type_id=None, designation=None, native_term_id=None,
                        attributes=dict(quality=dict(evidence=['e'], value='atf:mug'),
                                        age_class=dict(evidence=['e'], value='2'), grade=None))],
            action=dict(id='act', type='other', state='owed', native_label='siki mug', evidence=['e']),
            participants=[dict(id='p', role='unclassified', native_label=None, evidence=['e'])])]
        r['document']['purposes'] = [dict(id='u', category=None, native_term='siki', evidence=['e'])]
        r['qualifications'] = [{'alternatives': {'options': [{'native_label': 'ignored'}]}}]
        fs = {f.kind: f for f in extract(r, tokenize('1. siki mug'))}
        self.assertEqual(len(fs), 7)
        self.assertEqual(fs['action'].pieces, ((1, 0, 0, 4), (1, 1, 0, 3)))
        self.assertEqual(fs['action'].state, 'owed')
        self.assertEqual(fs['purpose'].pieces, ((1, 0, 0, 4),))
        self.assertEqual(fs['attribute.quality'].object_id, 'i')
        self.assertEqual(fs['attribute.quality'].pieces, ((1, 1, 0, 3),))
        self.assertIsNone(fs['attribute.age_class'].text)
        for k in ('item', 'attribute.grade', 'participant'):
            self.assertEqual(fs[k].status, 'missing')
        for f in fs.values():
            self.assertEqual(f.value, resolve_pointer(r, f.pointer))

    def test_rate_units_have_separate_evidence_and_no_inferred_location(self):
        r = record(anchor('number', (1, 0, 1)), anchor('unit', (1, 1, 2)))
        term = dict(id='t', unit='atf:gur', evidence=['number'], unit_evidence=['unit'])
        q = dict(components={'atf:gur': '2'}, dimension='capacity',
                 native_standard=dict(evidence=['unit'], native_term_id='atf:gur'))
        r['entries'] = [dict(measurements=[dict(id='m', function='rate',
            adopted={'numerator': q}, expression={'terms': [term]})])]
        fs = {f.kind: f for f in extract(r, tokenize('1. 2(disz) gur'))}
        self.assertEqual(fs['unit'].pieces, ((1, 1, 0, 3),))
        self.assertEqual(fs['native_standard'].object_id, 'm')
        self.assertEqual(fs['native_component'].pieces, ())
        self.assertEqual(fs['native_component'].value, 'atf:gur')
        self.assertEqual(resolve_pointer(r, fs['native_component'].pointer), '2')

    def test_release_default_does_not_restore_suppressed_label(self):
        graph = Graph(Path(__file__).resolve().parents[1])
        sid, pointer = 'P340634', '/relations/5/native_label'
        raw = graph.evidence_record(sid)
        tokens = tokenize(graph._source_original(raw).decode('utf-8'))
        def read(r):
            return next(f for f in extract(r, tokens) if f.pointer == pointer)
        self.assertIsNotNone(read(raw).value)
        default = read(graph.record(sid))
        self.assertEqual(default.status, 'missing')
        self.assertIsNone(default.text)
        self.assertFalse(default.pieces)
