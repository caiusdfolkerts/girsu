"""Verify concordances across witnesses without transferring a reading."""

import json
import os
import unittest
from contextlib import closing
from pathlib import Path

from lexical.build import read_only
from lexical.oracc import parse_text
from names.royal import context
from names.royal import parallels as royal
from names.seal_links import legend, parallels, same_seal


class InscriptionTests(unittest.TestCase):
    def test_require_the_whole_uncorrupted_legend(self):
        seal = '@seal 1\n1. ab-ba-kal-la\n2. dumu ur-e2-an-na\n'
        self.assertEqual(len(legend(seal)), 2)
        for text in (seal + '@seal 2', seal + '$ broken', seal.replace('dumu', 'dumu?')):
            self.assertFalse(legend(text))

    def test_unique_two_line_anchor_with_no_hidden_gdl_break(self):
        raw = '1. szul-gi\n2. lugal\n'
        nodes = []
        for n, form in enumerate(('šul-gi', 'lugal'), 1):
            ref = f'Q1.{n}'
            nodes.extend(
                (
                    dict(node='d', type='line-start', ref=ref, n=str(n), label=str(n)),
                    dict(node='l', id=ref + '.l1', ref=ref + '.1', f=dict(form=form)),
                )
            )

        def pairs(witness):
            return list(context(witness, parse_text(dict(textid='Q1', cdl=nodes))))

        self.assertEqual(pairs(raw), [(1, 0), (2, 1)])
        self.assertFalse(pairs(raw + raw))
        self.assertFalse(pairs(raw.replace('lugal', 'lugal?')))
        self.assertFalse(pairs(raw.replace('2.', '$ broken\n2.')))
        for mark in ({'break': 'damaged'}, {'break': 'missing'}, {'queried': '1'}):
            nodes[-1]['f']['gdl'] = [mark]
            self.assertFalse(pairs(raw))


@unittest.skipUnless(
    all(os.getenv(k) for k in ('GIRSU_NAMES_DB', 'GIRSU_LEXICAL_DB', 'GIRSU_ROYAL_RESOURCES')),
    'set GIRSU_NAMES_DB, GIRSU_LEXICAL_DB and GIRSU_ROYAL_RESOURCES for the comparison check',
)
class InscriptionCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = cls.enterClassContext(closing(read_only(Path(os.environ['GIRSU_NAMES_DB']))))
        cls.db.execute(
            'ATTACH DATABASE ? AS lex',
            (Path(os.environ['GIRSU_LEXICAL_DB']).resolve().as_uri() + '?mode=ro',),
        )

    def test_same_seal_number_both_catalogues_and_clean_legend(self):
        rows = list(parallels(self.db))
        self.assertEqual((len(rows), len({r[0] for r in rows})), (40, 37))
        hits = {(r[3], r[4], json.loads(r[-1])['owner']) for r in rows if r[2] == 'P207667'}
        self.assertEqual(hits, {('P207667.9.1', 'Luninšubur', 'm1'), ('P207667.10.2', 'Ursuen', 'm2')})
        self.assertEqual(
            {r[2] for r in rows if json.loads(r[-1])['seal'] == 'S014498'}, {'P202980', 'P317306'}
        )
        # The legend agrees, but CDLI no longer associates this impression with S014340.
        self.assertTrue(same_seal(self.db, 'P525359', 'P204762', 'S014340'))
        self.assertFalse({'P204762', 'P204560'} & {r[2] for r in rows})
        # The local pair agrees, but words in the external legend diverge.
        self.assertFalse(same_seal(self.db, 'P525365', 'P205560', 'S014346'))

    def test_keep_exemplar_provenance_and_competing_editions(self):
        rows = [r for r in royal(self.db, Path(os.environ['GIRSU_ROYAL_RESOURCES'])) if r.provenance]
        temples = [r for r in rows if json.loads(r.provenance)['kind'] == 'temple_parallel']
        self.assertEqual(len(temples), 92)
        self.assertEqual({r.ref for r in temples}, {'Q000964.7.1'})
        self.assertEqual({r.pos for r in temples}, {'TN'})
        self.assertEqual(len({r.occurrence for r in temples}), 46)
        self.assertEqual(
            len({r.occurrence for r in temples if json.loads(r.provenance)['reconstruction']}), 42
        )
        rows = [r for r in rows if r not in temples]
        self.assertEqual((len(rows), len({r[0] for r in rows})), (362, 202))
        for row in rows:
            note = json.loads(row[-1])
            self.assertEqual(note['kind'], 'exemplar')
            self.assertNotEqual(note['source'], note['composite'])
            self.assertNotIn(note['source'], {'P432101', 'P432102', 'P432103', 'P406264'})

        def comparisons(source):
            return {(r[1], r[3], r[4]) for r in rows if json.loads(r[-1])['source'] == source}

        self.assertEqual(
            comparisons('P226242'),
            {
                (proj, ref, cf)
                for proj in ('etcsri', 'epsd2/royal')
                for ref, cf in (('Q000964.1.1', 'Nanše'), ('Q000964.4.1', 'Šulgir'))
            },
        )
        hits = {(proj, cf) for proj, ref, cf in comparisons('P226246') if ref == 'Q000966.8.3'}
        self.assertEqual(hits, {('etcsri', 'Akkad'), ('epsd2/royal', 'Kiuri')})
        self.assertIn(('etcsri', 'Q000965.9.1', 'Eninnu'), comparisons('P226534'))
