import csv
import gzip
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lexical.snapshot import checksum
from names import concordance
from names.concordance import publication_rows


class Concordance(unittest.TestCase):
    def test_only_initials_and_encoding(self):
        def choices(word, edited=True):
            return dict(concordance.spellings(word, edited))

        self.assertEqual(choices('Ur-DUN'), {'Ur-DUN': 'literal', 'ur-DUN': 'initial'})
        self.assertEqual(choices('KA-{d}AN'), {'KA-{d}AN': 'literal'})
        self.assertNotIn('ur-li', choices('Ur-Li'))
        self.assertIn('szul-gi', choices('Šul-gi', False))
        self.assertNotIn('szul-gi', choices('Cul-gi', False))
        self.assertIn('s,i-lu-usz', choices('SYi-lu-uc'))
        self.assertEqual(choices('Lu2-{d}Cul-gi')['lu2-{d}szul-gi'], 'bdtns+initial+after_d+technical')
        self.assertNotIn('ur-dun', choices('Ur-dun?'))

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.paths = {}
        self.enterContext(patch.dict(concordance.SOURCES, clear=True))

    def publication(self, source, contents):
        path = self.root / source
        path.write_text(contents, encoding='utf-8')
        self.paths[source] = path
        concordance.SOURCES[source] = (f'edited/{source} names.atf', checksum(path))
        return path

    def test_edited_line_numbers_and_comments(self):
        path = self.publication(
            'initial_a',
            '&X0\n# note\n\n\tTransliteration\t\tNormalized\n$ (ll. 0-28 temporarily ignored)\n'
            '0\tA-NE\t\tA.NE[]PN\n29\tA-a\t\tAya[]PN    inline\t"unsure?"\textra\n',
        )
        ignored, annotated = concordance.matches('initial_a', path, {'a-NE', 'a-a'})
        self.assertIn('temporarily ignored', ignored['notes'])
        self.assertEqual((ignored['raw_label'], ignored['citation']), ('A.NE[]PN', ''))
        self.assertEqual((annotated['line'], annotated['number']), (7, '29'))
        self.assertTrue(annotated['url'].endswith('/edited/initial_a%20names.atf#L7'))
        self.assertEqual(annotated['notes'], 'inline | "unsure?" | extra')
        self.assertEqual(annotated['raw_label'], 'Aya[]PN    inline')
        self.assertEqual(annotated['pos'], 'PN')

    def test_preserve_other_tables(self):
        source = self.root / 'input.tsv'
        source.write_text('a\tb\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            concordance.write(source, [])
        self.assertEqual(source.read_text(), 'a\tb\n')
        alias = self.root / 'link.tsv'
        alias.symlink_to(source)
        with self.assertRaises(ValueError):
            concordance.write(alias, [])

    def test_automatic_quotes_and_release_binding(self):
        path = self.publication(
            'automatic', '\tTransliteration\tNormalized\n671\t"A-du-lu2"""\t"Adulu""[]PN"\n'
        )
        (row,) = publication_rows(path, False)
        self.assertEqual(row, (2, '671', 'A-du-lu2"', 'Adulu"[]PN', []))
        path.write_text('different release', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, concordance.REVISION):
            list(concordance.matches('automatic', path, {'a-du-lu2'}))

    def test_preserve_disagreement_and_exclude_marked_passages(self):
        self.publication(
            'automatic', '\tTransliteration\tNormalized\n0\tBa-zi\tBazik[]PN\n1\tLu\tLu[]PN\n'
        )
        self.publication('drehem', '\tTransliteration\tNormalized\n9\tBa-zi\tnot PN\tverb?\n')
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE occurrence(raw, category, layer, target, status, normalized, marked);
            INSERT INTO occurrence VALUES ('ba-zi','person','both',42,'supported','Ba.zi',0),
                ('ba-zi','person','canonical',3,'supported','Ba.zi',0),
                ('ba-zi','person','both',NULL,'supported','Ba.zi',0),
                ('lu','person','both',2,'candidate',NULL,1);
        """)
        records, stats = concordance.collect(db, self.paths)
        self.assertEqual(stats['dotted_several_labels'], 1)
        self.assertEqual(stats['dotted_with_undotted_pn_or_rn'], 1)
        self.assertEqual(stats['dotted_with_undotted_edited_pn_or_rn'], 0)
        self.assertEqual([r['raw_label'] for r in records], ['Bazik[]PN', 'not PN'])
        self.assertEqual(records[1]['key_labels'], 2)
        self.assertEqual(records[1]['pos'], '')
        self.assertEqual(records[1]['notes'], 'verb?')
        first, second = self.root / 'one.tsv.gz', self.root / 'two.tsv.gz'
        concordance.write(first, records)
        concordance.write(second, records)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with gzip.open(first, 'rt', encoding='utf-8', newline='') as stream:
            written = list(csv.DictReader(stream, delimiter='\t'))
        lists = concordance.load(first)
        self.assertEqual(list(concordance.lookup(lists, 'Bazik', None)), ['ba-zi'])
        self.assertEqual(list(concordance.lookup(lists, 'Bazik', 'drehem')), [])
        self.assertEqual(list(concordance.lookup(lists, 'not PN', 'drehem')), ['ba-zi'])
        with self.assertRaises(ValueError):
            list(concordance.lookup(None, 'Bazik', None))
        self.assertEqual(written[0]['technical'], 'ba-zi')
        self.assertEqual(written[1]['raw_label'], 'not PN')
