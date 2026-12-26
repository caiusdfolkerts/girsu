import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from maintenance.storage import canonical, compressed, decode, encode, rows, verify_parts, write_dataset


class StorageTests(unittest.TestCase):
    def test_scientific_bytes(self):
        value = {"item": "Š", "list": [1, None, False]}
        self.assertEqual(value, canonical(encode(value)))
        for data in (b'{"v":1.0}\n', b'{"a":1,"a":2}\n', b'{"a":NaN}\n',
                     b'{"v":1e0}\n', b'{"x":"\\u0041"}\n', b'{"x": -0}\n',
                     b'{"z":0,"a":1}\n', b'{}', b'{}\r\n', b'"\xff"\n'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                canonical(data)
        self.assertEqual(decode(b'{"timestamp":0.5}'), {"timestamp": 0.5})

    def test_partitions_are_repeatable_and_checked_against_contents(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = [{"source_id": n, "v": v} for n, v in zip("aab", range(3))]
            path = root / "data/history"
            first = write_dataset(root, "history", data, limit=1)
            second = write_dataset(root, "history", iter(data), limit=1)
            self.assertEqual(first.source(), second.source())
            self.assertEqual(verify_parts(root, "history"), 3)
            self.assertEqual(list(rows(root, "history")), data)
            index = first.source()
            index["sources"]["a"][0], index["sources"]["b"][0] = (
                index["sources"]["b"][0], index["sources"]["a"][0])
            (path / "index.json").write_bytes(encode(index))
            with self.assertRaisesRegex(ValueError, "index"):
                verify_parts(root, "history")
            write_dataset(root, "history", data)
            self.assertEqual(verify_parts(root, "history"), 3)
            self.assertEqual(len(list(path.glob("part*"))), 1)
            part = path / "part-00000.jsonl.gz"
            part.write_bytes(compressed(gzip.decompress(part.read_bytes()).replace(b'"v":0', b'"v":4')))
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_parts(root, "history")

    def test_graph_streams_are_bound_to_actual_bytes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data/history").mkdir(parents=True)
            data = [{"source_id": "P123456", "record_hash": "d" * 64, "incidences": []}]
            name = "shared_incidences"
            a = write_dataset(root, name, data)
            b = write_dataset(root, name, [dict(reversed(list(data[0].items())))])
            self.assertEqual(a.parts, b.parts)
            self.assertEqual(a.stream(), b.stream())
            self.assertEqual(verify_parts(root, name), 1)
            path = root / "data/graph" / name / "manifest.json"
            meta = decode(path.read_bytes())
            self.assertEqual(meta["sources"], [a.stream()])
            meta["sources"][0]["bytes"] += 1
            path.write_bytes(encode(meta))
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_parts(root, name)
            meta["sources"] = [a.stream()]
            meta["rows"] = True
            path.write_bytes(encode(meta))
            with self.assertRaisesRegex(ValueError, "mismatch"):
                verify_parts(root, name)
