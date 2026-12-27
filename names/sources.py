"""Reapply the vocabulary importer for reviewed editions with different P numbers.

The ordinary vocabulary database is always the read-only input. The output is
a private derivative for names queries. All original Girsu IDs and archived
ORACC word, lemma, catalogue and text identifiers retain their own namespaces.
"""

import argparse
import csv
import json
import os
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from lexical import build as lexical
from lexical import snapshot, store
from lexical.align import align, key
from lexical.oracc import OraccArchive
from lexical.variants import sign_index

HERE = Path(__file__).parent
TABLE = HERE / 'nisaba.tsv'
EXCEPTIONS = {
    '463': 'Only one line with an unmarked exact word alignment',
    '585': 'The ePSD2 catalogue gives Puzriš-Dagan as provenience',
    '862': 'Földi and Molina n. 32 identify the envelope alone',
}


def title(row):
    return f'Nisaba 33, {int(row["number"]):04d}'


def binding():
    return {p.name: snapshot.checksum(p) for p in (Path(__file__), TABLE)}


def approved(db, archive, rows):
    """Use only the named edition. Never reuse an ID or overwrite a direct edition."""
    documents = dict(
        db.execute('SELECT source,substr(witness,1,instr(witness,char(10))-1) FROM document')
    )
    absent = {s for (s,) in db.execute('SELECT source FROM document WHERE oracc IS NULL')}
    titles = {s: h.partition('=')[2].strip() for s, h in documents.items()}
    local = Counter(titles.values())
    external = Counter(c.get('primary_publication') for c in archive.catalogue.values())
    museums = Counter(c.get('museum_no') for c in archive.catalogue.values())
    selected = {}
    seen = set()
    for row in rows:
        sid, text_id, publication = row['source'], row['text_id'], title(row)
        museum = f'PUL Ex {int(row["museum"].removeprefix("PUL Ex ").removesuffix("A+B")):04d}'
        if sid in seen or text_id in seen or sid == text_id:
            raise ValueError(f'Duplicate edition correspondence {sid}, {text_id}')
        seen.update((sid, text_id))
        if (
            row['number'] in EXCEPTIONS
            or sid not in absent
            or sid in archive.text_ids
            or text_id in documents
            or titles[sid] != publication
            or local[publication] != 1
            or external[publication] != 1
            or museums[museum] != 1
            or documents[sid].partition('=')[0].strip() != '&' + sid
        ):
            continue
        entry = archive.catalogue.get(text_id, {})
        if (
            text_id in archive.text_ids
            and entry.get('id_text') == text_id
            and entry.get('primary_publication') == publication
            and entry.get('museum_no') == museum
            and entry.get('period') == 'Ur III'
            and entry.get('provenience') == 'Girsu'
        ):
            selected[sid] = row
    return selected


class Edition:
    """Adapt only the local foreign key expected by store_document."""

    def __init__(self, source, text, entry):
        self.catalogue = {source: entry}
        self.document = replace(text, text_id=source)

    def text(self, source):
        if source != self.document.text_id:
            raise ValueError('Wrong local edition key')
        return self.document


def form_index(base):
    """Recreate the vocabulary's own form index against its registered dictionaries."""
    with closing(sqlite3.connect(':memory:', uri=True)) as db:
        db.execute('ATTACH DATABASE ? AS vocab', (base.resolve().as_uri() + '?mode=ro',))
        db.executescript((store.HERE / 'schema.sql').read_text())
        forms = store.dictionary(db)
        if db.execute("""SELECT 1 FROM analysis a LEFT JOIN vocab.analysis v USING(id)
            WHERE v.kind IS NOT 'form' OR a.entry_id IS NOT v.entry_id OR a.form_id IS NOT v.form_id
              OR a.sense_id IS NOT v.sense_id LIMIT 1""").fetchone():
            raise ValueError('Incompatible vocabulary form IDs')
        return forms


