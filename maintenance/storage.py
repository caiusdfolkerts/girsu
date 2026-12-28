"""Portable source and graph partitions, with indexes derived from actual rows."""

from collections import defaultdict
from functools import cache
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from girsu import GRAPH_DATASETS, manifest_paths


_HEADER = re.compile(r"^&(P[0-9]{6})(?:\s|=|$)")


def check_header(lines, sid):
    """Each Girsu witness contains one source header at its start."""
    first = lines and _HEADER.match(lines[0])
    if not first or first[1] != sid or any(map(_HEADER.match, lines[1:])):
        raise ValueError(f"{sid}: original header mismatch")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def encode(obj, *, sort=True):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=sort,
                       separators=(",", ":")) + "\n").encode()


def _object(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate JSON key")
    return result


def _invalid(token):
    raise ValueError(f"prohibited number: {token}")


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_invalid)


def canonical(raw):
    record = json.loads(raw.decode("utf-8"), object_pairs_hook=_object,
                        parse_float=_invalid, parse_constant=_invalid)
    require(encode(record) == raw, "noncanonical UTF-8 JSON")
    return record


@cache
def decisions_for(name, key=None, *, group=None):
    """Load decisions for each exact version, optionally with shared context."""
    path = Path(__file__).with_name("evidence") / (name + ".jsonl")
    result = {}
    with path.open("rb") as stream:
        for raw in stream:
            sid, prior, plan = canonical(raw)
            steps = plan if group is None else plan[group]
            require(sid not in result and isinstance(steps, list) and steps,
                    f"{sid}: missing or duplicate {name} decisions")
            if key is not None:
                require(len({step[key] for step in steps}) == len(steps),
                        f"{sid}: repeated {name} decision")
            result[sid] = prior, plan
    return result


def compressed(raw):
    # GzipFile with an empty filename fixes the header across Python 3.11–3.14.
    out = BytesIO()
    with gzip.GzipFile(filename="", fileobj=out, mode="wb", mtime=0, compresslevel=6) as f:
        f.write(raw)
    return out.getvalue()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def binding(name, raw):
    return {"path": name, "bytes": len(raw), "sha256": digest(raw)}


def manifest(root):
    source = decode((root / "data/SOURCE_CERTIFICATE.json").read_bytes())
    policy = decode((root / "data/default_records/index.json").read_bytes())["policy_fingerprint"]
    files = [binding(name, (root / name).read_bytes()) for name in manifest_paths(root)]
    return dict(format="girsu-repository-manifest.v2",
                source_database_sha256=source["source_database_sha256"],
                source_release_commit=source["source_release_commit"],
                default_policy_fingerprint=policy, files=files,
                total_bytes_excluding_manifest=sum(f["bytes"] for f in files),
                max_file_bytes=max(f["bytes"] for f in files),
                identity_resolution_included=False, build_tools_included=True,
                semantics="Canonical evidence, exact witnesses and version-bound defaults.",
                manifest_note="Excludes this manifest. Source database and release identify the upstream export.")


def folder(root, name):
    return root / ("data/graph" if name in GRAPH_DATASETS else "data") / name


def rows(root, name):
    for path in sorted(folder(root, name).glob("part-*.jsonl.gz")):
        with gzip.open(path) as f:
            for raw in f:
                yield decode(raw)


