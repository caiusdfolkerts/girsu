"""Integrity checks for the public occurrence files."""
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import tempfile
import unittest

from lexical.export import export
from lexical.query import Index

RELEASE = Path(__file__).resolve().parents[1] / 'lexical' / 'release'


class PublicFiles(unittest.TestCase):
    def test_inventory_and_example(self):
        with (RELEASE / 'item-vocabulary.jsonl').open(encoding='utf-8') as stream:
            inventory = {row['expression']: row for row in map(json.loads, stream)}
        self.assertEqual(len(inventory), 13762)
        self.assertEqual(sum(r['fields'] for r in inventory.values()), 141196)
        self.assertEqual(inventory['gu4 1(disz)']['number'], 119)
        with gzip.open(RELEASE / 'occurrences/item.jsonl.gz') as stream:
            field = next(r for r in map(json.loads, stream)
                         if r['source']=='P114836' and r['pointer']=='/entries/2/items/0/native_term_id')
        self.assertEqual((field['expression'], field['code']), ('udu','sheep_skin'))
        self.assertTrue(any(r['route']=='context' and r.get('cf')=='udu' for r in field['readings']))

    @unittest.skipUnless(os.getenv('GIRSU_LEXICAL_DB'), 'requires the built lexical database')
    def test_published_rows_and_links(self):
        with Index(os.environ['GIRSU_LEXICAL_DB']) as index:
            self.assertEqual(index.metadata, json.loads((RELEASE/'provenance.json').read_bytes()))
            counts = Counter()
            links = 0
            with tempfile.TemporaryDirectory() as folder:
                export(index.db, Path(folder))
                for path in sorted((RELEASE/'occurrences').glob('*.jsonl.gz')):
                    with gzip.open(path) as public, gzip.open(Path(folder)/path.name) as rebuilt:
                        for line, expected in zip(public, rebuilt, strict=True):
                            if line != expected:
                                self.fail(f'Different occurrence in {path.name} at row {sum(counts.values())+1}')
                            field = json.loads(line)
                            counts[field['kind']] += 1
                            links += len(field['readings'])
                with self.assertRaises(FileExistsError):
                    export(index.db, Path(folder))
            self.assertEqual(counts, dict(index.db.execute("""
                SELECT kind,count(*) FROM current_target WHERE expression IS NOT NULL GROUP BY kind""")))
            self.assertEqual(links, index.db.execute("""
                SELECT count(*) FROM current_target t JOIN hit h ON t.id=h.target
                WHERE t.expression IS NOT NULL""").fetchone()[0])
