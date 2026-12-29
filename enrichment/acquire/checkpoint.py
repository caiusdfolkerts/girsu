"""Small response checkpoints for the resumable catalogue harvests."""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path
import tempfile


def save(path: Path, data: bytes):
    """Expose either the previous complete file or the entire new response."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".part",
                                     delete=False) as out:
        partial = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            out.close()
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)


def save_json(path, data):
    save(path, (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())


def read_response(path):
    return json.loads(gzip.decompress(path.read_bytes()))