class Index:
    """Use the same address rules on write and on independent physical readback."""

    def __init__(self, name):
        self.name = name
        self.graph = name in GRAPH_DATASETS
        self.locations = [] if self.graph else defaultdict(list)
        self.parts = []
        self.total = self.current = self.uncompressed = 0
        self.sha256 = sha256()

    def stream(self):
        from .graph.accounting import STREAMS
        filename = STREAMS.get(self.name)
        name = "accounting/" + filename if filename else self.name + ".jsonl"
        return dict(name=name, bytes=self.uncompressed, sha256=self.sha256.hexdigest())

    def add(self, filename, data, records, raw):
        self.sha256.update(raw)
        self.uncompressed += len(raw)
        index = len(self.parts)
        path = filename if self.graph else f"data/{self.name}/{filename}"
        info = dict(binding(path, data), rows=len(records))
        require(records, f"empty partition {path}")
        if self.graph:
            from .graph import index_binding
            for line, row in enumerate(records):
                self.locations.append(dict(original_line=self.total + line, part=filename,
                                           line=line, **index_binding(self.name, row)))
        else:
            for line, row in enumerate(records):
                self.locations[row["source_id"]].append([index, line])
                if self.name == "default_records":
                    self.current += int(row["current"])
            if self.name != "default_records":
                info.update(first_source_id=records[0]["source_id"], last_source_id=records[-1]["source_id"])
        self.parts.append(info)
        self.total += len(records)

    def source(self, policy=None):
        data = dict(rows=self.total, files=self.parts, sources=self.locations)
        if self.name == "default_records":
            require(policy, "missing default policy")
            return dict(data, schema="ur.default_record_index.v1", current_rows=self.current,
                        archival_rows=self.total - self.current, policy_fingerprint=policy)
        return dict(data, format="girsu.partition-index.v1")


def verify_parts(root, name):
    """Derive every index address without consulting any recorded address."""
    directory = folder(root, name)
    index = Index(name)
    for n, path in enumerate(sorted(directory.glob("part*"))):
        require(path.name == f"part-{n:05}.jsonl.gz", f"partition order: {path}")
        data = path.read_bytes()
        raw = gzip.decompress(data)
        require(raw.endswith(b"\n"), f"missing LF: {path}")
        index.add(path.name, data, [decode(line) for line in raw.split(b"\n")[:-1]], raw)
    if index.graph:
        meta = decode((directory / "manifest.json").read_bytes())
        raw = (directory / "index.json.gz").read_bytes()
        require(meta["dataset"] == name and meta["format"] == "girsu-jsonl-partitions-v1"
                and type(meta["rows"]) is int and meta["rows"] == index.total
                and encode(meta["parts"]) == encode(index.parts)
                and (not (root / "data/history").is_dir() or encode(meta["sources"]) == encode([index.stream()]))
                and encode(meta["index"]) == encode(binding("index.json.gz", raw))
                and encode(decode(gzip.decompress(raw))) == encode(index.locations),
                f"{name}: graph index or partition mismatch")
    else:
        stored = decode((directory / "index.json").read_bytes())
        require(encode(stored) == encode(index.source(stored.get("policy_fingerprint"))),
                f"{name}: source index or partition mismatch")
    return index.total


def write_dataset(root, name, records, *, policy=None, limit=8 << 20):
    """Build one dataset off to the side. Call on a staging tree, never live data."""
    directory = folder(root, name)
    directory.parent.mkdir(parents=True, exist_ok=True)
    index = Index(name)
    with TemporaryDirectory(dir=directory.parent) as tmp:
        stage = Path(tmp)
        batch = []
        buf = bytearray()

        def flush():
            filename = f"part-{len(index.parts):05}.jsonl.gz"
            data = compressed(buf)
            index.add(filename, data, batch, buf)
            (stage / filename).write_bytes(data)
            batch.clear()
            buf.clear()

        for row in records:
            line = encode(row)
            if batch and len(buf) + len(line) > limit:
                flush()
            buf.extend(line)
            batch.append(row)
        if batch:
            flush()
        if index.graph:
            raw = compressed(encode(index.locations, sort=False))
            (stage / "index.json.gz").write_bytes(raw)
            meta = dict(format="girsu-jsonl-partitions-v1", dataset=name, rows=index.total,
                        parts=index.parts, index=binding("index.json.gz", raw), sources=[index.stream()],
                        line_numbering="zero based; original_line is the logical dataset row")
            (stage / "manifest.json").write_bytes(encode(meta, sort=False))
        else:
            (stage / "index.json").write_bytes(encode(index.source(policy), sort=False))
        directory.mkdir(exist_ok=True)
        for old in directory.glob("part-*.jsonl.gz"):
            if not (stage / old.name).exists():
                old.unlink()
        for file in stage.iterdir():
            file.replace(directory / file.name)
    return index
