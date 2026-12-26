"""Small, real partition files exercise corrections and atomic rebuilds."""

import base64
import gzip
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from chronology import Chronology
from chronology.build import ROOT, build, encode
from chronology.verify import check_files
from girsu import Graph, RESEARCH_POLICY_FINGERPRINT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def snapshot(root, documents):
    """Write just the input partitions the chronology consumes."""
    datasets = {"records": [], "default_records": [], "originals": []}
    for sid, formula in documents.items():
        witness = ("1. " + formula).encode()
        anchor = dict(line=1, token_start=0, token_end=len(formula.split()))
        date = dict(id="d1", kind="calendar", year_formula=formula, evidence=["ev1"])
        document = dict(source_id=sid, source_version=dict(sha256=sha(witness), bytes=len(witness)),
                        dates=[date], evidence=[dict(id="ev1", spans=[anchor])])
        link = dict(id="a1", role="document_date", ref="d1", evidence=["ev1"])
        record = dict(document=document, entries=[dict(id="e1", dates=[link])],
                      qualifications=[], reasoning=[])
        raw = encode(record)
        version = sha(raw.encode())
        context = dict(source_id=sid, original_hash=sha(witness), version_hash=version, current=True)
        datasets["records"].append(dict(context, record_json=raw))
        datasets["default_records"].append(dict(context, record=record, default_record_sha256=version,
                                                research_population="current", branches=[]))
        datasets["originals"].append(dict(source_id=sid, sha256=sha(witness),
                                         original_bytes_b64=base64.b64encode(witness).decode()))
    files = []

    def store(name, raw):
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        files.append(dict(path=name, bytes=len(raw), sha256=sha(raw)))
        return files[-1]

    store("girsu.py", (ROOT / "girsu.py").read_bytes())
    for name, rows in datasets.items():
        data = "\n".join(map(encode, rows)).encode()
        part = store(f"data/{name}/part.gz", gzip.compress(data, mtime=0))
        index = dict(files=[part], sources={sid: [[0, i]] for i, sid in enumerate(documents)},
                     policy_fingerprint=RESEARCH_POLICY_FINGERPRINT)
        store(f"data/{name}/index.json", encode(index).encode())
    (root / "MANIFEST.json").write_text(encode(dict(files=files)), encoding="utf-8")


class Refresh(unittest.TestCase):
    @patch("chronology.build.load_catalogues", return_value={})
    def test_corrected_and_new(self, _):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "dates.sqlite"
            old, new = "mu {d}amar-{d}suen lugal", "mu {d}szu-{d}suen lugal"
            snapshot(root, {"A": old})
            build(path, root)
            before = path.read_bytes()
            with Chronology(path, root=root) as index:
                self.assertEqual(list(index.sources(ruler="AS", year=1)), ["A"])
                first, = index.dates()
            self.assertEqual(check_files(Graph(root)), [])
            snapshot(root, {"A": new, "B": old})
            with self.assertRaisesRegex(ValueError, "Stale"):
                Chronology(path, root=root)
            build(path, root)
            self.assertNotEqual(path.read_bytes(), before)
            after = path.read_bytes()
            with Chronology(path, root=root) as index:
                self.assertEqual(list(index.sources(ruler="SS", year=1)), ["A"])
                self.assertEqual(list(index.sources(ruler="AS", year=1)), ["B"])
                current, = index.dates(source_id="A")
                self.assertNotEqual(current["version_hash"], first["version_hash"])
                self.assertEqual(index.inspect("A", current["pointer"])["anchors"][0]["text"], new)
            build(path, root)
            self.assertEqual(path.read_bytes(), after)
            (root / "data/records/part.gz").write_bytes(b"corrupted")
            with self.assertRaisesRegex(ValueError, "Partition hash mismatch"):
                build(path, root)
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                check_files(Graph(root))
            self.assertEqual(path.read_bytes(), after)
            self.assertFalse(list(root.glob(".chronology-*")))
