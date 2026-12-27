"""Check both sides of the CDLI-composite to ORACC parallel."""

import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

from lexical.build import read_only
from lexical.oracc import Hit, parse_text
from names.royal import _words, parallels


class RoyalAlignment(unittest.TestCase):
    def test_require_complete_unmarked_words_and_single_analysis(self):
        def read(raw='szul-gi', *, cf='Šulgir', pos='RN', form='entry.1', alternative=False):
            word = dict(node='l', id='Q1.l1', ref='Q1.1.1', f=dict(form='šul-gi', cf=cf, pos=pos))
            data = [dict(node='d', type='line-start', ref='Q1.1', label='1', n='1'), word]
            if alternative:
                data.append(dict(word, id='Q1.l2'))
            data.append(
                dict(node='l', id='Q1.l3', ref='Q1.1.2', f=dict(form='lugal', cf='lugal', pos='N'))
            )
            lexicon = Mock()
            lexicon.for_analysis.return_value = (Hit('entry', None, form),)
            return list(_words(parse_text(dict(textid='Q1', cdl=data)), f'1. {raw} lugal\n', lexicon))

        self.assertEqual(len(read()), 1)
        for kwargs in (
            dict(raw='szul-gi#'),
            dict(raw='szul gi'),
            dict(raw='szul-ba'),
            dict(pos='N'),
            dict(cf='Šul.X'),
            dict(form=None),
            dict(alternative=True),
        ):
            with self.subTest(**kwargs):
                self.assertFalse(read(**kwargs))

    def test_different_release_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, 'etcsri.zip').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'etcsri.zip'):
                list(parallels(None, folder))


@unittest.skipUnless(
    all(os.getenv(k) for k in ('GIRSU_NAMES_DB', 'GIRSU_LEXICAL_DB', 'GIRSU_ROYAL_RESOURCES')),
    'set GIRSU_NAMES_DB, GIRSU_LEXICAL_DB and GIRSU_ROYAL_RESOURCES for the comparison check',
)
class RoyalCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = cls.enterClassContext(closing(read_only(Path(os.environ['GIRSU_NAMES_DB']))))
        db.execute(
            'ATTACH DATABASE ? AS lex',
            (Path(os.environ['GIRSU_LEXICAL_DB']).resolve().as_uri() + '?mode=ro',),
        )
        cls.resources = Path(os.environ['GIRSU_ROYAL_RESOURCES'])
        cls.readings = [r for r in parallels(db, cls.resources) if r.provenance is None]
        cls.mentions = dict(db.execute('SELECT id,source FROM occurrence'))

    def test_catalogue_and_project_local_headword_instances(self):
        # Re-read the raw glossary's inverted index, independent of Lexicon.
        with ZipFile(self.resources / 'etcsri.zip') as archive:
            cat = json.loads(archive.read('etcsri/catalogue.json'))['members']
        self.assertEqual(len(self.readings), 281)
        self.assertEqual(len({r.occurrence for r in self.readings}), 157)
        self.assertFalse(
            {'P226946', 'P465346', 'P315451'} & {self.mentions[r.occurrence] for r in self.readings}
        )
        for project in ('etcsri', 'epsd2/royal'):
            with ZipFile(self.resources / (project.replace('/', '-') + '.zip')) as archive:
                gloss = json.loads(archive.read(project + '/gloss-qpn.json'))
            refs = {
                (f'{project}/qpn:{e["id"]}', e['headword'], ref)
                for e in gloss['entries']
                for f in e['forms']
                if int(f['icount'])
                for ref in gloss['instances'][f['xis']]
            }
            for r in self.readings:
                if r.project == project:
                    self.assertEqual(cat[r.composite]['cdli_composite_id'], self.mentions[r.occurrence])
                    head = f'{r.cf}[{r.gw}]{r.pos}'
                    self.assertIn((r.entry, head, project + ':' + r.ref), refs)

    def test_no_exemplar_transfer_or_flattened_line_numbers(self):
        items = [r for r in self.readings if r.composite == 'Q000964']
        self.assertEqual({self.mentions[r.occurrence] for r in items}, {'P432175'})
        self.assertEqual({(r.cf, r.line) for r in items}, {('Nanše', 5), ('Šulgir', 11)})
        # ETCSRI writes urim₅ instead of uri₅. In ePSD2 royal the word has
        # a GDL remark absent from the outer lemma.
        self.assertFalse(any(r.ref == 'Q000964.6.2' for r in items))
        self.assertEqual(
            {
                (r.project, r.ref)
                for r in self.readings
                if r.composite == 'Q008903' and r.cf == 'Uršarura'
            },
            {('etcsri', 'Q008903.4.1'), ('epsd2/royal', 'Q008903.3.1')},
        )
        self.assertEqual(
            {r.cf for r in self.readings if r.ref == 'Q001832.7.2'}, {'Uršulpae', 'Uršulpaeak'}
        )