def reimport(db, archive, selected, base, resources, root):
    """Use the ordinary importer on a copy, only where there was no source edition."""
    from lexical import conventions

    forms = form_index(base)
    signs, _ = sign_index(resources / 'ogsl.zip')
    lexicon = archive.lexicon(key)
    imported = {}
    for doc in snapshot.documents(root):
        sid = doc.source
        if sid not in selected:
            continue
        row = selected[sid]
        text_id = row['text_id']
        text = archive.text(text_id)
        clean = {
            link.line for link in align(doc.witness, text) if link.match == 'exact' and not link.marked
        }
        if len(clean) < 2:
            continue
        # Preserve the distinction between the tablet and its envelope.
        has_envelope = '@envelope' in doc.witness.splitlines()
        if has_envelope != (row['museum'].endswith('A+B') or row['number'] == '806'):
            continue
        if archive.catalogue[text_id]['object_type'] != (
            'tablet & envelope' if has_envelope else 'tablet'
        ):
            continue
        if db.execute('SELECT 1 FROM analysis WHERE source=? LIMIT 1', (sid,)).fetchone():
            raise ValueError(f'Another edition exists for {sid}')
        # A document without a source edition has only spelling proposals.
        # Recompute these alongside the new contextual evidence.
        for table in ('piece', 'hit', 'completion'):
            db.execute(
                f'DELETE FROM {table} WHERE target IN (SELECT id FROM target WHERE source=?)', (sid,)
            )
        db.execute('DELETE FROM target WHERE source=?', (sid,))
        db.execute('DELETE FROM document WHERE source=? AND oracc IS NULL', (sid,))
        edition = Edition(sid, text, archive.catalogue[text_id])
        store.store_document(db, doc, edition, lexicon, forms, signs)
        imported[sid] = text_id
    # As in lexical.build.populate, these comparisons use the full sense
    # inventory. Rebuild them once after the new editions have been imported.
    db.execute('DELETE FROM attestation')
    db.executemany('INSERT INTO attestation VALUES (?,?,?,?)', conventions.attestations(db))
    return imported


def prepare(base, path, resources, root=lexical.ROOT):
    expected = binding()
    if (
        path.is_symlink()
        or path.suffix == '.gz'
        or base.suffix == '.gz'
        or path.resolve().is_relative_to((root / 'data').resolve())
        or path.resolve() == base.resolve()
    ):
        raise ValueError('Choose a separate unpacked output outside the source data')
    if path.exists():
        with closing(lexical.read_only(path)) as old:
            lexical.require_index(old)
            if not old.execute("SELECT 1 FROM metadata WHERE name='name_sources'").fetchone():
                raise ValueError('Refusing to overwrite an ordinary vocabulary database')
    lexical.resources(resources)
    lexical.verify(base, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        pending = Path(stream.name)
    try:
        with closing(lexical.read_only(base)) as source, closing(sqlite3.connect(pending)) as db:
            meta = lexical.check_binding(source, root)
            if 'name_sources' in meta:
                raise ValueError('Start from the ordinary vocabulary database')
            source.backup(db)
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA cache_size=-128000')
            with (
                OraccArchive(resources / 'epsd2-admin-ur3.zip') as archive,
                TABLE.open(encoding='utf-8', newline='') as table,
            ):
                selected = approved(db, archive, csv.DictReader(table, delimiter='\t'))
                links = reimport(db, archive, selected, base, resources, root)
            if expected != binding():
                raise ValueError('Edition links changed during the build')
            info = dict(parent=meta['header'], builder=expected, links=links)
            db.execute("INSERT INTO metadata VALUES('name_sources',?)", (store.compact(info),))
            db.execute(
                "UPDATE metadata SET value=? WHERE name='tables'",
                (store.compact(lexical.fingerprints(db)),),
            )
            db.execute(
                "UPDATE metadata SET value=? WHERE name='header'",
                (store.compact(lexical.header_digest(db)),),
            )
            db.commit()
            lexical.check_binding(db, root)
            lexical.check_tables(db)
        os.replace(pending, path)
        return {'documents': len(links), 'parent': meta['header']}
    finally:
        pending.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lexical', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--resources', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.lexical, args.output, args.resources)))
